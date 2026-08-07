# DDR-004: Persistent NetBox Workload Boundary and Ephemeral Sessions

**Status:** Accepted
**Date:** 2026-08-01

## Classification

**Record type:** Design Decision Record

**Design concern:** Persistent network-policy ownership, privileged launcher
boundary, per-session workload lifecycle, reconciliation, evidence, and release
selection for the NetBox MCP service

**Scope:** Phase C milestones C7-C13 on the single-host Docker lab reference
implementation

**Architectural requirement supported:** ADR-004 isolated immutable MCP
workloads, ADR-002 restricted execution authority, and the Phase A/B
service-onboarding and recovery controls

**Production prescription:** Reference implementation only

## Context

Gate 1 proved that the signed official NetBox MCP v1.2.1 image can preserve MCP
stdio, confinement, log suppression, and cleanup without installing its Python
runtime on the host. Gate 2 then proved real protected-secret use, pinned TLS,
read-only authorization, destination-restricted egress, and zero transaction
residue.

The Gate 2 network and firewall state was intentionally temporary. A normal MCP
session must not create and remove privileged network policy. Doing so would
couple every client launch to host networking, introduce concurrency and
reference-counting races, and expose service users to platform setup commands.
The persistent design must also preserve the existing forced dispatcher, exact
sudo authority, independent per-session lifecycle, and hard-interruption
recovery proven in Phase A/B.

This design is specific to one Ubuntu host using Docker's iptables backend. An
enterprise orchestrator may realize the same authority and lifecycle boundaries
with pods, workload identities, admission control, NetworkPolicy, egress
gateways, external secrets, and controller reconciliation.

## Decision

Create a persistent, root-owned NetBox MCP platform plane and launch one
ephemeral immutable container for every MCP client session. The platform plane
owns the dedicated Docker network, exact host firewall policy, release
selection, reconciliation, and sanitized evidence. The session launcher may
validate these controls but must never create, repair, or remove network policy.

The persistent network uses:

```text
Docker network:  mcp-netbox-egress
Bridge:          mcpnb0
IPv4 subnet:     172.30.254.0/28
Allowed egress:  192.0.2.15:443/tcp
IPv6:            disabled
ICC:             disabled
Published ports: none
External DNS:    disabled
```

A root-owned systemd oneshot establishes and validates the bridge and exact
`DOCKER-USER` plus `INPUT` controls after Docker becomes available. A recurring
root reconciler checks platform policy and exact managed workload ownership.
When network policy is missing or altered, reconciliation terminates all
recognized NetBox MCP session containers before repairing policy. Unknown,
malformed, or ambiguously owned objects fail closed and remain untouched for
administrator review.

The root-owned, zero-argument launcher verifies the persistent policy, protected
C6 environment, pinned public certificate, private runtime state, and selected
immutable image before starting a container. Image selection comes from a
root-owned candidate/rollback manifest and is resolved exactly once per
session. Existing sessions remain on their selected image; selector changes
affect only new sessions.

Every container carries exact workload, image, owner PID, owner process-start,
and release-selection labels. It runs with the Gate 1 confinement and resource
controls, the C6 environment through `--env-file`, only the public certificate
mounted read-only, Docker logging disabled, and attached stdio. The launcher
owns graceful cleanup; the reconciler owns hard-interruption cleanup. A session
has an eight-hour maximum lifetime in addition to immediate stale-owner cleanup.

Raw upstream stderr remains attached and live-only. Docker does not retain it.
The dispatcher, launcher, network controller, and reconciler emit only
sanitized lifecycle categories and immutable identities to journald. They never
persist credentials, inventory payloads, HTTP headers, or raw MCP messages.

The C4 host runtime, C5 `netbox-mcp` identity, and C6 ownership remain unchanged
through C12. After accepted remote, concurrency, recovery, and reboot evidence,
C13 transactionally retires the C4 host runtime, reassesses and normally removes
the now-unused C5 identity, and migrates the C6 file to the final root-only
ownership model. Each destructive retirement action requires its own reviewed
check, apply, rollback, and closeout gate.

DDR-005 later refines only the C13 ordering: because no newer admissible release
exists, transitional retirement may begin after accepted C12 evidence while the
real image-upgrade and rollback branch remains mandatory and incomplete.

## Design Assumptions

* One Docker host owns the lab workload and network policy.
* NetBox remains at system-trusted `https://192.0.2.15/`.
* `172.30.254.0/28` remains reserved for the NetBox MCP service.
* Concurrent sessions are independent, stateless, and read-only.
* Root and Docker administrators are trusted with transient environment
  visibility in the lab.
* Normal IDE sessions complete within eight hours.
* Availability is subordinate to egress containment when policy drifts.
* The smoke-test service and unrelated Docker workloads must remain unchanged.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Create and remove network policy in every launcher session | Couples clients to privileged platform mutation and creates concurrency, rollback, and reference-counting races. |
| Use Docker's default bridge | Allows broader egress, embedded DNS, host access, and sibling communication than the NetBox service requires. |
| Share one MCP egress bridge across services | Interface-level host policy cannot preserve independent destination authority as services accumulate. |
| Let the launcher repair policy | Broadens the remotely reachable privileged command from workload creation into persistent host-network administration. |
| Continue the C4 host runtime | Violates the normal isolated-workload pattern established by ADR-004 and repeats host dependency ownership. |
| Run one persistent NetBox MCP process | Adds listener, authentication, multiplexing, and shared-failure responsibilities without a demonstrated need in this lab. |
| Suppress all upstream stderr | Removes useful live diagnostics and diverges from normal stdio operational behavior. |
| Persist raw stderr in Docker or journald | Risks durable inventory, endpoint, header, or credential-adjacent data and adds uncontrolled retention. |
| Repair drift while leaving sessions running | Creates a window in which a compromised workload may receive broader network authority. |
| No maximum session lifetime | Leaves abandoned but ambiguously owned workloads without a finite independent recovery bound. |

