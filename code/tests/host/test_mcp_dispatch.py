from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DISPATCHER = REPOSITORY_ROOT / "host" / "mcp-dispatch"
SSHD_CONFIGURATION = REPOSITORY_ROOT / "host" / "sshd-mcp-client.conf"
REJECTION_MESSAGE = "Requested MCP service is not permitted.\n"
MESSAGE_ID = "ad98d5f9222f4eb5b05a40ac580408c2"


def expected_event(reason: str) -> str:
    return "\n".join(
        [
            "ENTRY",
            f"MESSAGE_ID={MESSAGE_ID}",
            "MESSAGE=mcp_dispatch_rejected",
            "PRIORITY=4",
            "SYSLOG_IDENTIFIER=mcp-dispatch",
            "MCP_EVENT=mcp_dispatch_rejected",
            f"MCP_REASON={reason}",
            "",
        ]
    )


def run_dispatcher(
    tmp_path: Path,
    command: str | None,
    *,
    logger_failure: bool = False,
) -> tuple[subprocess.CompletedProcess[str], str]:
    capture = tmp_path / "journal.capture"
    fake_logger = tmp_path / "logger"
    fake_logger.write_text(
        f"""#!/usr/bin/python3
import os
import sys
from pathlib import Path

if sys.argv[1:] != ["--journald"]:
    raise SystemExit(64)
if os.environ.get("FAKE_LOGGER_FAILURE") == "1":
    raise SystemExit(1)
if "SSH_ORIGINAL_COMMAND" in os.environ:
    raise SystemExit(65)
with Path({str(capture)!r}).open("a", encoding="utf-8") as stream:
    stream.write("ENTRY\\n")
    stream.write(sys.stdin.read())
""",
        encoding="utf-8",
    )
    fake_logger.chmod(0o700)

    source = DISPATCHER.read_text(encoding="utf-8")
    assert source.count("/usr/bin/logger") == 2
    instrumented = tmp_path / "mcp-dispatch"
    instrumented.write_text(
        source.replace("/usr/bin/logger", str(fake_logger)),
        encoding="utf-8",
    )
    instrumented.chmod(0o700)

    environment = os.environ.copy()
    if command is None:
        environment.pop("SSH_ORIGINAL_COMMAND", None)
    else:
        environment["SSH_ORIGINAL_COMMAND"] = command
    environment["FAKE_LOGGER_FAILURE"] = "1" if logger_failure else "0"

    result = subprocess.run(
        [str(instrumented)],
        check=False,
        capture_output=True,
        env=environment,
        text=True,
        timeout=5,
    )
    captured = capture.read_text(encoding="utf-8") if capture.exists() else ""
    return result, captured


@pytest.mark.parametrize(
    "command",
    [
        None,
        "",
        " ",
        "smoke-test ",
        " smoke-test",
        "smoke-test extra",
        "smoke-test; id",
        "smoke-test\nid",
        "netbox ",
        " netbox",
        "NETBOX",
        "NetBox",
        "netbox extra",
        '"netbox"',
        "--netbox",
        "netbox; id",
        "netbox\nid",
        "inventory",
        "sftp",
        "/bin/bash",
    ],
)
def test_dispatcher_rejects_every_non_allowlisted_command(
    tmp_path: Path,
    command: str | None,
) -> None:
    result, captured = run_dispatcher(tmp_path, command)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == REJECTION_MESSAGE
    reason = "empty" if command in {None, ""} else "unrecognized"
    assert captured == expected_event(reason)
    if command:
        assert command not in captured


