# MCP Platform Case Study

**I built and validated a centralized MCP service harness for securely hosting shared MCP servers. The implementation worked, but the reusable-platform hypothesis did not.**

This repository is the distilled record of that project and the first in a planned series of infrastructure labs exploring how MCP services can be centrally hosted, secured, and consumed by multiple clients.

The original goal was to determine whether I could build a reusable MCP platform that provided a common access, execution, and security boundary for multiple MCP services without distributing service credentials to every client or exposing those services directly over HTTP.

The project began with a deliberately simple MCP server used as a test workload. That allowed the transport path, execution boundary, isolation model, lifecycle controls, and host hardening to be developed and validated without introducing the dependencies of a real application.

The resulting harness used per-client SSH identities, a forced-command dispatcher, restricted privilege escalation, and isolated MCP workloads. Session containers were ephemeral, digest-pinned, signature-verified, isolated from the host, and restricted to destination-specific egress. Reconciliation logic handled workload state and drift.

The harness successfully passed its initial transport and hardening phases.

While the platform was already being developed, I discovered that NetBox had an MCP server and that it could provide useful inventory access to another lab project. That made it a good first real service for testing whether the architecture was actually becoming reusable.

The NetBox integration worked. A remote AI coding agent running on a client VM successfully completed read-only NetBox operations through the full MCP boundary. The system enforced the intended isolation and network controls, survived Docker and host restarts, and left no workload residue after sessions completed.

But adding NetBox also exposed what the generic test workload could not.

Even with the MCP harness already built and hardened, integrating the first real service required another 13 gated milestones covering service-specific launch behavior, installation, policy, lifecycle management, network controls, validation, and credential handling.

The mechanism worked.

The platform abstraction did not.

By the end of the project, three problems were clear:

1. **Adding a service still required substantial custom host machinery.**
2. **Client identity stopped at the harness boundary rather than becoming downstream authorization.**
3. **The cost of adding a real service had not fallen enough to justify continuing the architecture.**

The project was therefore deliberately closed rather than extended with additional MCP services.

The architectural principles that survived carry forward into the next lab, which revisits the same problem using Kubernetes and a stronger identity and authorization model.

The primary artifacts in this repository include decision records, research and validation records, diagrams, implementation code, and focused test suites.

[PUBLICATION_NOTES.md](PUBLICATION_NOTES.md) documents what was preserved from the original project and what this distilled public repository can and cannot independently demonstrate.

## Status

| Dimension                                  | Outcome                                                           |
| ------------------------------------------ | ----------------------------------------------------------------- |
| Centralized MCP execution model            | Built and validated                                               |
| Host-based MCP harness                     | Built and hardened                                                |
| NetBox MCP integration                     | Built and validated end-to-end                                    |
| Reusable multi-service platform hypothesis | **Rejected**                                                      |
| Development                                | Deliberately closed                                               |
| C10 dependency-failure gate                | Closed with a documented exception                                |
| C13 real upgrade/rollback                  | Not executed because no admissible newer upstream release existed |
| Transitional host runtime                  | Retired through staged, reversible transactions                   |
| Active NetBox deployment                   | Retained and used by another lab project                          |

The working NetBox MCP deployment remains useful and stays in service until the next MCP platform architecture provides a suitable replacement. What ended was development of the custom host-based harness surrounding it.

The superseded pre-container transitional installation was retired separately.

## Project progression

The project developed through three phases:

* **Phase A (A1-A10):** prove the centralized MCP transport and execution model
* **Phase B (B1-B12):** harden the MCP harness and its security boundaries
* **Phase C (C1-C13):** introduce NetBox as the first real MCP service and test whether the platform abstraction held

Phase C became more than a service integration.

It was the first meaningful test of whether the machinery created in Phases A and B had actually become a reusable platform.

Acceptance criteria within milestones were tracked as gates.

Repository records use the following prefixes:

* **ADR:** Architectural Decision Record
* **DDR:** Design Decision Record
* **RSR:** Research or validation finding

## The problem and its constraints

I had multiple home-lab projects that could benefit from shared MCP services.

I did not want every project to independently install MCP servers, manage upstream credentials, define transport, or recreate security boundaries. The hypothesis was that these concerns could be centralized behind a reusable MCP service harness.

The initial constraints were:

* Secrets must not appear in client project repositories.
* MCP would not be directly exposed over HTTP.
* Transport would reuse existing SSH trust.
* Clients would receive distinct MCP access identities.
* MCP workloads would execute behind a restricted boundary.
* Workloads should not gain general access to the host, LAN, or Internet.
* Validation gates, acceptance criteria, and decision records would be created during the work rather than reconstructed after the outcome.

NetBox introduced an additional constraint later:

* NetBox access would be read-only through a dedicated non-staff identity.

## What was built

The core architecture was intentionally independent of any specific MCP service:

