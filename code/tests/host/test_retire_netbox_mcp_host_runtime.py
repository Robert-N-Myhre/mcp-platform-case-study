from __future__ import annotations

import importlib.util
import io
import json
import os
import stat
import subprocess
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPOSITORY_ROOT / "scripts/retire-netbox-mcp-host-runtime.py"
INSPECTOR = REPOSITORY_ROOT / "scripts/inventory-netbox-mcp-transitional-state.py"


def load_tool():
    specification = importlib.util.spec_from_file_location("netbox_c4_retirement", TOOL)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def retirement_module():
    return load_tool()


def valid_inventory() -> dict[str, object]:
    return {
        "backups": {"runtime_reference_paths": []},
        "dependencies": {
            "host_python_package_owner": "python3.12-minimal",
            "installed": {
                "identity_reference_files": ["/usr/local/bin/run-netbox-mcp"],
                "runtime_reference_files": [],
            },
            "uv_runtime_dependency": False,
        },
        "environment": {
            "grammar": "matched",
            "metadata": "root:netbox-mcp:0640",
            "secret_disclosure": False,
        },
        "identity": {
            "gid": 985,
            "locked": True,
            "name": "netbox-mcp",
            "processes": 0,
            "sudo": "none",
            "supplementary_groups": 0,
            "uid": 996,
        },
        "ownership": {
            "environment_nodes": 1,
            "runtime_nodes": 7973,
            "unexpected_paths": [],
        },
        "runtime": {
            "current_release": "v1.2.1-8d02e9a4fe0d",
            "release_count": 1,
            "release_metadata": "matched",
            "selector": "matched",
        },
        "transactions": {"present": []},
    }


def add_member(
    bundle: tarfile.TarFile,
    name: str,
    *,
    member_type: bytes = tarfile.DIRTYPE,
    uid: int = 0,
    gid: int = 0,
    mode: int = 0o755,
    payload: bytes = b"",
    linkname: str = "",
) -> None:
    member = tarfile.TarInfo(name)
    member.type = member_type
    member.uid = uid
    member.gid = gid
    member.mode = mode
    member.linkname = linkname
    member.size = len(payload)
    bundle.addfile(member, io.BytesIO(payload) if payload else None)


def valid_archive(path: Path, service_gid: int = 985) -> int:
    with tarfile.open(path, mode="w", format=tarfile.PAX_FORMAT) as bundle:
        add_member(bundle, "netbox-mcp-server")
        add_member(bundle, "netbox-mcp-server/releases")
        add_member(
            bundle,
            "netbox-mcp-server/current",
            member_type=tarfile.SYMTYPE,
            linkname="releases/v1.2.1-8d02e9a4fe0d",
        )
        add_member(
            bundle,
            "netbox-mcp-server/releases/v1.2.1-8d02e9a4fe0d",
            gid=service_gid,
            mode=0o550,
        )
        add_member(
            bundle,
            "netbox-mcp-server/releases/v1.2.1-8d02e9a4fe0d/metadata",
            member_type=tarfile.REGTYPE,
            gid=service_gid,
            mode=0o440,
            payload=b"safe\n",
        )
        add_member(
            bundle,
            "netbox-mcp-server/releases/v1.2.1-8d02e9a4fe0d/python",
            member_type=tarfile.SYMTYPE,
            gid=service_gid,
            mode=0o777,
            linkname="/usr/bin/python3.12",
        )
    return 6