def test_dispatcher_denies_when_journal_submission_fails(tmp_path: Path) -> None:
    result, captured = run_dispatcher(
        tmp_path,
        "b12-raw-command-sentinel",
        logger_failure=True,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == REJECTION_MESSAGE
    assert captured == ""


def test_dispatcher_has_valid_bash_syntax_and_executable_mode() -> None:
    syntax_check = subprocess.run(
        ["/bin/bash", "-n", str(DISPATCHER)],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert syntax_check.returncode == 0, syntax_check.stderr
    assert DISPATCHER.stat().st_mode & stat.S_IXUSR


def test_dispatcher_allowed_path_is_an_exact_noninteractive_exec() -> None:
    source = DISPATCHER.read_text(encoding="utf-8")

    assert 'case "${SSH_ORIGINAL_COMMAND:-}" in' in source
    assert "\n        smoke-test)\n" in source
    assert "exec /usr/bin/sudo -n -- /usr/local/bin/run-mcp-smoke-test" in source
    assert "\n        netbox)\n" in source
    assert "exec /usr/bin/sudo -n -- /usr/local/bin/run-netbox-mcp" in source
    assert source.count("exec /usr/bin/sudo -n --") == 2
    assert "eval" not in source
    assert "/usr/bin/env" not in source


@pytest.mark.parametrize(
    ("command", "launcher"),
    [
        ("smoke-test", "/usr/local/bin/run-mcp-smoke-test"),
        ("netbox", "/usr/local/bin/run-netbox-mcp"),
    ],
)
def test_dispatcher_allowed_routes_exec_only_the_exact_launcher(
    tmp_path: Path,
    command: str,
    launcher: str,
) -> None:
    capture = tmp_path / "sudo.capture"
    fake_sudo = tmp_path / "sudo"
    fake_sudo.write_text(
        f"""#!/usr/bin/python3
import os
import sys
from pathlib import Path

Path({str(capture)!r}).write_text(
    repr((sys.argv[1:], os.environ.get("SSH_ORIGINAL_COMMAND"))),
    encoding="utf-8",
)
sys.stdout.write("protocol-bytes")
sys.stderr.write("live-diagnostic")
""",
        encoding="utf-8",
    )
    fake_sudo.chmod(0o700)
    instrumented = tmp_path / "mcp-dispatch"
    instrumented.write_text(
        DISPATCHER.read_text(encoding="utf-8").replace("/usr/bin/sudo", str(fake_sudo)),
        encoding="utf-8",
    )
    instrumented.chmod(0o700)
    environment = os.environ.copy()
    environment["SSH_ORIGINAL_COMMAND"] = command

    result = subprocess.run(
        [str(instrumented)],
        check=False,
        capture_output=True,
        env=environment,
        text=True,
        timeout=5,
    )

    assert result.returncode == 0
    assert result.stdout == "protocol-bytes"
    assert result.stderr == "live-diagnostic"
    assert capture.read_text(encoding="utf-8") == repr(
        (["-n", "--", launcher], command)
    )


def test_dispatcher_event_schema_is_literal_and_bounded() -> None:
    source = DISPATCHER.read_text(encoding="utf-8")

    assert source.count("/usr/bin/logger --journald") == 2
    assert source.count(f"MESSAGE_ID={MESSAGE_ID}") == 2
    assert source.count("MESSAGE=mcp_dispatch_rejected") == 2
    assert source.count("PRIORITY=4") == 2
    assert source.count("SYSLOG_IDENTIFIER=mcp-dispatch") == 2
    assert source.count("MCP_EVENT=mcp_dispatch_rejected") == 2
    assert source.count("MCP_REASON=empty") == 1
    assert source.count("MCP_REASON=unrecognized") == 1
    assert source.count('"${SSH_ORIGINAL_COMMAND:-}"') == 1
    assert source.count("unset SSH_ORIGINAL_COMMAND") == 2
    assert "MCP_REASON=${" not in source
    assert "MESSAGE=${" not in source


def test_sshd_fragment_contains_the_complete_account_boundary() -> None:
    directives = {
        line.strip()
        for line in SSHD_CONFIGURATION.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }

    assert {
        "AllowUsers mcp-client",
        "Match User mcp-client",
        "AuthenticationMethods publickey",
        "PubkeyAuthentication yes",
        "PasswordAuthentication no",
        "KbdInteractiveAuthentication no",
        "GSSAPIAuthentication no",
        "ForceCommand /usr/local/bin/mcp-dispatch",
        "DisableForwarding yes",
        "AllowAgentForwarding no",
        "AllowTcpForwarding no",
        "AllowStreamLocalForwarding no",
        "X11Forwarding no",
        "PermitTTY no",
        "PermitTunnel no",
        "PermitUserRC no",
        "Match all",
    } == directives


def test_sshd_fragment_closes_the_match_scope() -> None:
    lines = [
        line.strip()
        for line in SSHD_CONFIGURATION.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    assert lines[0] == "AllowUsers mcp-client"
    assert lines[-1] == "Match all"