```mermaid
flowchart LR
    Client[MCP client] -->|MCP-only SSH key| Restricted[restricted account]
    Restricted -->|ForceCommand| Dispatch[exact dispatcher]
    Dispatch -->|zero-argument sudo| Launcher[root launcher]
    Launcher -->|one per session| Session[ephemeral MCP container]
    Session -->|approved destination only| Service[upstream service]
    Session -.->|deny| Else[host / LAN / Internet / DNS / IPv6]
    Reconciler[30 s reconciler] -->|drift containment| Session
```

For the NetBox implementation, the approved upstream destination became NetBox over TCP 443.

The [diagrams](diagrams/) directory documents the full topology, session lifecycle, dispatch boundary, and retirement sequence.

### Access boundary

Each client received a dedicated SSH identity restricted to MCP access.

The SSH account could not provide a normal interactive shell. A forced command transferred execution into an exact dispatcher that selected the permitted MCP workload.

Privilege escalation was constrained to the specific launcher path required to create the workload.

### Workload boundary

Each MCP session executed in its own ephemeral container.

The container image was:

* sourced from the official upstream image
* signature verified
* checked for SLSA provenance
* pinned to an immutable digest

Containers were removed when sessions ended rather than reused as persistent execution environments.

### Network boundary

MCP workloads did not receive general network access.

For the NetBox service, live validation confirmed that the workload could reach NetBox on TCP 443 while access to the host, LAN, general Internet, DNS, and IPv6 paths was denied.

### Reconciliation and lifecycle

A host reconciler periodically inspected the environment for expected workload state and policy drift.

The design intentionally distinguished between objects the reconciler understood and objects it did not.

Recognized sessions could be terminated before policy repair. Unknown objects were preserved and caused automated repair to stop rather than allowing the reconciler to modify state it could not safely classify.

Recovery behavior was validated across Docker restarts and full host reboots.

## What was validated

| Claim                       | Evidence                                                                                                                                                                        |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Centralized MCP path        | Remote MCP clients successfully traversed the SSH, dispatcher, launcher, and isolated workload boundary                                                                         |
| Real service integration    | A Codex session on the client VM completed read-only NetBox operations through the complete architecture                                                                        |
| Session cleanup             | Post-run inspection confirmed no remaining workload from completed sessions                                                                                                     |
| Isolation                   | Two concurrent session containers were validated, including confirmation that cleanup from one session could not target another                                                 |
| Supply chain                | Official signed image, verified SLSA provenance, and immutable digest pin ([RSR-013](research/RSR-013-netbox-mcp-container-prototype.md))                                       |
| Egress containment          | NetBox:443 reachable while host, LAN, Internet, DNS, and IPv6 paths were denied during live validation ([RSR-014](research/RSR-014-netbox-mcp-live-container-gate.md))          |
| Drift handling              | Recognized sessions were terminated before policy repair; unknown objects were preserved and automated repair was refused                                                       |
| Recovery                    | Docker restart and host reboot recovery were validated                                                                                                                          |
| Dependency-failure behavior | Gate N2 did not pass and was recorded as an exception rather than converted into a successful result ([RSR-019](research/RSR-019-c10-dependency-fault-protocol-termination.md)) |
| Upgrade/rollback            | The real upgrade gate remained incomplete because no admissible newer upstream release existed ([RSR-021](research/RSR-021-netbox-mcp-c13-release-availability.md))             |
| Published implementation    | The four included components carry focused test suites with 81 passing tests in this repository ([code/](code/README.md))                                                       |

## My role, and how AI was used

I defined the MCP platform hypothesis, architecture, security boundaries, and validation criteria, then operated the project through implementation, hardening, NetBox integration, and final architectural evaluation.

AI assisted with research, code generation, validation planning, and documentation. Validation planning was iterative: proposed tests and controls were reviewed and adjusted as the architecture developed. Documentation was also AI-assisted, but I revised it where the implementation, evidence, or architectural intent required correction.

AI was also part of the system under test. Codex, running on a separate client VM, was used as a remote MCP client during end-to-end validation and accessed NetBox through the same SSH, dispatcher, container, and network boundaries exposed to other MCP clients.

The AI-assisted development workflow was useful, but it also introduced friction. As the implementation grew more complex, Codex repeatedly expanded scope and added complexity beyond the intended architecture. Attempts to constrain that behavior helped temporarily but did not eliminate the drift. I had not established a sufficiently strong development and evidence framework at the beginning of the project, and the instruction set never fully caught up with the complexity of the system.

Later instructions asked the AI to compare the home-lab architecture with how the same concerns might be addressed in an enterprise environment. Most of those discussions produced limited useful architectural insight; the exception was the enterprise-orchestrator mapping recorded in [DDR-004](decisions/DDR-004-persistent-netbox-workload-boundary.md), which helped frame the eventual pivot away from the host-based platform.

