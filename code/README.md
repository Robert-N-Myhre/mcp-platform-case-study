# Code as Process Evidence

These are working files from the private repository, included because they
prove engineering claims the prose can only assert. Each file carries its
focused test suite, and the tests run unmodified in this tree:

```bash
python3 -m pytest code/tests -q     # requires Python 3.10+ and pytest; 81 tests, ~2 s
```

The suites pass after the sanitization substitutions documented in
[PUBLICATION_NOTES.md](../PUBLICATION_NOTES.md) because addresses and
hostnames were replaced consistently in code and tests together.

## host/mcp-dispatch (57 lines)

The entire remote attack surface of the platform, small enough to audit in
one sitting. OpenSSH forces every connection from the restricted account
into this dispatcher; it treats `SSH_ORIGINAL_COMMAND` purely as data,
recognizes exactly two service tokens, and rejects everything else with a
generic error while logging only a fixed, sanitized journald record — the
raw input is unset before the logger runs, so rejected input can never
reach the journal. Paired with `host/sshd-mcp-client.conf`, which removes
PTY, forwarding, tunnel, and rc-file facilities at the SSH layer.

Tests: `tests/host/test_mcp_dispatch.py` — allowlist behavior, empty and
unrecognized rejection, protocol-pure stdout, and the SSH policy contract.

## host/manage-netbox-mcp-network (633 lines) + systemd units

The persistent network controller: a dedicated Docker bridge with
destination-only egress (NetBox on TCP 443, everything else denied),
expressed as exact iptables state. Default mode is a read-only check;
`--apply` only ever creates from wholly absent state; `--recover` removes
only unambiguously owned partial-transaction state. The hardened systemd
units (`mcp-netbox-network.service`, `mcp-netbox-reconcile.service`,
`mcp-netbox-reconcile.timer`) run it as a oneshot boundary plus a
30-second reconciliation loop.

This file is also the project's central lesson: it is a hand-built,
single-host version of what a declarative orchestrator provides natively —
which is precisely why the platform hypothesis was rejected. See
[RSR-015](../research/RSR-015-iptables-nft-canonical-rule-rendering.md)
for the canonical-rendering failure this design surfaced.

## host/reconcile-netbox-mcp-workloads (393 lines)

The drift-containment loop. Every candidate container is classified
*before* anything is terminated: exactly recognized sessions (matching
workload label, immutable image, and owner identity) are terminated before
policy repair; unknown, malformed, or ambiguously owned objects are
preserved untouched and *block* repair, failing closed around them. One
session's cleanup can never target another (full container IDs plus
PID/start-tick ownership).

Tests: `tests/host/test_netbox_mcp_boundary.py` — exact policy rendering,
classification, terminate-before-repair ordering, unknown-object
preservation, and the systemd unit contracts.

## scripts/retire-netbox-mcp-host-runtime.py (916 lines)

The transactional retirement controller that removed the superseded C4
host runtime — destruction executed with the same rigor as construction.
Three modes: `--check` plans read-only against a clean, revision-bound
repository; `--apply` archives the runtime into a manifest-backed,
root-only tar backup before removing it, validates the result, and
restores automatically if anything fails after mutation begins;
`--recover` restores from the archive. A retained transaction marker
prevents a half-completed run from masquerading as a clean state.

Navigation guide for the transaction phases:

| Phase | Functions |
| --- | --- |
| Environment & repository verification | `fixed_environment`, `run_git`, `verify_repository` |
| Exact-state preflight | `run_inventory`, `validate_prestate`, `runtime_node_count` |
| Archive hardening | `safe_member_name`, `safe_link_target`, `validate_archive_members` (path-traversal and link-attack guards on tar members) |
| Durable writes & marker protocol | `write_atomic`, `fsync_directory`, `create_marker`, `parse_marker` |
| Backup transaction | `create_backup`, `manifest_bytes`, `validate_backup` |
| Apply with restore-on-failure | `apply_retirement`, `remove_runtime`, `restore_backup` |
| Recovery & post-validation | `recover_runtime`, `locate_recovery_backup`, `post_retirement_validation` |

`scripts/inventory-netbox-mcp-transitional-state.py` is the read-only
inspector the controller consults first: it reports metadata and dependency
categories only, and never emits protected environment bytes, token-shaped
material, or file-content hashes.

Tests: `tests/host/test_retire_netbox_mcp_host_runtime.py` — check/apply/
recover semantics, archive-member validation, manifest and marker
protocol, and restore-on-failure behavior.

## What is deliberately absent

Launchers, installers, provisioning scripts, validators, the smoke-test
service, configuration, and the full 628-test repository suite remain in
the private repository. These four components were chosen because each
demonstrates a distinct pattern — minimal attack surface, declarative-state
management, classify-before-act reconciliation, and transactional reversible
mutation — not because they are the whole system.