def test_tool_is_executable_python_with_exact_modes() -> None:
    completed = subprocess.run(
        ["python3", "-m", "py_compile", str(TOOL)],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    source = TOOL.read_text(encoding="utf-8")

    assert completed.returncode == 0, completed.stderr
    assert TOOL.stat().st_mode & stat.S_IXUSR
    assert source.startswith("#!/usr/bin/python3\n")
    assert "[--check|--apply|--recover]" in source
    assert 'RUNTIME_ROOT = RUNTIME_BASE / "netbox-mcp-server"' in source
    assert (
        'MARKER = STATE_DIRECTORY / "retire-netbox-mcp-host-runtime.transaction"'
        in source
    )
    assert 'ARCHIVE_NAME = "netbox-mcp-server.tar"' in source


def test_every_mode_requires_root_and_unknown_cli_is_rejected() -> None:
    unknown = subprocess.run(
        [str(TOOL), "--unknown"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert unknown.returncode == 2

    if os.geteuid() != 0:
        for mode in ("--check", "--apply", "--recover"):
            result = subprocess.run(
                [str(TOOL), mode],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            assert result.returncode == 78
            assert result.stdout == ""
            assert "Root authority is required" in result.stderr


def test_repository_authority_is_clean_revision_and_exact_source_bound() -> None:
    source = TOOL.read_text(encoding="utf-8")

    for required in (
        'run_git("status", "--porcelain=v1", "--untracked-files=all")',
        'run_git("ls-files", "--error-unmatch", str(relative)',
        'run_git("hash-object", str(path))',
        "RETIREMENT_RELATIVE",
        "INSPECTOR_RELATIVE",
        '"merge-base", "--is-ancestor"',
        '"cat-file", "-e"',
    ):
        assert required in source


def test_prestate_accepts_only_the_sanitized_inventory_contract(
    retirement_module,
) -> None:
    assert retirement_module.validate_prestate(valid_inventory()) == (996, 985)

    mutations = []
    for path, value in (
        (("identity", "processes"), 1),
        (("identity", "locked"), False),
        (("identity", "sudo"), "present"),
        (("dependencies", "host_python_package_owner"), "unknown"),
        (("dependencies", "uv_runtime_dependency"), True),
        (("ownership", "unexpected_paths"), ["/unexpected"]),
        (("transactions", "present"), ["/marker"]),
        (("backups", "runtime_reference_paths"), ["/backup"]),
    ):
        candidate = json.loads(json.dumps(valid_inventory()))
        candidate[path[0]][path[1]] = value
        mutations.append(candidate)

    for candidate in mutations:
        with pytest.raises(
            retirement_module.RetirementError, match="not retirement-ready"
        ):
            retirement_module.validate_prestate(candidate)


def test_manifest_is_exact_round_trip_and_contains_no_secret(
    retirement_module,
) -> None:
    payload = retirement_module.manifest_bytes("a" * 40, "b" * 64, 7976)
    parsed = retirement_module.parse_manifest(payload)

    assert tuple(parsed) == retirement_module.MANIFEST_KEYS
    assert parsed["runtime"] == "/opt/mcp-runtime/netbox-mcp-server"
    assert parsed["archive_sha256"] == "b" * 64
    assert b"NETBOX_TOKEN" not in payload
    assert b"nb" + b"t_" not in payload


@pytest.mark.parametrize(
    "mutation",
    [
        lambda payload: payload.replace(b"version=1", b"version=2"),
        lambda payload: payload.replace(b"runtime=/opt", b"runtime=/srv"),
        lambda payload: payload.replace(b"node_count=10", b"node_count=0"),
        lambda payload: payload.rstrip(b"\n"),
        lambda payload: payload + b"extra=value\n",
    ],
)
def test_manifest_rejects_every_schema_deviation(retirement_module, mutation) -> None:
    payload = retirement_module.manifest_bytes("a" * 40, "b" * 64, 10)

    with pytest.raises(
        retirement_module.RetirementError, match="manifest grammar is invalid"
    ):
        retirement_module.parse_manifest(mutation(payload))


def test_archive_validator_accepts_exact_root_owned_members(
    retirement_module, tmp_path: Path
) -> None:
    archive = tmp_path / "runtime.tar"
    count = valid_archive(archive)

    members = retirement_module.validate_archive_members(archive, count, 985)

    assert len(members) == count
    assert members[-1].linkname == "/usr/bin/python3.12"


@pytest.mark.parametrize(
    ("name", "linkname"),
    [
        ("../escape", ""),
        ("/absolute", ""),
        ("other-root/file", ""),
        ("netbox-mcp-server/link", "/etc/shadow"),
        ("netbox-mcp-server/link", "../../escape"),
    ],
)
def test_archive_validator_rejects_path_and_link_escape(
    retirement_module, tmp_path: Path, name: str, linkname: str
) -> None:
    archive = tmp_path / "unsafe.tar"
    with tarfile.open(archive, mode="w") as bundle:
        add_member(bundle, "netbox-mcp-server")
        add_member(
            bundle,
            name,
            member_type=tarfile.SYMTYPE if linkname else tarfile.REGTYPE,
            payload=b"x" if not linkname else b"",
            linkname=linkname,
        )

    with pytest.raises(retirement_module.RetirementError, match="unsafe|escapes"):
        retirement_module.validate_archive_members(archive, 2, 985)


def test_archive_validator_rejects_devices_unsafe_modes_and_foreign_owners(
    retirement_module, tmp_path: Path
) -> None:
    cases = (
        (tarfile.CHRTYPE, 0, 0, 0o440),
        (tarfile.REGTYPE, 0, 0, 0o666),
        (tarfile.REGTYPE, 1000, 0, 0o440),
        (tarfile.REGTYPE, 0, 1000, 0o440),
    )
    for index, (kind, uid, gid, mode) in enumerate(cases):
        archive = tmp_path / f"unsafe-{index}.tar"
        with tarfile.open(archive, mode="w") as bundle:
            add_member(bundle, "netbox-mcp-server")
            add_member(
                bundle,
                "netbox-mcp-server/item",
                member_type=kind,
                uid=uid,
                gid=gid,
                mode=mode,
                payload=b"x" if kind == tarfile.REGTYPE else b"",
            )
        with pytest.raises(retirement_module.RetirementError):
            retirement_module.validate_archive_members(archive, 2, 985)


def test_apply_failure_after_removal_restores_before_marker_removal(
    retirement_module, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    events: list[str] = []
    monkeypatch.setattr(retirement_module, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(retirement_module, "validate_prestate", lambda data: (996, 985))
    monkeypatch.setattr(
        retirement_module, "validate_runtime_with_installer", lambda: None
    )
    monkeypatch.setattr(retirement_module, "runtime_node_count", lambda: 7976)
    monkeypatch.setattr(
        retirement_module,
        "backup_directory",
        lambda revision: Path("/var/backups/mcp-core/netbox-runtime-retirement/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "create_marker", lambda *args: events.append("marker")
    )
    monkeypatch.setattr(
        retirement_module,
        "create_backup",
        lambda *args: events.append("backup") or Path("/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "remove_runtime", lambda: events.append("remove")
    )
    monkeypatch.setattr(
        retirement_module,
        "post_retirement_validation",
        lambda *args: (_ for _ in ()).throw(
            retirement_module.RetirementError("validation failed")
        ),
    )
    monkeypatch.setattr(
        retirement_module,
        "remove_transaction_runtime",
        lambda: events.append("cleanup"),
    )
    monkeypatch.setattr(
        retirement_module, "restore_backup", lambda *args: events.append("restore")
    )
    monkeypatch.setattr(
        retirement_module, "remove_marker", lambda: events.append("marker_removed")
    )

    with pytest.raises(
        retirement_module.RetirementError, match="exact runtime restored"
    ):
        retirement_module.apply_retirement("a" * 40, valid_inventory())

    assert events == [
        "marker",
        "backup",
        "remove",
        "cleanup",
        "restore",
        "marker_removed",
    ]


def test_success_removes_marker_only_after_all_local_validation(
    retirement_module,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    events: list[str] = []
    monkeypatch.setattr(retirement_module, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(retirement_module, "validate_prestate", lambda data: (996, 985))
    monkeypatch.setattr(
        retirement_module, "validate_runtime_with_installer", lambda: None
    )
    monkeypatch.setattr(retirement_module, "runtime_node_count", lambda: 7976)
    monkeypatch.setattr(
        retirement_module,
        "backup_directory",
        lambda revision: Path("/var/backups/mcp-core/netbox-runtime-retirement/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "create_marker", lambda *args: events.append("marker")
    )
    monkeypatch.setattr(
        retirement_module,
        "create_backup",
        lambda *args: events.append("backup") or Path("/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "remove_runtime", lambda: events.append("remove")
    )
    monkeypatch.setattr(
        retirement_module,
        "post_retirement_validation",
        lambda *args: events.append("validate"),
    )
    monkeypatch.setattr(
        retirement_module, "remove_marker", lambda: events.append("marker_removed")
    )

    retirement_module.apply_retirement("a" * 40, valid_inventory())

    assert events == ["marker", "backup", "remove", "validate", "marker_removed"]
    assert "apply_complete=c4_runtime_retired" in capsys.readouterr().out


def test_restore_failure_retains_transaction_marker_authority(
    retirement_module, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    events: list[str] = []
    monkeypatch.setattr(retirement_module, "BACKUP_ROOT", tmp_path / "backups")
    monkeypatch.setattr(retirement_module, "validate_prestate", lambda data: (996, 985))
    monkeypatch.setattr(
        retirement_module, "validate_runtime_with_installer", lambda: None
    )
    monkeypatch.setattr(retirement_module, "runtime_node_count", lambda: 7976)
    monkeypatch.setattr(
        retirement_module,
        "backup_directory",
        lambda revision: Path("/var/backups/mcp-core/netbox-runtime-retirement/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "create_marker", lambda *args: events.append("marker")
    )
    monkeypatch.setattr(
        retirement_module,
        "create_backup",
        lambda *args: events.append("backup") or Path("/backup"),
    )
    monkeypatch.setattr(
        retirement_module, "remove_runtime", lambda: events.append("remove")
    )
    monkeypatch.setattr(
        retirement_module,
        "post_retirement_validation",
        lambda *args: (_ for _ in ()).throw(
            retirement_module.RetirementError("validation failed")
        ),
    )
    monkeypatch.setattr(
        retirement_module,
        "remove_transaction_runtime",
        lambda: events.append("cleanup"),
    )
    monkeypatch.setattr(
        retirement_module,
        "restore_backup",
        lambda *args: (_ for _ in ()).throw(
            retirement_module.RetirementError("restore failed")
        ),
    )
    monkeypatch.setattr(
        retirement_module, "remove_marker", lambda: events.append("marker_removed")
    )

    with pytest.raises(
        retirement_module.RetirementError,
        match="Automatic C4 runtime restoration failed",
    ):
        retirement_module.apply_retirement("a" * 40, valid_inventory())

    assert events == ["marker", "backup", "remove", "cleanup"]


def test_manual_recovery_marks_absent_prestate_before_restore(
    retirement_module, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    events: list[str] = []
    runtime = tmp_path / "runtime"
    marker = tmp_path / "transaction"
    backup = tmp_path / "backup"
    monkeypatch.setattr(retirement_module, "RUNTIME_ROOT", runtime)
    monkeypatch.setattr(retirement_module, "MARKER", marker)
    monkeypatch.setattr(
        retirement_module.pwd,
        "getpwnam",
        lambda account: SimpleNamespace(pw_gid=985),
    )
    monkeypatch.setattr(
        retirement_module, "locate_recovery_backup", lambda revision: backup
    )
    monkeypatch.setattr(retirement_module, "validate_backup", lambda *args: {})

    def create_marker(revision: str, path: Path, prestate: str) -> None:
        events.append(f"marker:{prestate}")
        marker.touch()

    def remove_marker() -> None:
        events.append("marker_removed")
        marker.unlink()

    monkeypatch.setattr(retirement_module, "create_marker", create_marker)
    monkeypatch.setattr(
        retirement_module, "restore_backup", lambda *args: events.append("restore")
    )
    monkeypatch.setattr(retirement_module, "remove_marker", remove_marker)

    retirement_module.recover_runtime("a" * 40)

    assert events == ["marker:c4_runtime_absent", "restore", "marker_removed"]


def test_post_retirement_gate_covers_product_platform_smoke_and_ownership() -> None:
    source = TOOL.read_text(encoding="utf-8")

    for required in (
        "ownership_paths(service_uid, service_gid)",
        "inspect_processes(service_uid, service_gid)",
        "inspect_sudo_authority()",
        "inspect_installed_references()",
        "PLATFORM_VALIDATOR",
        "PRODUCT_VALIDATOR",
        "SMOKE_CLIENT",
        '"--launcher"',
        '"--check"',
    ):
        assert required in source


def test_destructive_scope_is_exact_and_does_not_touch_shared_parent() -> None:
    source = TOOL.read_text(encoding="utf-8")

    assert 'RUNTIME_ROOT != Path("/opt/mcp-runtime/netbox-mcp-server")' in source
    assert "shutil.rmtree(RUNTIME_ROOT)" in source
    assert "RUNTIME_BASE.rmdir" not in source
    assert "shutil.rmtree(RUNTIME_BASE)" not in source
    assert "shell=True" not in source
    assert "sudo -S" not in source
    assert "NETBOX_TOKEN" not in source
    assert "/etc/mcp-core/netbox-mcp.env" in source


def test_inventory_detects_the_retirement_transaction_marker() -> None:
    source = INSPECTOR.read_text(encoding="utf-8")

    assert (
        'Path("/var/lib/mcp-core/retire-netbox-mcp-host-runtime.transaction")' in source
    )