This influenced how I interpret the project as well. The implementation demonstrates where AI-assisted coding accelerated the work, but also where weakly constrained AI development can increase architectural complexity. The decision to close the host-based platform came from the resulting evidence, not from the fact that the implementation could continue to be extended.


## What NetBox revealed

The generic MCP server proved that the mechanism worked.

NetBox tested whether it was actually becoming a platform.

That distinction became the most important result of the project.

### 1. The platform abstraction was too thin

Adding NetBox still required substantial service-specific work.

Launcher behavior, installation, lifecycle policy, reconciliation, network policy, credential handling, and validation were not becoming simple service configuration. Much of the control plane remained custom host machinery.

[DDR-004](decisions/DDR-004-persistent-netbox-workload-boundary.md) captures the most significant example.

The platform was centralizing MCP services, but it was not abstracting enough of the work required to operate them.

### 2. Authentication did not become authorization

Per-client SSH identities provided a meaningful authentication boundary.

The harness knew which client initiated a session.

That identity did not propagate into authorization at the upstream service.

For NetBox, every client ultimately used the same read-only service credential. The architecture could therefore distinguish clients at the MCP access boundary while treating them identically at the application boundary.

Centralized authentication was not the same thing as multi-tenant authorization.

This became one of the primary questions carried into the next lab.

### 3. The marginal service cost remained too high

Phase B required 12 milestones to harden the MCP harness.

Adding NetBox to that already-hardened environment required another 13 milestones.

The milestone counts are not intended as a universal measure of implementation effort. What mattered was the direction of the evidence.

The first real service was not becoming substantially simpler because of the platform underneath it.

Instead, each new service appeared likely to require another combination of custom launch behavior, policy, lifecycle integration, installation logic, credential handling, and validation.

That was enough evidence to stop extending the architecture and reconsider the substrate.

## Why development stopped

The project did not stop because the implementation failed.

It stopped because continuing would have meant investing more effort into custom implementations of capabilities that increasingly resembled general orchestration primitives:

* desired-state reconciliation
* drift containment
* immutable workloads
* workload isolation
* declarative lifecycle management
* transactional installation and retirement
* controlled recovery
* policy enforcement

Building those capabilities was useful because it clarified which platform behaviors were actually necessary. Continuing to reproduce them at the single-host layer was not.

The strongest signal came near the end of the NetBox integration. As the amount of custom platform work and development friction increased, I began shortening or bypassing parts of the process I had established earlier in the project so I could finish the useful NetBox MCP service and return to the project that needed it. That was a warning in itself. A reusable platform should reduce the cost of adding the next service; this one had reached the point where its own machinery was encouraging me to work around the process rather than benefit from it.

The project had reached the point where adding another MCP server would have produced less useful evidence than changing the underlying architecture.

## What survived

Rejecting the host-based platform did not invalidate its architectural principles.

Four technology-neutral decisions remain useful:

* per-client identity
* restricted execution principals
* verified server and workload identity
* isolated, immutable workloads

The corresponding ADRs are available through the [decision index](decisions/INDEX.md).

These decisions now become requirements to test against the next architecture rather than reasons to preserve this implementation.

The project also exposed additional questions that were not fully addressed by the original design:

* How should client identity propagate through an MCP service to downstream authorization?
* Where should tenant policy be enforced?
* How should credentials be issued and scoped without collapsing clients onto a shared service identity?
* Which workload lifecycle controls belong to the MCP layer and which belong to the hosting platform?
* How much service-specific configuration should be required before something can reasonably be called a reusable MCP platform?

## What's next

[NEXT-LAB.md](NEXT-LAB.md) maps the surviving architectural decisions and unresolved questions into the next experiment.

The next lab moves the MCP platform onto Kubernetes and introduces a stronger IAM model.

The areas of investigation include:

* Kubernetes-native workload lifecycle and reconciliation
* workload identity
* client identity propagation
* per-client or per-tenant authorization
* controlled secret and credential delivery
* reusable network and policy enforcement
* MCP transport and authorization models

That work also intentionally revisits one of this project's original constraints.

The SSH transport model was useful for proving a strongly restricted centralized boundary. The next architecture will evaluate MCP's HTTP transport and authorization model instead of treating the original no-HTTP constraint as permanent.

NetBox may continue to serve as a useful real workload for testing those capabilities.

The subject of the next project, however, remains the MCP platform.

## Reading order

* **2 minutes:** this README covers the project progression, result, and architectural conclusion.
* **10 minutes:** [RETROSPECTIVE.md](RETROSPECTIVE.md) covers what worked and what I would change; [NEXT-LAB.md](NEXT-LAB.md) explains how the findings carry forward.
* **Deep dive:** review [decisions/INDEX.md](decisions/INDEX.md), the [research records](research/), [diagrams](diagrams/), and [code/](code/README.md).
