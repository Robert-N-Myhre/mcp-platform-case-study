# Decision Index

One line per included record: what it decided, and its fate after the
platform hypothesis was rejected. **Survived** — the principle carries
forward to the next lab. **Superseded** — replaced, and by what.
**Evidence** — documents a constraint or finding that shaped the outcome.

Records are public editions of dated private project records; see
[PUBLICATION_NOTES.md](../PUBLICATION_NOTES.md) for provenance and redactions.

| Record | Date | What it decided | Fate |
| --- | --- | --- | --- |
| [ADR-001](ADR-001-dedicated-per-client-mcp-identities.md) | 2026-07-25 | Each client machine gets its own MCP-only identity — never shared, never reused for admin access | **Survived** — becomes per-client OAuth/OIDC or registered machine identity in the next lab |
| [ADR-002](ADR-002-dedicated-restricted-execution-principal.md) | 2026-07-26 | Client authentication terminates at a dedicated principal with no general host or container authority | **Survived** — becomes dedicated ServiceAccount + RBAC + restricted Pod Security |
| [ADR-003](ADR-003-verified-mcp-server-identity.md) | 2026-07-26 | Clients verify server identity before offering credentials; unknown or changed identities fail closed | **Survived** — becomes TLS server identity, optionally mTLS/SPIFFE internally |
| [ADR-004](ADR-004-isolated-immutable-mcp-workloads.md) | 2026-08-01 | Each MCP server runs as an isolated workload selected by immutable artifact identity, with verified provenance | **Survived** — written technology-neutral; explicitly permits Kubernetes realization |
| [DDR-001](DDR-001-account-wide-ssh-forced-dispatch.md) | 2026-07-26 | Account-wide SSH `ForceCommand` routing exact service tokens to a root-owned dispatcher | **Superseded** — the SSH-specific mechanism goes with the rejected platform; the invariant (one authenticated identity → one exact service capability) survives |
| [DDR-004](DDR-004-persistent-netbox-workload-boundary.md) | 2026-08-01 | A persistent root-owned platform plane (network, policy, reconciler, selector) plus one ephemeral container per session | **Superseded** — this is the hand-built control plane that motivated the rejection; its own "enterprise orchestrator" mapping sections seeded the pivot |
| [DDR-005](DDR-005-decoupled-c13-retirement-sequencing.md) | 2026-08-05 | Transitional-state retirement may proceed while the externally blocked upgrade gate stays honestly incomplete | **Evidence** — process integrity: separating an external blocker from local obligations |
| [RSR-013](../research/RSR-013-netbox-mcp-container-prototype.md) | 2026-08-01 | Gate 1: official image signature, SLSA provenance, digest pinning, offline stdio, confinement, cleanup | **Evidence** — the supply-chain verification pattern that carries to admission policy |
| [RSR-014](../research/RSR-014-netbox-mcp-live-container-gate.md) | 2026-08-01 | Gate 2: real credential, pinned TLS, destination-only egress, authorization denial, zero residue | **Evidence** — live proof of the egress and secret boundaries |
| [RSR-015](../research/RSR-015-iptables-nft-canonical-rule-rendering.md) | 2026-08-02 | Why exact-state validation failed: iptables-nft canonicalizes accepted rule tokens | **Evidence** — the concrete cost of treating a CLI renderer as a policy model; a direct argument for structured policy APIs |
| [RSR-016](../research/RSR-016-c9-validator-argv-disclosure.md) | 2026-08-03 | The whole-journal disclosure check caught the validator's own harness leaking its sentinel via argv | **Evidence** — a fail-closed check surfacing a real evidence-path defect in the test harness itself |
| [RSR-019](../research/RSR-019-c10-dependency-fault-protocol-termination.md) | 2026-08-04 | Gate N2 recorded as *not passed* after three reproducible upstream protocol terminations | **Evidence** — refusing to adapt the acceptance mechanism until the gate passes |
| [RSR-021](../research/RSR-021-netbox-mcp-c13-release-availability.md) | 2026-08-05 | No admissible newer upstream release exists; v1.2.0 rejected as a rollback target (security fix) | **Evidence** — the external upgrade blocker, kept separate from the rejection rationale |
