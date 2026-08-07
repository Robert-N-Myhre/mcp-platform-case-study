#!/usr/bin/python3
"""Inventory C4-C6 transitional NetBox MCP state without changing it.

The report contains metadata and dependency categories only. It never emits the
protected environment bytes, token-shaped material, process command lines, or
file-content hashes.
"""

from __future__ import annotations

import argparse
import grp
import json
import os
import pwd
import re
import stat
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path("/opt/mcp-core")
INSPECTOR = REPOSITORY_ROOT / "scripts/inventory-netbox-mcp-transitional-state.py"
INSPECTOR_RELATIVE = Path("scripts/inventory-netbox-mcp-transitional-state.py")
RUNTIME_ROOT = Path("/opt/mcp-runtime/netbox-mcp-server")
RELEASES_ROOT = RUNTIME_ROOT / "releases"
CURRENT_LINK = RUNTIME_ROOT / "current"
EXPECTED_RELEASE = "v1.2.1-8d02e9a4fe0d"
ENVIRONMENT_FILE = Path("/etc/mcp-core/netbox-mcp.env")
SERVICE_ACCOUNT = "netbox-mcp"
CLIENT_ACCOUNT = "mcp-client"
EXPECTED_ENVIRONMENT_KEYS = (
    "NETBOX_URL",
    "NETBOX_TOKEN",
    "TRANSPORT",
    "VERIFY_SSL",
    "ENABLE_PLUGIN_DISCOVERY",
    "LOG_LEVEL",
)
EXPECTED_ENVIRONMENT_VALUES = {
    "NETBOX_URL": "https://192.0.2.15/",
    "TRANSPORT": "stdio",
    "VERIFY_SSL": "true",
    "ENABLE_PLUGIN_DISCOVERY": "false",
    "LOG_LEVEL": "INFO",
}
TOKEN_PATTERN = re.compile(r"nbt_[A-Za-z0-9]+\.[A-Za-z0-9]+")
TRANSACTION_MARKERS = (
    Path("/var/lib/mcp-core/install-netbox-mcp.transaction"),
    Path("/var/lib/mcp-core/provision-netbox-mcp-account.transaction"),
    Path("/var/lib/mcp-core/provision-netbox-mcp-environment.transaction"),
    Path("/var/lib/mcp-core/retire-netbox-mcp-host-runtime.transaction"),
    Path("/var/lib/mcp-core/migrate-netbox-mcp-environment.transaction"),
    Path("/var/lib/mcp-core/finalize-netbox-mcp-transitional-state.transaction"),
)
INSTALLED_REFERENCE_ROOTS = (
    Path("/usr/local/bin"),
    Path("/usr/local/libexec/mcp-core"),
    Path("/etc/systemd/system"),
    Path("/etc/sudoers.d"),
)
RUNTIME_REFERENCE = b"/opt/mcp-runtime/netbox-mcp-server"
IDENTITY_REFERENCE_PATTERNS = (
    b'SERVICE_ACCOUNT = "netbox-mcp"',
    b"SERVICE_ACCOUNT='netbox-mcp'",
    b"User=netbox-mcp",
    b"Group=netbox-mcp",
)
MAX_REFERENCE_FILE_SIZE = 1024 * 1024
MAX_OWNERSHIP_OUTPUT = 4 * 1024 * 1024


class InventoryError(RuntimeError):
    """A sanitized inventory failure safe for operator output."""


def fail(message: str) -> None:
    raise InventoryError(message)


