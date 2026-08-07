# ADR-004: Isolated Immutable MCP Workloads

**Status:** Accepted
**Date:** 2026-08-01

## Classification

**Record type:** Architectural Decision Record

**Architectural concern:** Workload isolation, dependency ownership, software
supply-chain trust, multi-service scalability, and compromise containment

**Scope:** MCP server runtimes onboarded to the centralized MCP Core harness

**Invariant created:** Each MCP server runs as an independently isolated
workload selected by immutable artifact identity. MCP server interpreters,
libraries, and application dependencies are not installed as repeating shared
host runtimes. The centralized harness governs launch, identity, secrets,
network authority, resources, lifecycle, evidence, and rollback for each
service.

## Context

The centralized harness is intended to onboard multiple independently released
MCP servers. Installing a host Python environment for each service would leave
language runtimes and native dependencies coupled to one operating system,
expand host patch and compatibility responsibilities, and weaken containment
between workloads. Repeating that pattern would turn each service onboarding
into a host-software lifecycle project and increase the impact of a compromised
or defective server.

Phase A and Phase B already established a reusable authorization and launch
boundary through restricted client identities, forced dispatch, exact
launchers, ephemeral containers, bounded resources, cleanup, recovery,
protocol-integrity validation, and sanitized audit events. The runtime boundary
must preserve those controls while allowing each MCP server to carry its own
publisher-selected interpreter and locked dependencies.

This is architectural rather than a Docker preference. Replacing isolated
workload packaging with accumulating host runtimes would change the system's
dependency-ownership, compromise-containment, upgrade, and scaling promises.

## Decision

Run each MCP server as an independently isolated workload admitted by immutable
artifact identity and launched only through the centralized harness. Do not use
repeating host-native language environments as the normal MCP service runtime.

The lab reference implementation uses ephemeral Docker containers. The
invariant permits Kubernetes pods, sandboxed containers, microVM-backed
workloads, or another reviewed isolation technology when they preserve or
strengthen the same authority, provenance, network, lifecycle, and evidence
boundaries.

Prefer an official publisher image when its provenance, contents, runtime
behavior, and security posture satisfy project policy. Otherwise, build an
independent image from exact pinned source through a reviewed, reproducible,
and attestable pipeline. Tags alone are never workload identity.

## Decision Drivers

* The harness must scale to multiple MCP servers without accumulating
  conflicting interpreters and dependency graphs on the base operating system.
* A compromised MCP server must not receive general host, container-runtime,
  sibling-service, secret, or network authority.
* Application dependency updates and rollback must be independently selectable
  per service.
* Workload provenance and exact artifact identity must be reviewable before
  activation.
* Protocol, lifecycle, secret, egress, resource, and audit controls must remain
  centrally governed rather than delegated to arbitrary upstream launch
  instructions.
* The architecture must map cleanly from a single-host lab to enterprise
  orchestration without changing its fundamental trust model.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| One host virtual environment per MCP server | Separates Python packages partially but still couples interpreter, native libraries, patching, process isolation, and host attack surface across services. |
| One shared host runtime for all MCP servers | Creates direct dependency conflicts, synchronized upgrades, broad failure impact, and poor service-level rollback. |
| One shared container containing several MCP servers | Packages dependencies away from the host but creates a new shared dependency, lifecycle, secret, and compromise boundary inside the container. |
| Persistent host processes behind local ports | Adds listener authentication, persistent process management, and port lifecycle while retaining host dependency and containment concerns. |
| One dedicated virtual machine per MCP server | Provides stronger isolation but imposes disproportionate lab resource and lifecycle cost as the default. It remains an option for workloads whose risk requires it. |
| Permit runtime selection independently for every onboarding | Maximizes short-term flexibility but prevents the harness from delivering a consistent isolation, upgrade, evidence, and operational model. |

## Evidence and Reasoning

**Evidence type:** Mixed

The architectural requirement comes from the platform objective to onboard many
MCP servers without shared host dependency and exposure growth. Phase A/B live
evidence demonstrates that an exact launcher can preserve stdio while creating
one confined ephemeral container per session and cleaning it after normal and
hard failures.

