#!/usr/bin/python3
"""Transactionally retire or restore the inactive C4 NetBox MCP host runtime."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any

REPOSITORY_ROOT = Path("/opt/mcp-core")
RETIREMENT_TOOL = REPOSITORY_ROOT / "scripts/retire-netbox-mcp-host-runtime.py"
RETIREMENT_RELATIVE = Path("scripts/retire-netbox-mcp-host-runtime.py")
INSPECTOR = REPOSITORY_ROOT / "scripts/inventory-netbox-mcp-transitional-state.py"
INSPECTOR_RELATIVE = Path("scripts/inventory-netbox-mcp-transitional-state.py")
INSTALLER = REPOSITORY_ROOT / "scripts/install-netbox-mcp.sh"
PLATFORM_VALIDATOR = REPOSITORY_ROOT / "scripts/validate-netbox-mcp-launcher.py"
PRODUCT_VALIDATOR = REPOSITORY_ROOT / "scripts/validate-netbox-mcp-service.py"
SMOKE_CLIENT = REPOSITORY_ROOT / "scripts/smoke-client.py"
PROJECT_PYTHON = REPOSITORY_ROOT / ".venv/bin/python"
RUNTIME_BASE = Path("/opt/mcp-runtime")
RUNTIME_ROOT = RUNTIME_BASE / "netbox-mcp-server"
RELEASES_ROOT = RUNTIME_ROOT / "releases"
CURRENT_LINK = RUNTIME_ROOT / "current"
EXPECTED_RELEASE = "v1.2.1-8d02e9a4fe0d"
EXPECTED_CURRENT = f"releases/{EXPECTED_RELEASE}"
ENVIRONMENT_FILE = Path("/etc/mcp-core/netbox-mcp.env")
SERVICE_ACCOUNT = "netbox-mcp"
STATE_DIRECTORY = Path("/var/lib/mcp-core")
MARKER = STATE_DIRECTORY / "retire-netbox-mcp-host-runtime.transaction"
BACKUP_PARENT = Path("/var/backups/mcp-core")
BACKUP_ROOT = BACKUP_PARENT / "netbox-runtime-retirement"
ARCHIVE_NAME = "netbox-mcp-server.tar"
MANIFEST_NAME = "manifest"
MANIFEST_KEYS = (
    "version",
    "repository_head",
    "runtime",
    "release",
    "archive",
    "archive_sha256",
    "node_count",
    "state",
)
MAX_ARCHIVE_MEMBERS = 100_000
MAX_ARCHIVE_SIZE = 2 * 1024 * 1024 * 1024
MAX_MANIFEST_SIZE = 4096
MAX_VALIDATOR_OUTPUT = 1024 * 1024
REVISION_PATTERN = re.compile(r"[0-9a-f]{40}")
DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}")


class RetirementError(RuntimeError):
    """A sanitized C4 retirement failure safe for operator output."""


def fail(message: str) -> None:
    raise RetirementError(message)


def handle_signal(signum: int, _frame: object) -> None:
    raise RetirementError(f"C4 retirement interrupted by signal {signum}")


def fixed_environment() -> dict[str, str]:
    return {
        "HOME": "/root",
        "XDG_CONFIG_HOME": "/nonexistent",
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": "/opt/mcp-core/.venv/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }


def run_git(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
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
        env=fixed_environment(),
    )


def verify_repository() -> str:
    if RETIREMENT_TOOL.resolve() != RETIREMENT_TOOL or RETIREMENT_TOOL.is_symlink():
        fail(f"Retirement tool must run from {RETIREMENT_TOOL}")
    if run_git("rev-parse", "--show-toplevel").stdout.strip() != str(REPOSITORY_ROOT):
        fail("Unexpected Git worktree")
    if run_git("status", "--porcelain=v1", "--untracked-files=all").stdout:
        fail("Repository must be clean, including untracked files and submodules")
    for relative, path in (
        (RETIREMENT_RELATIVE, RETIREMENT_TOOL),
        (INSPECTOR_RELATIVE, INSPECTOR),
    ):
        tracked = run_git("ls-files", "--error-unmatch", str(relative), check=False)
        if tracked.returncode != 0:
            fail("C13 retirement authority is not tracked by the accepted revision")
        committed = run_git("rev-parse", f"HEAD:{relative}").stdout.strip()
        working = run_git("hash-object", str(path)).stdout.strip()
        if not committed or committed != working:
            fail("C13 retirement authority differs from committed HEAD")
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


def exact_file_metadata(
    path: Path, uid: int, gid: int, mode: int, maximum: int
) -> os.stat_result:
    try:
        result = path.lstat()
    except FileNotFoundError:
        fail(f"Required file is absent: {path}")
    if (
        not stat.S_ISREG(result.st_mode)
        or path.is_symlink()
        or result.st_nlink != 1
        or result.st_size > maximum
        or (result.st_uid, result.st_gid, stat.S_IMODE(result.st_mode))
        != (uid, gid, mode)
    ):
        fail(f"File metadata differs from the accepted state: {path}")
    return result


def exact_file(path: Path, uid: int, gid: int, mode: int, maximum: int) -> bytes:
    exact_file_metadata(path, uid, gid, mode, maximum)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        chunks: list[bytes] = []
        while chunk := os.read(descriptor, 65_536):
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        while chunk := os.read(descriptor, 1024 * 1024):
            digest.update(chunk)
    finally:
        os.close(descriptor)
    return digest.hexdigest()


def load_inspector() -> ModuleType:
    specification = importlib.util.spec_from_file_location(
        "mcp_core_c13_inventory", INSPECTOR
    )
    if specification is None or specification.loader is None:
        fail("Unable to load the committed C13 inventory authority")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def run_sanitized(
    command: list[str], category: str
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        env=fixed_environment(),
        cwd=REPOSITORY_ROOT,
    )
    if (
        len(completed.stdout.encode()) + len(completed.stderr.encode())
        > MAX_VALIDATOR_OUTPUT
    ):
        fail(f"{category} output exceeded its private bound")
    if completed.returncode != 0:
        fail(f"{category} failed")
    return completed


def run_inventory(revision: str) -> dict[str, Any]:
    completed = run_sanitized(
        [str(PROJECT_PYTHON), str(INSPECTOR), "--check"],
        "C4-C6 transitional-state inventory",
    )
    lines = completed.stdout.splitlines()
    if len(lines) != 2 or lines[1] != "check_complete=no_changes":
        fail("C4-C6 transitional-state inventory output is invalid")
    try:
        inventory = json.loads(lines[0])
    except json.JSONDecodeError:
        fail("C4-C6 transitional-state inventory output is invalid")
    if not isinstance(inventory, dict) or inventory.get("revision") != revision:
        fail("C4-C6 transitional-state inventory revision differs")
    return inventory


def validate_prestate(inventory: dict[str, Any]) -> tuple[int, int]:
    try:
        identity = inventory["identity"]
        ownership = inventory["ownership"]
        dependencies = inventory["dependencies"]
        installed = dependencies["installed"]
        runtime = inventory["runtime"]
        transactions = inventory["transactions"]["present"]
        backups = inventory["backups"]["runtime_reference_paths"]
        environment = inventory["environment"]
    except (KeyError, TypeError):
        fail("C4-C6 transitional-state inventory schema is invalid")
    if (
        identity.get("name") != SERVICE_ACCOUNT
        or identity.get("locked") is not True
        or identity.get("processes") != 0
        or identity.get("sudo") != "none"
        or identity.get("supplementary_groups") != 0
        or not isinstance(identity.get("uid"), int)
        or not isinstance(identity.get("gid"), int)
        or ownership.get("environment_nodes") != 1
        or not isinstance(ownership.get("runtime_nodes"), int)
        or ownership["runtime_nodes"] <= 0
        or ownership.get("unexpected_paths") != []
        or installed.get("runtime_reference_files") != []
        or installed.get("identity_reference_files")
        != ["/usr/local/bin/run-netbox-mcp"]
        or dependencies.get("host_python_package_owner") != "python3.12-minimal"
        or dependencies.get("uv_runtime_dependency") is not False
        or runtime.get("current_release") != EXPECTED_RELEASE
        or runtime.get("release_count") != 1
        or runtime.get("release_metadata") != "matched"
        or runtime.get("selector") != "matched"
        or transactions != []
        or backups != []
        or environment
        != {
            "grammar": "matched",
            "metadata": "root:netbox-mcp:0640",
            "secret_disclosure": False,
        }
    ):
        fail("C4-C6 transitional-state inventory is not retirement-ready")
    return identity["uid"], identity["gid"]


def validate_runtime_with_installer() -> None:
    run_sanitized([str(INSTALLER), "--check"], "exact C4 runtime validation")


def runtime_node_count(root: Path = RUNTIME_ROOT) -> int:
    if root.is_symlink() or not root.is_dir():
        fail("C4 runtime root is unavailable for bounded inventory")
    count = 1
    stack = [root]
    while stack:
        directory = stack.pop()
        try:
            entries = list(os.scandir(directory))
        except OSError:
            fail("Unable to enumerate the C4 runtime")
        for entry in entries:
            count += 1
            if count > MAX_ARCHIVE_MEMBERS:
                fail("C4 runtime exceeds the archive member bound")
            if entry.is_dir(follow_symlinks=False):
                stack.append(Path(entry.path))
    return count


def backup_directory(revision: str) -> Path:
    if REVISION_PATTERN.fullmatch(revision) is None:
        fail("Repository revision is invalid")
    return BACKUP_ROOT / f"{EXPECTED_RELEASE}-{revision[:12]}"


def validate_backup_parent(path: Path, mode: int) -> None:
    exact_directory(path, 0, 0, mode)


def ensure_backup_parents() -> tuple[bool, bool]:
    created_parent = False
    created_root = False
    validate_backup_parent(Path("/var/backups"), 0o755)
    if not BACKUP_PARENT.exists() and not BACKUP_PARENT.is_symlink():
        os.mkdir(BACKUP_PARENT, 0o700)
        os.chown(BACKUP_PARENT, 0, 0)
        fsync_directory(BACKUP_PARENT.parent)
        created_parent = True
    validate_backup_parent(BACKUP_PARENT, 0o700)
    if not BACKUP_ROOT.exists() and not BACKUP_ROOT.is_symlink():
        os.mkdir(BACKUP_ROOT, 0o700)
        os.chown(BACKUP_ROOT, 0, 0)
        fsync_directory(BACKUP_PARENT)
        created_root = True
    validate_backup_parent(BACKUP_ROOT, 0o700)
    return created_parent, created_root


def safe_member_name(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        not name
        or name.startswith("/")
        or "\x00" in name
        or ".." in path.parts
        or not path.parts
        or path.parts[0] != RUNTIME_ROOT.name
    ):
        fail("C4 recovery archive contains an unsafe member path")
    return path


def safe_link_target(member: tarfile.TarInfo) -> None:
    target = PurePosixPath(member.linkname)
    if target.is_absolute():
        if member.linkname != "/usr/bin/python3.12":
            fail("C4 recovery archive contains an unsafe absolute link")
        return
    combined = PurePosixPath(member.name).parent.joinpath(target)
    parts: list[str] = []
    for part in combined.parts:
        if part in {"", "."}:
            continue
        if part == "..":
            if not parts:
                fail("C4 recovery archive link escapes its root")
            parts.pop()
        else:
            parts.append(part)
    if not parts or parts[0] != RUNTIME_ROOT.name:
        fail("C4 recovery archive link escapes its root")


def validate_archive_members(
    archive: Path, expected_count: int, service_gid: int
) -> list[tarfile.TarInfo]:
    if expected_count <= 0 or expected_count > MAX_ARCHIVE_MEMBERS:
        fail("C4 recovery archive member count is invalid")
    try:
        with tarfile.open(archive, mode="r:") as bundle:
            members = bundle.getmembers()
    except (OSError, tarfile.TarError):
        fail("C4 recovery archive is unreadable")
    if len(members) != expected_count:
        fail("C4 recovery archive member count differs")
    names: set[str] = set()
    for member in members:
        path = safe_member_name(member.name)
        if member.name in names:
            fail("C4 recovery archive contains duplicate members")
        names.add(member.name)
        if not (member.isdir() or member.isfile() or member.issym()):
            fail("C4 recovery archive contains an unsupported member type")
        if member.uid != 0:
            fail("C4 recovery archive ownership differs from the accepted boundary")
        if not member.issym() and member.mode & 0o6022:
            fail("C4 recovery archive contains unsafe mode bits")
        if member.issym():
            safe_link_target(member)
        parts = path.parts
        if parts in {
            (RUNTIME_ROOT.name,),
            (RUNTIME_ROOT.name, "releases"),
        }:
            exact = member.isdir() and member.gid == 0 and member.mode == 0o755
        elif parts == (RUNTIME_ROOT.name, "current"):
            exact = (
                member.issym()
                and member.gid == 0
                and member.linkname == EXPECTED_CURRENT
            )
        elif len(parts) >= 3 and parts[:3] == (
            RUNTIME_ROOT.name,
            "releases",
            EXPECTED_RELEASE,
        ):
            exact = member.gid == service_gid and (
                member.issym()
                or (member.isdir() and member.mode == 0o550)
                or (member.isfile() and member.mode in {0o440, 0o550})
            )
        else:
            exact = False
        if not exact:
            fail("C4 recovery archive structure or metadata differs")
    required = {
        RUNTIME_ROOT.name,
        f"{RUNTIME_ROOT.name}/releases",
        f"{RUNTIME_ROOT.name}/current",
        f"{RUNTIME_ROOT.name}/releases/{EXPECTED_RELEASE}",
    }
    if not required.issubset(names):
        fail("C4 recovery archive lacks required exact members")
    return members


def manifest_bytes(revision: str, archive_digest: str, node_count: int) -> bytes:
    if (
        REVISION_PATTERN.fullmatch(revision) is None
        or DIGEST_PATTERN.fullmatch(archive_digest) is None
        or node_count <= 0
        or node_count > MAX_ARCHIVE_MEMBERS
    ):
        fail("C4 recovery manifest values are invalid")
    return (
        "version=1\n"
        f"repository_head={revision}\n"
        f"runtime={RUNTIME_ROOT}\n"
        f"release={EXPECTED_RELEASE}\n"
        f"archive={ARCHIVE_NAME}\n"
        f"archive_sha256={archive_digest}\n"
        f"node_count={node_count}\n"
        "state=pre_retirement\n"
    ).encode("ascii")


def parse_manifest(payload: bytes) -> dict[str, str]:
    try:
        text = payload.decode("ascii")
    except UnicodeDecodeError:
        fail("C4 recovery manifest grammar is invalid")
    if not text.endswith("\n") or "\r" in text or "\x00" in text:
        fail("C4 recovery manifest grammar is invalid")
    lines = text[:-1].split("\n")
    if len(lines) != len(MANIFEST_KEYS):
        fail("C4 recovery manifest grammar is invalid")
    parsed: dict[str, str] = {}
    for expected, line in zip(MANIFEST_KEYS, lines, strict=True):
        key, separator, value = line.partition("=")
        if separator != "=" or key != expected or not value:
            fail("C4 recovery manifest grammar is invalid")
        parsed[key] = value
    if (
        parsed["version"] != "1"
        or REVISION_PATTERN.fullmatch(parsed["repository_head"]) is None
        or parsed["runtime"] != str(RUNTIME_ROOT)
        or parsed["release"] != EXPECTED_RELEASE
        or parsed["archive"] != ARCHIVE_NAME
        or DIGEST_PATTERN.fullmatch(parsed["archive_sha256"]) is None
        or not parsed["node_count"].isdigit()
        or not 0 < int(parsed["node_count"]) <= MAX_ARCHIVE_MEMBERS
        or parsed["state"] != "pre_retirement"
    ):
        fail("C4 recovery manifest grammar is invalid")
    return parsed


def write_atomic(path: Path, payload: bytes, mode: int) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, mode)
        os.fchown(descriptor, 0, 0)
        written = 0
        while written < len(payload):
            written += os.write(descriptor, payload[written:])
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = -1
        os.replace(temporary, path)
        fsync_directory(path.parent)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)


def create_marker(
    revision: str, backup: Path, prestate: str = "exact_c4_runtime_present"
) -> None:
    exact_directory(STATE_DIRECTORY, 0, 0, 0o700)
    if MARKER.exists() or MARKER.is_symlink():
        fail(f"Incomplete C4 retirement transaction exists: {MARKER}")
    if prestate not in {"exact_c4_runtime_present", "c4_runtime_absent"}:
        fail("C4 retirement marker prestate is invalid")
    payload = (
        "version=1\n"
        f"repository_head={revision}\n"
        f"runtime={RUNTIME_ROOT}\n"
        f"backup={backup}\n"
        f"prestate={prestate}\n"
    ).encode("ascii")
    write_atomic(MARKER, payload, 0o600)


def parse_marker(revision: str) -> Path:
    payload = exact_file(MARKER, 0, 0, 0o600, MAX_MANIFEST_SIZE)
    try:
        lines = payload.decode("ascii").splitlines()
    except UnicodeDecodeError:
        fail("C4 retirement marker grammar is invalid")
    if (
        len(lines) != 5
        or lines[0] != "version=1"
        or REVISION_PATTERN.fullmatch(lines[1].removeprefix("repository_head=")) is None
        or lines[2] != f"runtime={RUNTIME_ROOT}"
        or not lines[3].startswith(f"backup={BACKUP_ROOT}/")
        or lines[4]
        not in {
            "prestate=exact_c4_runtime_present",
            "prestate=c4_runtime_absent",
        }
    ):
        fail("C4 retirement marker grammar is invalid")
    marker_revision = lines[1].split("=", 1)[1]
    exists = run_git("cat-file", "-e", f"{marker_revision}^{{commit}}", check=False)
    ancestor = run_git(
        "merge-base", "--is-ancestor", marker_revision, revision, check=False
    )
    tracked = run_git(
        "cat-file", "-e", f"{marker_revision}:{RETIREMENT_RELATIVE}", check=False
    )
    if exists.returncode != 0 or ancestor.returncode != 0 or tracked.returncode != 0:
        fail("C4 retirement marker revision is not accepted")
    backup = Path(lines[3].split("=", 1)[1])
    if backup != backup_directory(marker_revision):
        fail("C4 retirement marker backup path is invalid")
    return backup


def remove_marker() -> None:
    MARKER.unlink()
    fsync_directory(STATE_DIRECTORY)


def create_backup(revision: str, service_gid: int, node_count: int) -> Path:
    created_parent, created_root = ensure_backup_parents()
    backup = backup_directory(revision)
    if backup.exists() or backup.is_symlink():
        fail("C4 recovery backup target already exists")
    os.mkdir(backup, 0o700)
    os.chown(backup, 0, 0)
    fsync_directory(BACKUP_ROOT)
    archive = backup / ARCHIVE_NAME
    try:
        with tarfile.open(
            archive,
            mode="w",
            format=tarfile.PAX_FORMAT,
            dereference=False,
        ) as bundle:
            bundle.add(RUNTIME_ROOT, arcname=RUNTIME_ROOT.name, recursive=True)
        os.chown(archive, 0, 0)
        os.chmod(archive, 0o600)
        descriptor = os.open(archive, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        exact_file_metadata(archive, 0, 0, 0o600, MAX_ARCHIVE_SIZE)
        if archive.lstat().st_size <= 0:
            fail("C4 recovery archive is empty")
        validate_archive_members(archive, node_count, service_gid)
        digest = sha256_file(archive)
        write_atomic(
            backup / MANIFEST_NAME, manifest_bytes(revision, digest, node_count), 0o600
        )
        fsync_directory(backup)
        return backup
    except BaseException:
        try:
            if backup.exists() and not backup.is_symlink():
                shutil.rmtree(backup)
            if backup.exists() or backup.is_symlink():
                fail("Incomplete C4 recovery backup could not be removed")
            if created_root:
                BACKUP_ROOT.rmdir()
                fsync_directory(BACKUP_PARENT)
            if created_parent:
                BACKUP_PARENT.rmdir()
                fsync_directory(BACKUP_PARENT.parent)
        except Exception as cleanup_error:
            raise RetirementError(
                "C4 recovery backup creation and cleanup failed"
            ) from cleanup_error
        raise


def validate_backup(
    backup: Path, service_gid: int, current_revision: str
) -> dict[str, str]:
    exact_directory(BACKUP_ROOT, 0, 0, 0o700)
    exact_directory(backup, 0, 0, 0o700)
    manifest = parse_manifest(
        exact_file(backup / MANIFEST_NAME, 0, 0, 0o600, MAX_MANIFEST_SIZE)
    )
    archive = backup / ARCHIVE_NAME
    exact_file_metadata(archive, 0, 0, 0o600, MAX_ARCHIVE_SIZE)
    if archive.lstat().st_size <= 0:
        fail("C4 recovery archive is empty")
    manifest_revision = manifest["repository_head"]
    if backup != backup_directory(manifest_revision):
        fail("C4 recovery backup path differs from its manifest")
    exists = run_git("cat-file", "-e", f"{manifest_revision}^{{commit}}", check=False)
    ancestor = run_git(
        "merge-base", "--is-ancestor", manifest_revision, current_revision, check=False
    )
    tracked = run_git(
        "cat-file", "-e", f"{manifest_revision}:{RETIREMENT_RELATIVE}", check=False
    )
    if exists.returncode != 0 or ancestor.returncode != 0 or tracked.returncode != 0:
        fail("C4 recovery backup revision is not accepted")
    if sha256_file(archive) != manifest["archive_sha256"]:
        fail("C4 recovery archive digest differs from its manifest")
    validate_archive_members(archive, int(manifest["node_count"]), service_gid)
    return manifest


def remove_runtime() -> None:
    if RUNTIME_ROOT != Path("/opt/mcp-runtime/netbox-mcp-server"):
        fail("C4 retirement target is not the exact approved runtime")
    if RUNTIME_ROOT.is_symlink() or not RUNTIME_ROOT.is_dir():
        fail("C4 retirement target is not an exact directory")
    shutil.rmtree(RUNTIME_ROOT)
    fsync_directory(RUNTIME_BASE)
    if RUNTIME_ROOT.exists() or RUNTIME_ROOT.is_symlink():
        fail("C4 runtime retirement did not remove the exact target")


def remove_transaction_runtime() -> None:
    """Remove only transaction-owned partial state before exact restoration."""

    if not RUNTIME_ROOT.exists() and not RUNTIME_ROOT.is_symlink():
        return
    if RUNTIME_ROOT != Path("/opt/mcp-runtime/netbox-mcp-server"):
        fail("C4 transaction cleanup target is not exact")
    if RUNTIME_ROOT.is_symlink() or not RUNTIME_ROOT.is_dir():
        fail("C4 transaction cleanup found an ambiguous runtime target")
    shutil.rmtree(RUNTIME_ROOT)
    fsync_directory(RUNTIME_BASE)


def extract_member(member: tarfile.TarInfo, destination: str) -> tarfile.TarInfo:
    del destination
    return member


def restore_backup(backup: Path, service_gid: int, revision: str) -> None:
    manifest = validate_backup(backup, service_gid, revision)
    staging = Path(tempfile.mkdtemp(prefix=".netbox-mcp-restore.", dir=RUNTIME_BASE))
    os.chown(staging, 0, 0)
    os.chmod(staging, 0o700)
    candidate = staging / RUNTIME_ROOT.name
    activated = False
    try:
        with tarfile.open(backup / ARCHIVE_NAME, mode="r:") as bundle:
            bundle.extractall(
                path=staging,
                members=bundle.getmembers(),
                numeric_owner=True,
                filter=extract_member,
            )
        if runtime_node_count(candidate) != int(manifest["node_count"]):
            fail("Restored C4 runtime member count differs")
        if RUNTIME_ROOT.exists() or RUNTIME_ROOT.is_symlink():
            fail("C4 runtime target is occupied during recovery")
        os.rename(candidate, RUNTIME_ROOT)
        activated = True
        fsync_directory(RUNTIME_BASE)
        staging.rmdir()
        validate_runtime_with_installer()
    except BaseException:
        if not activated:
            shutil.rmtree(staging, ignore_errors=True)
        raise


def post_retirement_validation(service_uid: int, service_gid: int) -> None:
    if RUNTIME_ROOT.exists() or RUNTIME_ROOT.is_symlink():
        fail("C4 runtime remains after retirement")
    inspector = load_inspector()
    ownership = inspector.classify_ownership(
        inspector.ownership_paths(service_uid, service_gid)
    )
    if ownership != {
        "environment_nodes": 1,
        "runtime_nodes": 0,
        "unexpected_paths": [],
    }:
        fail("Transitional ownership differs after C4 retirement")
    if inspector.inspect_processes(service_uid, service_gid) != 0:
        fail("The transitional identity owns a process after C4 retirement")
    if inspector.inspect_sudo_authority() != "none":
        fail("The transitional identity gained sudo authority")
    references = inspector.inspect_installed_references()
    if references != {
        "identity_reference_files": ["/usr/local/bin/run-netbox-mcp"],
        "runtime_reference_files": [],
    }:
        fail("Installed references differ after C4 retirement")
    run_sanitized(
        [str(PROJECT_PYTHON), str(PLATFORM_VALIDATOR), "--check"],
        "post-retirement launcher validation",
    )
    run_sanitized(
        [str(PROJECT_PYTHON), str(PRODUCT_VALIDATOR), "--launcher"],
        "post-retirement local NetBox validation",
    )
    run_sanitized(
        [str(PROJECT_PYTHON), str(SMOKE_CLIENT), "--launcher"],
        "post-retirement smoke validation",
    )


def apply_retirement(revision: str, inventory: dict[str, Any]) -> None:
    service_uid, service_gid = validate_prestate(inventory)
    validate_runtime_with_installer()
    node_count = runtime_node_count()
    planned_backup = backup_directory(revision)
    if BACKUP_ROOT.exists() or BACKUP_ROOT.is_symlink():
        fail("C4 retirement backup root already exists before the first transaction")
    create_marker(revision, planned_backup)
    backup: Path | None = None
    runtime_mutation_started = False
    try:
        backup = create_backup(revision, service_gid, node_count)
        runtime_mutation_started = True
        remove_runtime()
        post_retirement_validation(service_uid, service_gid)
        remove_marker()
    except BaseException as error:
        restored = False
        try:
            if runtime_mutation_started and backup is not None:
                remove_transaction_runtime()
                restore_backup(backup, service_gid, revision)
                restored = True
            if restored or not runtime_mutation_started:
                if not runtime_mutation_started and (
                    BACKUP_ROOT.exists() or BACKUP_ROOT.is_symlink()
                ):
                    fail("Incomplete C4 recovery backup state remains")
                remove_marker()
        except Exception:  # noqa: BLE001 - marker must survive rollback failure
            print(
                f"ERROR: C4 retirement failed; marker retained at {MARKER}",
                file=sys.stderr,
            )
            raise RetirementError("Automatic C4 runtime restoration failed") from error
        disposition = "exact runtime restored" if restored else "runtime unchanged"
        raise RetirementError(f"C4 retirement failed; {disposition}") from error
    print(
        f"retired={RUNTIME_ROOT} backup={backup} backup_mode=root:root:0600 "
        f"members={node_count}"
    )
    print(
        "validation=launcher_local_netbox_smoke ownership_exact secret_disclosure=false"
    )
    print("apply_complete=c4_runtime_retired recovery_backup=retained")


def locate_recovery_backup(revision: str) -> Path:
    if MARKER.exists() or MARKER.is_symlink():
        return parse_marker(revision)
    if not BACKUP_ROOT.exists() or BACKUP_ROOT.is_symlink():
        fail("No C4 recovery backup exists")
    validate_backup_parent(BACKUP_ROOT, 0o700)
    candidates = sorted(
        item
        for item in BACKUP_ROOT.iterdir()
        if item.is_dir() and not item.is_symlink() and (item / MANIFEST_NAME).is_file()
    )
    if len(candidates) != 1:
        fail("C4 recovery requires exactly one retained backup")
    return candidates[0]


def recover_runtime(revision: str) -> None:
    try:
        service = pwd.getpwnam(SERVICE_ACCOUNT)
    except KeyError:
        fail("The transitional service identity is unavailable for C4 recovery")
    backup = locate_recovery_backup(revision)
    validate_backup(backup, service.pw_gid, revision)
    marker_present = MARKER.exists() or MARKER.is_symlink()
    if RUNTIME_ROOT.exists() or RUNTIME_ROOT.is_symlink():
        if marker_present:
            remove_transaction_runtime()
        else:
            validate_runtime_with_installer()
            print("recovery=no_changes runtime=already_present backup=retained")
            return
    elif not marker_present:
        create_marker(revision, backup, "c4_runtime_absent")
    restore_backup(backup, service.pw_gid, revision)
    if MARKER.exists() or MARKER.is_symlink():
        remove_marker()
    print(f"recovered={RUNTIME_ROOT} backup={backup} backup_retained=true")
    print("recovery_complete=exact_c4_runtime_restored")


def check_retirement(revision: str, inventory: dict[str, Any]) -> None:
    _, service_gid = validate_prestate(inventory)
    validate_runtime_with_installer()
    node_count = runtime_node_count()
    projected = backup_directory(revision)
    if BACKUP_ROOT.exists() or BACKUP_ROOT.is_symlink():
        fail("C4 retirement backup root already exists before the first transaction")
    validate_archive_members_for_source(service_gid)
    print(
        f"planned=archive_and_retire runtime={RUNTIME_ROOT} release={EXPECTED_RELEASE} "
        f"members={node_count} backup={projected}"
    )
    print("preserve=python3.12-minimal uv_runtime_dependency=false c5=true c6=true")
    print("validation=automatic_restore launcher_local_netbox_smoke remote_deferred")
    print("check_complete=no_changes")


def validate_archive_members_for_source(service_gid: int) -> None:
    release = RELEASES_ROOT / EXPECTED_RELEASE
    exact_directory(RUNTIME_ROOT, 0, 0, 0o755)
    exact_directory(RELEASES_ROOT, 0, 0, 0o755)
    exact_directory(release, 0, service_gid, 0o550)
    if not CURRENT_LINK.is_symlink() or os.readlink(CURRENT_LINK) != EXPECTED_CURRENT:
        fail("C4 runtime selector differs before archival")


def parse_arguments(arguments: list[str] | None = None) -> str:
    parser = argparse.ArgumentParser(
        usage="retire-netbox-mcp-host-runtime.py [--check|--apply|--recover]",
        add_help=False,
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--recover", action="store_true")
    parser.add_argument("-h", "--help", action="help")
    namespace = parser.parse_args(arguments)
    if namespace.apply:
        return "apply"
    if namespace.recover:
        return "recover"
    return "check"


def main(arguments: list[str] | None = None) -> int:
    try:
        parse = sys.argv[1:] if arguments is None else arguments
        mode = parse_arguments(parse)
        if os.geteuid() != 0:
            fail("Root authority is required for check, apply, and recovery modes")
        os.umask(0o077)
        signal.signal(signal.SIGHUP, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)
        revision = verify_repository()
        if mode == "recover":
            recover_runtime(revision)
        else:
            if MARKER.exists() or MARKER.is_symlink():
                fail(f"Incomplete C4 retirement transaction exists: {MARKER}")
            inventory = run_inventory(revision)
            if mode == "apply":
                apply_retirement(revision, inventory)
            else:
                check_retirement(revision, inventory)
        return 0
    except (OSError, subprocess.SubprocessError, RetirementError) as error:
        message = str(error)
        if not isinstance(error, RetirementError):
            message = "C4 retirement encountered an operating-system failure"
        print(f"ERROR: {message}", file=sys.stderr)
        return 78


if __name__ == "__main__":
    raise SystemExit(main())