def run_git(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = {
        "HOME": "/nonexistent",
        "XDG_CONFIG_HOME": "/nonexistent",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    return subprocess.run(
        [
            "/usr/bin/git",
            "-c",
            f"safe.directory={REPOSITORY_ROOT}",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=/dev/null",
            "-C",
            str(REPOSITORY_ROOT),
            *arguments,
        ],
        check=check,
        capture_output=True,
        text=True,
        env=environment,
    )


def verify_repository() -> str:
    if INSPECTOR.resolve() != INSPECTOR or INSPECTOR.is_symlink():
        fail(f"Inspector must run from {INSPECTOR}")
    if run_git("rev-parse", "--show-toplevel").stdout.strip() != str(REPOSITORY_ROOT):
        fail("Unexpected Git worktree")
    if run_git("status", "--porcelain=v1", "--untracked-files=all").stdout:
        fail("Repository must be clean, including untracked files and submodules")
    tracked = run_git(
        "ls-files", "--error-unmatch", str(INSPECTOR_RELATIVE), check=False
    )
    if tracked.returncode != 0:
        fail("Inspector is not tracked by the accepted repository revision")
    committed = run_git("rev-parse", f"HEAD:{INSPECTOR_RELATIVE}").stdout.strip()
    working = run_git("hash-object", str(INSPECTOR)).stdout.strip()
    if not committed or committed != working:
        fail("Inspector bytes differ from committed HEAD")
    return run_git("rev-parse", "--verify", "HEAD").stdout.strip()


def exact_directory(path: Path, uid: int, gid: int, mode: int) -> None:
    try:
        result = path.lstat()
    except FileNotFoundError:
        fail(f"Required directory is absent: {path}")
    if (
        not stat.S_ISDIR(result.st_mode)
        or path.is_symlink()
        or (result.st_uid, result.st_gid, stat.S_IMODE(result.st_mode))
        != (uid, gid, mode)
    ):
        fail(f"Directory metadata differs from the accepted state: {path}")


def exact_regular_file(path: Path, uid: int, gid: int, mode: int) -> bytes:
    try:
        result = path.lstat()
    except FileNotFoundError:
        fail(f"Required file is absent: {path}")
    if (
        not stat.S_ISREG(result.st_mode)
        or path.is_symlink()
        or result.st_nlink != 1
        or (result.st_uid, result.st_gid, stat.S_IMODE(result.st_mode))
        != (uid, gid, mode)
    ):
        fail(f"File metadata differs from the accepted state: {path}")
    if result.st_size > 4096:
        fail(f"Required file exceeds its accepted size bound: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        return os.read(descriptor, 4097)
    finally:
        os.close(descriptor)


def validate_environment(payload: bytes) -> None:
    try:
        text = payload.decode("ascii")
    except UnicodeDecodeError:
        fail("Protected environment grammar is invalid")
    if (
        not text.endswith("\n")
        or text.endswith("\n\n")
        or "\r" in text
        or "\x00" in text
    ):
        fail("Protected environment grammar is invalid")
    lines = text[:-1].split("\n")
    if len(lines) != len(EXPECTED_ENVIRONMENT_KEYS):
        fail("Protected environment grammar is invalid")
    values: dict[str, str] = {}
    for expected, line in zip(EXPECTED_ENVIRONMENT_KEYS, lines, strict=True):
        key, separator, value = line.partition("=")
        if separator != "=" or key != expected or not value or key in values:
            fail("Protected environment grammar is invalid")
        values[key] = value
    if any(values[key] != value for key, value in EXPECTED_ENVIRONMENT_VALUES.items()):
        fail("Protected environment grammar is invalid")
    if TOKEN_PATTERN.fullmatch(values["NETBOX_TOKEN"]) is None:
        fail("Protected environment grammar is invalid")


def resolve_identity() -> tuple[pwd.struct_passwd, grp.struct_group]:
    try:
        account = pwd.getpwnam(SERVICE_ACCOUNT)
        group = grp.getgrnam(SERVICE_ACCOUNT)
        pwd.getpwnam(CLIENT_ACCOUNT)
    except KeyError:
        fail("Required transitional or denial-test identity is absent")
    if (
        account.pw_gid != group.gr_gid
        or group.gr_mem
        or account.pw_shell != "/usr/sbin/nologin"
        or account.pw_dir != "/nonexistent"
    ):
        fail("Transitional identity differs from the accepted state")
    if os.getgrouplist(SERVICE_ACCOUNT, account.pw_gid) != [account.pw_gid]:
        fail("Transitional identity has supplementary groups")
    status = subprocess.run(
        ["/usr/bin/passwd", "-S", SERVICE_ACCOUNT],
        check=False,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"},
    )
    fields = status.stdout.split()
    if (
        status.returncode != 0
        or len(fields) < 2
        or fields[:2] != [SERVICE_ACCOUNT, "L"]
    ):
        fail("Transitional identity password is not locked")
    return account, group


def inspect_runtime(service_gid: int) -> dict[str, Any]:
    exact_directory(RUNTIME_ROOT, 0, 0, 0o755)
    exact_directory(RELEASES_ROOT, 0, 0, 0o755)
    if not CURRENT_LINK.is_symlink():
        fail("C4 runtime selector is not a symlink")
    link_metadata = CURRENT_LINK.lstat()
    if (link_metadata.st_uid, link_metadata.st_gid) != (0, 0):
        fail("C4 runtime selector ownership differs from the accepted state")
    target = os.readlink(CURRENT_LINK)
    if target != f"releases/{EXPECTED_RELEASE}":
        fail("C4 runtime selector differs from the accepted release")
    release_names = sorted(item.name for item in RELEASES_ROOT.iterdir())
    if release_names != [EXPECTED_RELEASE]:
        fail("C4 retained release set differs from the accepted state")
    release = RELEASES_ROOT / EXPECTED_RELEASE
    release_metadata = release.lstat()
    if (
        release.is_symlink()
        or not stat.S_ISDIR(release_metadata.st_mode)
        or (
            release_metadata.st_uid,
            release_metadata.st_gid,
            stat.S_IMODE(release_metadata.st_mode),
        )
        != (0, service_gid, 0o550)
    ):
        fail("C4 retained release is not an exact directory")
    node_count = 0
    for _, directories, files in os.walk(release, followlinks=False):
        node_count += len(directories) + len(files)
        if node_count > 100_000:
            fail("C4 retained release exceeds the inventory bound")
    metadata = release / "RELEASE-METADATA"
    payload = exact_regular_file(metadata, 0, service_gid, 0o440)
    text = payload.decode("ascii", errors="strict")
    required = {
        "upstream_tag=v1.2.1",
        "upstream_commit=8d02e9a4fe0dcaba9aab167b88504c842702b522",
        "package_version=1.2.1",
        "python_path=/usr/bin/python3.12",
        "python_version=3.12.3",
        "uv_version=0.11.32",
    }
    if not required.issubset(set(text.splitlines())):
        fail("C4 retained release metadata differs from the accepted state")
    return {
        "current_release": EXPECTED_RELEASE,
        "release_count": 1,
        "release_metadata": "matched",
        "runtime_nodes": node_count,
        "selector": "matched",
    }


def inspect_processes(uid: int, gid: int) -> int:
    matches = 0
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            lines = (entry / "status").read_text(encoding="ascii").splitlines()
        except (
            FileNotFoundError,
            PermissionError,
            ProcessLookupError,
            UnicodeDecodeError,
        ):
            continue
        ids: dict[str, list[int]] = {}
        for line in lines:
            key, separator, value = line.partition(":")
            if separator and key in {"Uid", "Gid", "Groups"}:
                try:
                    ids[key] = [int(item) for item in value.split()]
                except ValueError:
                    fail("Process identity metadata is invalid")
        if (
            uid in ids.get("Uid", [])
            or gid in ids.get("Gid", [])
            or gid in ids.get("Groups", [])
        ):
            matches += 1
    return matches


def ownership_mounts() -> list[Path]:
    completed = subprocess.run(
        ["/usr/bin/findmnt", "--raw", "--noheadings", "--output", "TARGET", "--real"],
        check=False,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"},
    )
    if completed.returncode != 0:
        fail("Unable to enumerate real filesystems for ownership inventory")
    mounts = sorted({Path(line) for line in completed.stdout.splitlines() if line})
    if Path("/") not in mounts or len(mounts) > 128:
        fail("Real filesystem inventory is invalid or exceeds its bound")
    return mounts


def ownership_paths(uid: int, gid: int) -> list[Path]:
    matches: set[Path] = set()
    output_size = 0
    for mount in ownership_mounts():
        completed = subprocess.run(
            [
                "/usr/bin/find",
                str(mount),
                "-xdev",
                "(",
                "-uid",
                str(uid),
                "-o",
                "-gid",
                str(gid),
                ")",
                "-print0",
            ],
            check=False,
            capture_output=True,
            env={
                "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
                "LANG": "C",
                "LC_ALL": "C",
            },
        )
        if completed.returncode != 0:
            fail("Unable to inventory transitional UID/GID ownership")
        output_size += len(completed.stdout)
        if output_size > MAX_OWNERSHIP_OUTPUT:
            fail("Transitional UID/GID ownership exceeds the inventory bound")
        matches.update(
            Path(os.fsdecode(item)) for item in completed.stdout.split(b"\0") if item
        )
    return sorted(matches, key=str)


def beneath(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def classify_ownership(paths: Iterable[Path]) -> dict[str, Any]:
    runtime = 0
    environment = 0
    unexpected: list[str] = []
    for path in sorted(set(paths), key=str):
        if beneath(path, RUNTIME_ROOT):
            runtime += 1
        elif path == ENVIRONMENT_FILE:
            environment += 1
        else:
            unexpected.append(str(path))
    return {
        "environment_nodes": environment,
        "runtime_nodes": runtime,
        "unexpected_paths": unexpected,
    }


def iter_reference_files(roots: Iterable[Path]) -> Iterable[Path]:
    for root in roots:
        if not root.exists() or root.is_symlink():
            continue
        for directory, directory_names, file_names in os.walk(root, followlinks=False):
            directory_names[:] = sorted(directory_names)
            for name in sorted(file_names):
                path = Path(directory) / name
                try:
                    result = path.lstat()
                except FileNotFoundError:
                    continue
                if (
                    stat.S_ISREG(result.st_mode)
                    and result.st_size <= MAX_REFERENCE_FILE_SIZE
                ):
                    yield path


def inspect_installed_references(
    roots: Iterable[Path] = INSTALLED_REFERENCE_ROOTS,
) -> dict[str, list[str]]:
    runtime: list[str] = []
    identity: list[str] = []
    for path in iter_reference_files(roots):
        try:
            payload = path.read_bytes()
        except (FileNotFoundError, PermissionError, OSError):
            continue
        if RUNTIME_REFERENCE in payload:
            runtime.append(str(path))
        if any(pattern in payload for pattern in IDENTITY_REFERENCE_PATTERNS):
            identity.append(str(path))
    return {
        "identity_reference_files": sorted(identity),
        "runtime_reference_files": sorted(runtime),
    }


def inspect_transactions() -> list[str]:
    return [
        str(path) for path in TRANSACTION_MARKERS if path.exists() or path.is_symlink()
    ]


def inspect_runtime_backups() -> list[str]:
    backup_root = Path("/var/backups/mcp-core")
    if not backup_root.exists() or backup_root.is_symlink():
        return []
    matches: list[str] = []
    for manifest in backup_root.rglob("manifest"):
        try:
            result = manifest.lstat()
            if (
                not stat.S_ISREG(result.st_mode)
                or result.st_size > MAX_REFERENCE_FILE_SIZE
                or manifest.is_symlink()
            ):
                continue
            if RUNTIME_REFERENCE in manifest.read_bytes():
                matches.append(str(manifest.parent))
        except (FileNotFoundError, PermissionError, OSError):
            continue
    return sorted(matches)


def python_package_owner() -> str:
    completed = subprocess.run(
        ["/usr/bin/dpkg-query", "-S", "/usr/bin/python3.12"],
        check=False,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"},
    )
    if completed.returncode != 0 or ": " not in completed.stdout:
        fail("Unable to identify the host owner of /usr/bin/python3.12")
    packages = sorted(
        {
            line.split(": ", 1)[0]
            for line in completed.stdout.splitlines()
            if ": " in line
        }
    )
    if not packages:
        fail("Host Python package ownership is empty")
    return ",".join(packages)


def inspect_sudo_authority() -> str:
    completed = subprocess.run(
        ["/usr/bin/sudo", "-n", "-l", "-U", SERVICE_ACCOUNT],
        check=False,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"},
    )
    material = completed.stdout + completed.stderr
    if (
        completed.returncode in {0, 1}
        and "is not allowed to run sudo" in material
        and "may run the following commands" not in material
    ):
        return "none"
    fail("Unable to prove that the transitional identity has no sudo authority")


def build_inventory(revision: str) -> dict[str, Any]:
    account, group = resolve_identity()
    runtime = inspect_runtime(group.gr_gid)
    exact_directory(ENVIRONMENT_FILE.parent, 0, 0, 0o751)
    environment = exact_regular_file(ENVIRONMENT_FILE, 0, group.gr_gid, 0o640)
    validate_environment(environment)
    ownership = classify_ownership(ownership_paths(account.pw_uid, group.gr_gid))
    return {
        "backups": {"runtime_reference_paths": inspect_runtime_backups()},
        "dependencies": {
            "host_python_package_owner": python_package_owner(),
            "installed": inspect_installed_references(),
            "uv_runtime_dependency": False,
        },
        "environment": {
            "grammar": "matched",
            "metadata": "root:netbox-mcp:0640",
            "secret_disclosure": False,
        },
        "identity": {
            "gid": group.gr_gid,
            "locked": True,
            "name": SERVICE_ACCOUNT,
            "processes": inspect_processes(account.pw_uid, group.gr_gid),
            "sudo": inspect_sudo_authority(),
            "supplementary_groups": 0,
            "uid": account.pw_uid,
        },
        "ownership": ownership,
        "revision": revision,
        "runtime": runtime,
        "transactions": {"present": inspect_transactions()},
    }


def parse_arguments(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        usage="inventory-netbox-mcp-transitional-state.py [--check]",
        add_help=False,
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("-h", "--help", action="help")
    parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    try:
        parse_arguments(arguments)
        if os.geteuid() != 0:
            fail("Root authority is required for the read-only inventory")
        os.umask(0o077)
        revision = verify_repository()
        print(
            json.dumps(build_inventory(revision), sort_keys=True, separators=(",", ":"))
        )
        print("check_complete=no_changes")
        return 0
    except (InventoryError, UnicodeDecodeError) as error:
        message = (
            str(error)
            if isinstance(error, InventoryError)
            else "C4 metadata is invalid"
        )
        print(f"ERROR: {message}", file=sys.stderr)
        return 78


if __name__ == "__main__":
    raise SystemExit(main())