`RSR-013` records the NetBox-specific prototype. The official signed NetBox MCP
v1.2.1 image was verified against its exact publisher workflow and SLSA
provenance, pinned by immutable digest, and exercised without a credential or
network. It completed MCP initialization and four-tool discovery over stdio,
ran non-root with a read-only filesystem, no capabilities, no network, bounded
resources, and no Docker log retention, and left no residue after EOF or
`SIGTERM`. All repository tests passed.

The lab does not empirically compare Docker with Kubernetes, gVisor, Kata
Containers, or microVMs. Docker provides accepted lab isolation, not a claim of
tenant-grade kernel separation. Stronger enterprise isolation is an
architectural deployment choice driven by workload trust and risk.

## Consequences

* **Gained:** Per-service dependency ownership, immutable selection, independent
  upgrade and rollback, reusable confinement, reduced base-OS change, and a
  direct migration path to orchestrated workload platforms.
* **Traded away:** Container image lifecycle, registry trust, provenance
  verification, vulnerability management, network policy, and orphan cleanup
  become mandatory platform responsibilities. Docker administrators remain
  highly privileged in the lab.
* **Implementation freedom retained:** Container engine, orchestrator, sandbox,
  image builder, registry, workload lifetime, and transport adapter may change.
  A service may be per-session or persistent when its reviewed design preserves
  the same authority and isolation invariants.
* **Required follow-on work:** Replace the stale Phase C host-launch design,
  complete live NetBox secret/TLS testing, implement destination-restricted
  egress, define container lifecycle and rollback, and validate the complete
  dispatcher-to-NetBox path before activation.

## Validation

An implementation conforms when it proves that:

* the workload is selected through an accepted immutable digest or equivalent
  content identity, with publisher or project provenance verified;
* service application dependencies are packaged within the isolated workload
  rather than installed into a repeating host runtime;
* the remote client cannot select the image, runtime flags, arguments, mounts,
  devices, network, secret sources, or container-runtime endpoint;
* the workload runs without host privilege, with non-root identity, read-only
  filesystem, minimal capabilities, bounded resources, and no unintended host
  mounts or listeners;
* secrets and network destinations are independently scoped per service;
* protocol stdout remains pure and credentials or MCP payloads are not copied
  into durable operational logs;
* normal exit, disconnect, signals, hard interruption, runtime interruption,
  concurrency, orphan reconciliation, upgrade, and rollback are tested; and
* no unintended process, workload, secret, or temporary-state residue remains.

A host-native runtime is a deviation requiring an explicit architectural review
that explains why equivalent isolation cannot be provided and which compensating
controls preserve the invariant.

## Open Questions

* Which enterprise isolation tier should apply to workloads of different trust
  classes: ordinary pods, gVisor, Kata Containers, microVMs, or dedicated nodes?
* Which declarative service manifest and policy engine should eventually
  generate or admit service-specific launch definitions?
* Whether the lab should later adopt rootless containers without weakening the
  exact centralized authorization boundary.

## Revisit Triggers

* The system moves from the single-host lab to Kubernetes or another
  orchestrator.
* MCP workloads are supplied by mutually untrusted parties or handle data that
  requires tenant-grade isolation.
* A required MCP server cannot operate within the accepted workload boundary.
* Registry, provenance, vulnerability, or software-supply-chain requirements
  materially change.
* Per-session startup cost or concurrency makes ephemeral workload lifecycle
  operationally unsuitable.

## Related Records

* `artifacts/ADR/ADR-002-dedicated-restricted-execution-principal.md`
* `artifacts/DDR/DDR-002-exact-ephemeral-privileged-launcher.md`
* `artifacts/DDR/DDR-003-bounded-smoke-container-reconciliation.md`
* `artifacts/research/RSR-004-privileged-container-launch-controls.md`
* `artifacts/research/RSR-007-docker-live-restore-orphan-recovery.md`
* `artifacts/research/RSR-013-netbox-mcp-container-prototype.md`
* `BUILD_PLAN.md`, sections 5.5 and 10
