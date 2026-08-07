"""Contracts for the persistent C7 NetBox MCP workload boundary."""

from __future__ import annotations

import inspect
import json
import os
import stat
import subprocess
import types
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = REPOSITORY_ROOT / "host" / "manage-netbox-mcp-network"
RECONCILER = REPOSITORY_ROOT / "host" / "reconcile-netbox-mcp-workloads"
NETWORK_SERVICE = REPOSITORY_ROOT / "host" / "mcp-netbox-network.service"
RECONCILE_SERVICE = REPOSITORY_ROOT / "host" / "mcp-netbox-reconcile.service"
RECONCILE_TIMER = REPOSITORY_ROOT / "host" / "mcp-netbox-reconcile.timer"


def load_source(name: str, path: Path):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    source = path.read_text(encoding="utf-8")
    exec(  # noqa: S102 - tests load fixed reviewed repository source paths
        compile(source, str(path), "exec"), module.__dict__
    )
    return module


def result(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


@pytest.mark.parametrize("path", [CONTROLLER, RECONCILER])
def test_c7_python_tools_are_executable_and_compile(path: Path) -> None:
    source = path.read_text(encoding="utf-8")

    compile(source, str(path), "exec")
    assert source.startswith("#!/usr/bin/python3\n")
    # Git preserves only the executable bit; the checkout mode depends on the
    # cloner's umask. The exact 0o755 installed mode is enforced on the host.
    assert path.stat().st_mode & stat.S_IXUSR


@pytest.mark.parametrize("path", [CONTROLLER, RECONCILER])
def test_c7_authoritative_tools_require_root(path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("The repository suite is expected to run without root authority.")

    completed = subprocess.run(
        [str(path), "--check"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert completed.returncode == 78
    assert completed.stdout == ""
    assert completed.stderr == "ERROR: Root authority is required\n"


@pytest.mark.parametrize("path", [CONTROLLER, RECONCILER])
def test_c7_tools_reject_unknown_arguments(path: Path) -> None:
    completed = subprocess.run(
        [str(path), "--unknown"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert completed.returncode == 64
    assert completed.stdout == ""
    assert completed.stderr.startswith("Usage:")


def test_controller_owns_exact_destination_policy_without_credentials() -> None:
    module = load_source("c7_network", CONTROLLER)
    source = CONTROLLER.read_text(encoding="utf-8")

    assert module.NETWORK == "mcp-netbox-egress"
    assert module.BRIDGE == "mcpnb0"
    assert module.SUBNET == "172.30.254.0/28"
    assert module.GATEWAY == "172.30.254.1"
    assert module.NETBOX_IP == "192.0.2.15"
    assert module.POLICY_COMMENT == "mcp-core:netbox:v1"
    assert module.FORWARD_RULES[0][:8] == (
        "-d",
        "192.0.2.15/32",
        "-i",
        "mcpnb0",
        "-p",
        "tcp",
        "-m",
        "tcp",
    )
    assert "443" in module.FORWARD_RULES[0]
    assert module.FORWARD_RULES[-2][-1] == "DROP"
    assert module.FORWARD_RULES[-1][-1] == "DROP"
    assert module.INPUT_RULES[0][-1] == "DROP"
    assert "NETBOX_TOKEN" not in source
    assert "netbox-mcp.env" not in source
    assert "container prune" not in source
    assert "network prune" not in source
    assert "system prune" not in source
    assert "shell=True" not in source


def test_forward_policy_matches_canonical_iptables_nft_rendering(
    monkeypatch,
) -> None:
    module = load_source("c7_canonical_iptables", CONTROLLER)
    rendered = (
        "-N MCP-NETBOX-FWD\n"
        "-A MCP-NETBOX-FWD -d 192.0.2.15/32 -i mcpnb0 -p tcp "
        "-m tcp --dport 443 -m conntrack --ctstate NEW,ESTABLISHED "
        '-m comment --comment "mcp-core:netbox:v1" -j ACCEPT\n'
        "-A MCP-NETBOX-FWD -s 192.0.2.15/32 -o mcpnb0 -p tcp "
        "-m tcp --sport 443 -m conntrack --ctstate RELATED,ESTABLISHED "
        '-m comment --comment "mcp-core:netbox:v1" -j ACCEPT\n'
        "-A MCP-NETBOX-FWD -i mcpnb0 -m comment --comment "
        '"mcp-core:netbox:v1" -j DROP\n'
        "-A MCP-NETBOX-FWD -o mcpnb0 -m comment --comment "
        '"mcp-core:netbox:v1" -j DROP'
    )
    monkeypatch.setattr(module, "iptables", lambda *_args: result(stdout=rendered))

    assert module.custom_chain_state("MCP-NETBOX-FWD", module.FORWARD_RULES) == (
        "exact"
    )

    without_tcp_match = rendered.replace("-m tcp ", "")
    monkeypatch.setattr(
        module, "iptables", lambda *_args: result(stdout=without_tcp_match)
    )
    assert module.custom_chain_state("MCP-NETBOX-FWD", module.FORWARD_RULES) == (
        "drift"
    )


def test_policy_state_distinguishes_absent_exact_drift_and_ambiguity(
    monkeypatch,
) -> None:
    module = load_source("c7_policy_state", CONTROLLER)

    monkeypatch.setattr(module, "inspect_network", lambda: ("absent", None))
    monkeypatch.setattr(module, "custom_chain_state", lambda *_args: "absent")
    monkeypatch.setattr(module, "parent_jump_state", lambda *_args: "absent")
    assert module.policy_state()[0] == "absent"

    monkeypatch.setattr(module, "inspect_network", lambda: ("exact", {}))
    monkeypatch.setattr(module, "custom_chain_state", lambda *_args: "exact")
    monkeypatch.setattr(module, "parent_jump_state", lambda *_args: "exact")
    assert module.policy_state()[0] == "exact"

    monkeypatch.setattr(module, "custom_chain_state", lambda *_args: "drift")
    assert module.policy_state()[0] == "drift"

    monkeypatch.setattr(module, "custom_chain_state", lambda *_args: "ambiguous")
    assert module.policy_state()[0] == "ambiguous"


def test_firewall_ownership_refuses_unmarked_rules(monkeypatch) -> None:
    module = load_source("c7_firewall_ownership", CONTROLLER)

    monkeypatch.setattr(
        module,
        "chain_lines",
        lambda _chain: [("-i", "mcpnb0", "-j", "ACCEPT")],
    )

    assert module.custom_chain_state("example", module.INPUT_RULES) == "ambiguous"


def test_network_rejects_an_endpoint_without_exact_workload_identity(
    monkeypatch,
) -> None:
    module = load_source("c7_network_endpoint", CONTROLLER)
    identifier = "a" * 64
    network = {
        "Name": module.NETWORK,
        "Driver": "bridge",
        "Scope": "local",
        "EnableIPv6": False,
        "IPAM": {"Config": [{"Subnet": module.SUBNET, "Gateway": module.GATEWAY}]},
        "Options": {
            "com.docker.network.bridge.name": module.BRIDGE,
            "com.docker.network.bridge.enable_icc": "false",
            "com.docker.network.bridge.enable_ip_masquerade": "true",
        },
        "Labels": {
            module.BOUNDARY_LABEL: module.BOUNDARY_VALUE,
            module.POLICY_LABEL: module.POLICY_VERSION,
        },
        "Containers": {identifier: {}},
    }

    def fake_docker(*arguments: str, **_kwargs):
        if arguments[:2] == ("network", "inspect"):
            return result(stdout=json.dumps([network]))
        assert arguments[:2] == ("inspect", "--")
        endpoint = {
            "Config": {
                "Labels": {
                    module.WORKLOAD_LABEL: "unknown",
                    module.POLICY_LABEL: module.POLICY_VERSION,
                }
            }
        }
        return result(stdout=json.dumps([endpoint]))

    monkeypatch.setattr(module, "docker", fake_docker)

    assert module.inspect_network()[0] == "ambiguous"


def test_controller_marker_is_root_private_and_contains_only_boundary_identity(
    tmp_path: Path, monkeypatch
) -> None:
    module = load_source("c7_marker", CONTROLLER)
    marker = tmp_path / "network.transaction"
    monkeypatch.setattr(module, "MARKER", marker)

    module.write_marker("apply")

    document = json.loads(marker.read_text(encoding="ascii"))
    assert stat.S_IMODE(marker.stat().st_mode) == 0o600
    assert document == module.marker_payload("apply")
    assert "token" not in marker.read_text(encoding="ascii").lower()


def test_controller_apply_is_read_only_when_boundary_is_exact(
    monkeypatch, capsys
) -> None:
    module = load_source("c7_idempotent", CONTROLLER)
    monkeypatch.setattr(module, "policy_state", lambda: ("exact", {}))
    monkeypatch.setattr(
        module,
        "write_marker",
        lambda _mode: pytest.fail("exact apply must not create a marker"),
    )

    module.apply_boundary()

    assert capsys.readouterr().out == (
        "boundary=exact action=unchanged\napply_complete=no_changes\n"
    )


def test_preflight_accepts_absent_boundary_and_checks_subnet(
    monkeypatch, capsys
) -> None:
    module = load_source("c7_preflight_absent", CONTROLLER)
    states = {
        "network": "absent",
        "forward_chain": "absent",
        "input_chain": "absent",
        "forward_jumps": "absent",
        "input_jumps": "absent",
    }
    calls: list[str] = []
    monkeypatch.setattr(module, "policy_state", lambda: ("absent", states))
    monkeypatch.setattr(
        module, "validate_subnet_available", lambda: calls.append("subnet")
    )

    module.print_preflight()

    output = capsys.readouterr().out
    assert calls == ["subnet"]
    assert "planned=create boundary=absent" in output
    assert "credential=not_read output=sanitized" in output
    assert output.endswith("check_complete=no_changes\n")


def test_preflight_accepts_exact_boundary_without_overlap_probe(
    monkeypatch, capsys
) -> None:
    module = load_source("c7_preflight_exact", CONTROLLER)
    states = {
        name: "exact"
        for name in (
            "network",
            "forward_chain",
            "input_chain",
            "forward_jumps",
            "input_jumps",
        )
    }
    monkeypatch.setattr(module, "policy_state", lambda: ("exact", states))
    monkeypatch.setattr(
        module,
        "validate_subnet_available",
        lambda: pytest.fail("exact boundary must not overlap itself"),
    )

    module.print_preflight()

    assert "planned=unchanged boundary=exact" in capsys.readouterr().out


@pytest.mark.parametrize("state", ["drift", "ambiguous"])
def test_preflight_rejects_unsafe_existing_state(monkeypatch, state: str) -> None:
    module = load_source(f"c7_preflight_{state}", CONTROLLER)
    monkeypatch.setattr(module, "policy_state", lambda: (state, {}))

    with pytest.raises(module.PolicyError, match="requires review"):
        module.print_preflight()


def test_preflight_source_contains_no_mutating_operation() -> None:
    module = load_source("c7_preflight_source", CONTROLLER)
    source = inspect.getsource(module.print_preflight)

    assert "validate_subnet_available()" in source
    assert "create_network" not in source
    assert "install_firewall" not in source
    assert "write_marker" not in source
    assert "delete_" not in source


def test_controller_argument_parser_exposes_exact_preflight_mode() -> None:
    module = load_source("c7_preflight_parser", CONTROLLER)

    assert module.parse_arguments([]) == "check"
    assert module.parse_arguments(["--preflight"]) == "preflight"
    assert module.parse_arguments(["--preflight", "--apply"]) == "invalid"


def test_repair_refuses_to_change_policy_while_sessions_remain(monkeypatch) -> None:
    module = load_source("c7_repair", CONTROLLER)
    monkeypatch.setattr(module, "managed_container_ids", lambda: ["a" * 64])

    with pytest.raises(module.PolicyError, match="sessions remain"):
        module.repair_boundary()


def test_reconciler_terminates_before_invoking_policy_repair() -> None:
    source = inspect.getsource(load_source("c7_reconcile_order", RECONCILER).main)

    assert source.index("terminate_for_policy_repair") < source.index("repair_policy")
    assert "container prune" not in RECONCILER.read_text(encoding="utf-8")
    assert "system prune" not in RECONCILER.read_text(encoding="utf-8")


def test_policy_repair_termination_uses_only_full_owned_ids(
    monkeypatch, tmp_path
) -> None:
    module = load_source("c7_reconcile_termination", RECONCILER)
    identifiers = ["a" * 64, "b" * 64]
    commands: list[tuple[str, ...]] = []

    def fake_docker(_runtime: Path, *arguments: str, **_kwargs):
        commands.append(arguments)
        return result()

    monkeypatch.setattr(module, "docker", fake_docker)
    monkeypatch.setattr(
        module,
        "inspect_container",
        lambda _runtime, _identifier: {
            "Image": module.IMAGE_ID,
            "Config": {
                "Labels": {
                    module.WORKLOAD_LABEL: module.WORKLOAD_VALUE,
                    module.POLICY_LABEL: module.POLICY_VERSION,
                    module.OWNER_PID_LABEL: "123",
                    module.OWNER_START_LABEL: "456",
                }
            },
        },
    )
    monkeypatch.setattr(module, "managed_container_ids", lambda _runtime: [])

    assert module.terminate_for_policy_repair(tmp_path, identifiers) == 2
    assert commands == [
        ("rm", "-f", "--", identifiers[0]),
        ("rm", "-f", "--", identifiers[1]),
    ]


def test_policy_repair_terminates_recognized_and_preserves_unknown(
    monkeypatch, tmp_path: Path
) -> None:
    module = load_source("c7_reconcile_mixed_ownership", RECONCILER)
    recognized = "a" * 64
    unknown = "b" * 64
    removed: list[str] = []

    def fake_inspect(_runtime: Path, identifier: str):
        return {
            "Image": module.IMAGE_ID if identifier == recognized else "sha256:unknown",
            "Config": {
                "Labels": {
                    module.WORKLOAD_LABEL: module.WORKLOAD_VALUE,
                    module.POLICY_LABEL: module.POLICY_VERSION,
                    module.OWNER_PID_LABEL: "123",
                    module.OWNER_START_LABEL: "456",
                }
            },
        }

    def fake_docker(_runtime: Path, *arguments: str, **_kwargs):
        if arguments[:3] == ("rm", "-f", "--"):
            removed.append(arguments[3])
        return result()

    monkeypatch.setattr(module, "inspect_container", fake_inspect)
    monkeypatch.setattr(module, "docker", fake_docker)
    monkeypatch.setattr(module, "managed_container_ids", lambda _runtime: [unknown])

    with pytest.raises(module.ReconcileError, match="Unknown managed containers"):
        module.terminate_for_policy_repair(tmp_path, [recognized, unknown])

    assert removed == [recognized]


def test_policy_repair_preserves_malformed_candidate(
    monkeypatch, tmp_path: Path
) -> None:
    module = load_source("c7_reconcile_malformed_ownership", RECONCILER)
    unknown = "b" * 64
    monkeypatch.setattr(
        module,
        "inspect_container",
        lambda _runtime, _identifier: {
            "Image": module.IMAGE_ID,
            "Config": {"Labels": {module.WORKLOAD_LABEL: module.WORKLOAD_VALUE}},
        },
    )
    monkeypatch.setattr(
        module,
        "docker",
        lambda *_args, **_kwargs: pytest.fail("unknown container must not be removed"),
    )
    monkeypatch.setattr(module, "managed_container_ids", lambda _runtime: [unknown])

    with pytest.raises(module.ReconcileError, match="Unknown managed containers"):
        module.terminate_for_policy_repair(tmp_path, [unknown])


def test_policy_repair_refuses_changed_container_inventory(
    monkeypatch, tmp_path: Path
) -> None:
    module = load_source("c7_reconcile_inventory_race", RECONCILER)
    recognized = "a" * 64
    unexpected = "c" * 64
    monkeypatch.setattr(
        module,
        "inspect_container",
        lambda _runtime, _identifier: {
            "Image": module.IMAGE_ID,
            "Config": {
                "Labels": {
                    module.WORKLOAD_LABEL: module.WORKLOAD_VALUE,
                    module.POLICY_LABEL: module.POLICY_VERSION,
                    module.OWNER_PID_LABEL: "123",
                    module.OWNER_START_LABEL: "456",
                }
            },
        },
    )
    monkeypatch.setattr(module, "docker", lambda *_args, **_kwargs: result())
    monkeypatch.setattr(module, "managed_container_ids", lambda _runtime: [unexpected])

    with pytest.raises(module.ReconcileError, match="inventory changed"):
        module.terminate_for_policy_repair(tmp_path, [recognized])


def test_process_start_parser_handles_spaces_in_process_name(
    monkeypatch, tmp_path: Path
) -> None:
    module = load_source("c7_proc_identity", RECONCILER)
    proc = tmp_path / "proc"
    process = proc / "123"
    process.mkdir(parents=True)
    fields_four_through_twenty_one = " ".join("0" for _ in range(18))
    (process / "stat").write_text(
        f"123 (launcher with spaces) S {fields_four_through_twenty_one} 98765 0\n",
        encoding="ascii",
    )
    monkeypatch.setattr(module, "PROC_ROOT", proc)

    assert module.process_start_ticks(123) == 98_765


def test_reconciler_session_limit_is_eight_hours() -> None:
    module = load_source("c7_reconcile_limit", RECONCILER)

    assert module.SESSION_MAX_SECONDS == 28_800
    assert module.WORKLOAD_VALUE == "netbox"
    assert module.POLICY_VERSION == "1"
    assert module.IMAGE_ID.startswith("sha256:")
    assert len(module.IMAGE_ID) == 71


def test_systemd_units_are_hardened_and_timer_is_deterministic() -> None:
    network = NETWORK_SERVICE.read_text(encoding="utf-8")
    reconcile = RECONCILE_SERVICE.read_text(encoding="utf-8")
    timer = RECONCILE_TIMER.read_text(encoding="utf-8")

    assert (
        "ExecStart=/usr/local/libexec/mcp-core/manage-netbox-mcp-network --apply"
        in network
    )
    assert "RemainAfterExit=yes" in network
    assert "Requires=docker.service" in network
    assert "CapabilityBoundingSet=CAP_NET_ADMIN" in network
    assert (
        "ExecStart=/usr/local/libexec/mcp-core/reconcile-netbox-mcp-workloads --apply"
        in reconcile
    )
    assert "Wants=mcp-netbox-network.service" in reconcile
    for source in (network, reconcile):
        assert "StandardOutput=journal" in source
        assert "StandardError=journal" in source
        assert "NoNewPrivileges=yes" in source
        assert "ProtectSystem=strict" in source
        assert "ReadWritePaths=/run /var/lib/mcp-core" in source
        assert "AF_UNIX AF_NETLINK" in source
    assert "OnBootSec=30s" in timer
    assert "OnUnitActiveSec=30s" in timer
    assert "AccuracySec=1s" in timer
    assert "WantedBy=timers.target" in timer


def test_systemd_units_parse_with_repository_tools(tmp_path: Path) -> None:
    network = NETWORK_SERVICE.read_text(encoding="utf-8").replace(
        "/usr/local/libexec/mcp-core/manage-netbox-mcp-network", str(CONTROLLER)
    )
    reconcile = RECONCILE_SERVICE.read_text(encoding="utf-8").replace(
        "/usr/local/libexec/mcp-core/reconcile-netbox-mcp-workloads", str(RECONCILER)
    )
    staged_network = tmp_path / "mcp-netbox-network.service"
    staged_reconcile = tmp_path / "mcp-netbox-reconcile.service"
    staged_timer = tmp_path / "mcp-netbox-reconcile.timer"
    staged_network.write_text(network, encoding="utf-8")
    staged_reconcile.write_text(reconcile, encoding="utf-8")
    staged_timer.write_text(
        RECONCILE_TIMER.read_text(encoding="utf-8"), encoding="utf-8"
    )

    completed = subprocess.run(
        [
            "/usr/bin/systemd-analyze",
            "verify",
            str(staged_network),
            str(staged_reconcile),
            str(staged_timer),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert completed.returncode == 0, completed.stderr