## Evidence and Reasoning

**Evidence type:** Mixed

DDR-002 and DDR-003 preserve the accepted exact-launcher and bounded orphan
recovery designs. The smoke implementation demonstrates concurrent foreground
Docker stdio sessions, PID/start-tick ownership, normal cleanup, SIGKILL
reconciliation, daemon interruption, and reboot recovery.

RSR-013 records signature, SLSA provenance, immutable image identity, offline
stdio, four-tool discovery, confinement, log suppression, and cleanup for the
official image. RSR-014 records live Gate 2 evidence: only NetBox HTTPS was
reachable; host, LAN, Internet, alternate-port, DNS, and IPv6 paths were denied;
TLS, four representative reads, and an expected authorization `403` passed; and
cleanup left zero residue.

No comparative performance or availability test was performed for a persistent
bridge versus a Kubernetes CNI. The component split is based on the lab's
single-host constraints, the principle that remote workload launch must not own
persistent host policy, and the requirement to reuse the proven Phase A/B
authority and lifecycle boundaries.

## Consequences

* **Gained:** Stable service-specific egress, simple concurrent launch behavior,
  narrow remote authority, immutable per-session selection, fail-closed drift
  response, bounded orphan recovery, and a direct enterprise-orchestrator map.
* **Traded away:** One persistent bridge, firewall policy, systemd service, and
  reconciler exist even when no NetBox MCP session is active. Policy drift
  deliberately terminates availability.
* **Constraints introduced:** The subnet is reserved; Docker must use the
  reviewed iptables backend; launcher and policy schemas become versioned
  interfaces; sessions are limited to eight hours.
* **Migration implications:** Kubernetes or another orchestrator replaces the
  host controller, sudo launcher, and timer with admission, workload, network,
  secret, and reconciliation APIs while preserving per-service authority.
* **Required follow-on work:** Rewrite and separately implement C7-C13; extend
  reviewed host installation; create exact validators; test drift, concurrency,
  reboot, Docker restart, upgrade, rollback, and transactional C4/C5 retirement.

## Failure and Edge Conditions

If the persistent network or any exact rule is absent, duplicated, reordered in
a security-relevant way, or modified, the launcher refuses to create a session.
The reconciler terminates recognized active sessions before repairing drift.
It does not flush broad chains, prune Docker, or remove unknown objects.

If Docker is unavailable, the controller and launcher fail without changing
selection or secret state. systemd restart integration must revalidate policy
after Docker returns. A reboot must establish the platform plane before a
launcher can succeed.

Normal EOF, signals, SSH disconnect, and MCP failure trigger exact foreground
cleanup. SIGKILL, launcher disappearance, Docker live-restore, and the
eight-hour cap are handled by the reconciler using full container IDs and
PID/start-tick ownership. One session's cleanup must never target another.

Selector updates are atomic. A malformed selector or unavailable image fails
before container creation. Rollback changes only new-session selection. Running
sessions are not silently replaced.

Expected upstream failures remain attached stderr. Sanitized platform events
must not include stderr text. A detected token in validation output is a hard
failure and requires credential review.

## Validation

* Validate source, installed bytes, ownership, modes, root-controlled parents,
  systemd dependencies, sudoers, and dispatcher grammar.
* Prove idempotent network check/apply, exact allow and deny paths, no external
  DNS or IPv6, no published ports, and no unrelated Docker changes.
* Prove policy drift causes recognized session termination before repair and
  unknown objects remain untouched.
* Prove the launcher has zero arguments, an exact image, secret and certificate
  boundaries, policy validation without mutation, protocol-pure stdout, live
  stderr, and normal EOF cleanup.
* Prove exact sudo authority and denial of Docker, shells, arguments,
  environment overrides, other users, and other services.
* Prove local and remote MCP initialization, four-tool discovery, representative
  reads, insufficient-permission denial, invalid input, TLS failure, invalid
  token, and NetBox unavailability.
* Prove two concurrent sessions, independent teardown, hard-interruption
  cleanup, eight-hour expiry simulation, Docker restart, reboot recovery, and
  zero residue.
* Prove signed-image candidate admission, atomic selection, session pinning,
  rollback, and separately gated C4/C5/C6 migration.

## Open Questions

none

## Revisit Triggers

* The lab moves to Kubernetes or another orchestrator.
* A second external-API MCP service motivates a generic network controller or
  declarative service schema.
* Session duration or concurrency exceeds the single-host assumptions.
* Docker changes firewall backend or removes the reviewed chain semantics.
* Rootless containers can preserve the exact central authorization and secret
  boundaries.
* Availability requirements no longer permit fail-closed session termination
  on network-policy drift.

## Related Records

* `artifacts/ADR/ADR-002-dedicated-restricted-execution-principal.md`
* `artifacts/ADR/ADR-004-isolated-immutable-mcp-workloads.md`
* `artifacts/DDR/DDR-001-account-wide-ssh-forced-dispatch.md`
* `artifacts/DDR/DDR-002-exact-ephemeral-privileged-launcher.md`
* `artifacts/DDR/DDR-003-bounded-smoke-container-reconciliation.md`
* `artifacts/DDR/DDR-005-decoupled-c13-retirement-sequencing.md`
* `artifacts/research/RSR-013-netbox-mcp-container-prototype.md`
* `artifacts/research/RSR-014-netbox-mcp-live-container-gate.md`
* `BUILD_PLAN.md`, sections 5.6 and C7-C13
