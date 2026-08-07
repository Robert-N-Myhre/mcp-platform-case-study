# RSR-014: NetBox MCP Live Restricted-Container Gate

**Status:** Complete
**Created:** 2026-08-01
**Last updated:** 2026-08-01

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Prototype finding and implementation input for the Phase C
container-runtime reassessment

**Decision authority:** This record does not approve a decision.

## Research Question

Can the Gate 1 official immutable NetBox MCP container consume the existing C6
protected environment and public NetBox certificate, perform representative
read-only MCP operations, and remain constrained to `192.0.2.15:443` with
complete transactional cleanup?

## Scope

Repository controller design, exact temporary network policy, protected
configuration and certificate integration, sanitized live validation, rollback,
recovery, tests, and lab-versus-enterprise interpretation are included.

Persistent network lifecycle, C7 launcher installation, C8 sudo authority, C9
route activation, remote clients, C4 retirement, and a generic multi-service
onboarding CLI are excluded.

## Gate Tracker

| Gate | Purpose | Status | Approval boundary |
| --- | --- | --- | --- |
| Gate 2 design | Align secret, CA, egress, host-denial, cleanup, operator, and evidence boundaries | Accepted | Explicitly accepted 2026-08-01 |
| Repository build | Create reviewable controller, documentation, diagram, and tests | Accepted | Build and validated outcome explicitly accepted 2026-08-01; no live credential or firewall use |
| Root preflight | Validate committed bytes and live prerequisites without mutation | Passed and accepted | Corrected committed revision passed without mutation; outcome explicitly accepted 2026-08-01 |
| Live transaction | Apply temporary policy, perform live MCP validation, and clean up | Passed and accepted | Explicitly approved, executed, and accepted 2026-08-01 |
| Gate 2 closeout | Review evidence and accept or reject the result | Accepted | Explicitly accepted 2026-08-01 |

## Summary

The approved repository candidate uses a root-only, check-first transaction.
It creates no persistent runtime architecture. The temporary bridge disables
IPv6 and inter-container communication. Exact forwarding policy allows only
NetBox HTTPS and drops other bridge forwarding; a separate host-input policy
denies access to the Docker host. The existing root-owned C6 environment is
passed with `--env-file`, and only the public pinned certificate is mounted.
Because Docker's embedded DNS can proxy requests outside the container's
forwarding path, the IP-literal workload receives a loopback-only DNS target
and the probe requires external resolution to fail.

The live transaction passed and was explicitly accepted. The official container
used the protected credential and pinned certificate to complete four
representative reads. An unapproved `dcim.cable` read returned the expected
`403`, which FastMCP displayed on attached stderr and the controller recognized
as the required authorization denial. The temporary network allowed only
NetBox HTTPS; every tested host, LAN, Internet, alternate-port, DNS, and IPv6
path was denied. Cleanup proved zero Gate 2 residue.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| `mcp-host` uses `192.0.2.16/24`; NetBox is the adjacent `192.0.2.15` endpoint. | Read-only host route and address inspection | 2026-08-01 |
| Docker 29.7.0 uses the iptables firewall backend; the built-in default bridge enables masquerading and inter-container communication. | Read-only Docker inspection | 2026-08-01 |
| Docker evaluates user forwarding rules through `DOCKER-USER` before Docker forwarding chains. | [Docker packet-filtering documentation](https://docs.docker.com/engine/network/firewall-iptables/) | 2026-08-01 |
| An internal Docker bridge can still communicate with its gateway, so an internal-network flag alone does not deny the Docker host. | [Docker network-create documentation](https://docs.docker.com/reference/cli/docker/network/create/) | 2026-08-01 |
| HTTPX respects `SSL_CERT_FILE` by default. | [HTTPX environment-variable documentation](https://www.python-httpx.org/environment_variables/) | 2026-08-01 |
| The C6 environment is a one-link `root:netbox-mcp` mode `0640` file. Its protected value was not included in discovery output. | Read-only metadata inspection | 2026-08-01 |
| The public NetBox certificate is a one-link `root:root` mode `0644` file with IP SAN `192.0.2.15`, accepted fingerprint, and validity through 2027-09-01. | Read-only local certificate inspection | 2026-08-01 |
| The first root preflight failed before mutation because it queried for jumps to intentionally absent temporary chains. The nftables-backed iptables compatibility layer treated the nonexistent jump target as an evaluation error rather than a normal absent-rule result. | Sanitized root preflight output and committed controller review | 2026-08-01 |
| The accepted correction relies on iptables chain referential integrity: absence of the temporary target chains proves no valid jumps can reference them. Jump inspection and removal remain ordered before chain deletion during cleanup. | Controller correction and regression test | 2026-08-01 |
| Eleven focused repository tests validate immutable launch arguments, secret and CA boundaries, exact firewall policy, repeatable private Docker CLI state, environment grammar, protected marker, bounded chain cleanup, absent-chain semantics, denial coverage, and read-only MCP calls. All 355 repository tests pass; Ruff, focused formatting, Python compilation, and whitespace validation pass. | Local repository validation | 2026-08-01 |
| The corrected root preflight at revision `66c9717c8531` validated the protected environment, pinned certificate, immutable image, Docker and iptables prerequisites, absent Gate 2 residue, and collision-free proposed `172.30.254.0/28` network. It reported `check_complete=no_changes`; the outcome was explicitly accepted. | Sanitized root preflight output | 2026-08-01 |
| The approved live transaction at revision `817feff38a00` allowed only `192.0.2.15:443`; denied the host LAN address, bridge gateway, another LAN target, Internet, NetBox ports 80 and 8000, external DNS resolution, and non-loopback IPv6; and reported the network probe passed. | Sanitized live Gate 2 output | 2026-08-01 |
| The official immutable container verified TLS with the mounted pinned certificate, initialized over stdio, advertised four expected tools, completed four approved reads, and received the expected `403` for unapproved `dcim.cable`. The token was redacted in upstream configuration output and absent from controller evidence. | Sanitized live MCP output | 2026-08-01 |
| Normal stdio closure removed the server container. The controller removed its probe container, exact firewall jumps and chains, bridge, runtime directory, and marker, then reported `cleanup=complete residue=none`. | Gate 2 transaction cleanup validation | 2026-08-01 |

## Interpretation

Destination-only forwarding is insufficient because traffic addressed to the
container host traverses the host input path. A complete Docker-host design
must therefore govern both forwarded egress and host-local ingress.

An absence probe must not construct an otherwise valid rule that jumps to an
intentionally absent user-defined chain. Checking the chain itself is both
stronger and portable across the observed iptables compatibility behavior.

The temporary transaction is suitable for a lab proof but not a substitute for
a persistent controller. A completed harness must reconcile policy and
workloads across interruption, restart, and drift without asking service owners
to manage privileged networking.

## Assumptions

- `172.30.254.0/28` remains available at execution time; the controller must
  fail closed if it overlaps another Docker network.
- Docker remains on the inspected iptables backend for this prototype.
- Root and Docker administrators remain trusted with transient visibility of
  the container environment in this lab.

## Open Questions

- None within the completed Gate 2 scope. Persistent lifecycle ownership and
  interruption testing belong to the C7-C13 redesign.

## Recommendations

- Adopt the official immutable container as the NetBox runtime candidate under
  ADR-004.
- Keep C4-C6 unchanged while collaboratively defining persistent network,
  launcher, authority, routing, lifecycle, evidence, and rollback ownership in
  the C7-C13 rewrite.

## Decision Impact

The accepted Gate 2 evidence supports adopting the official container as the
NetBox service artifact under ADR-004. It does not by itself approve the
persistent launcher, route, authority, or generic onboarding workflow.

## Related Artifacts

- [`ADR-004`](../decisions/ADR-004-isolated-immutable-mcp-workloads.md)
- [`RSR-013`](RSR-013-netbox-mcp-container-prototype.md)
- `NetBox MCP Gate 2` (private repo)
- [`Gate 2 network diagram`](../diagrams/C-gate2-netbox-container-network.md)
- `BUILD_PLAN.md` (private repo)
