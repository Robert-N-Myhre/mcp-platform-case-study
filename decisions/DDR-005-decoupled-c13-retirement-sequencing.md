# DDR-005: Decoupled C13 Retirement Sequencing

**Status:** Accepted
**Date:** 2026-08-05

## Classification

**Record type:** Design Decision Record

**Design concern:** C13 lifecycle sequencing between immutable-image upgrade
proof and C4-C6 transitional-state retirement

**Scope:** Phase C C13 on the single-host Docker lab reference implementation

**Architectural requirement supported:** ADR-004 isolated immutable MCP
workloads and DDR-004's separate, evidence-backed lifecycle transactions

**Production prescription:** Reference implementation only

## Context

DDR-004 originally sequenced C4-C6 retirement after a NetBox-specific image
upgrade and rollback. C12 is now complete and proves the active v1.2.1
container path through remote concurrency, Docker restart, host reboot, and
zero-residue recovery. The C4 host runtime remains inactive comparison state.

RSR-021 found that v1.2.1 is still the latest official release. There is no
newer immutable candidate to admit. The only prior release, v1.2.0, lacks the
accepted security fix and was already rejected by EDR-015. Using it, rebuilding
v1.2.1, or selecting the same digest twice would weaken or simulate the required
upgrade evidence.

The human collaborator prioritized prompt closeout without abandoning the
intended upgrade and rollback goal. The design therefore needs to distinguish
an externally blocked release exercise from retirement of local transitional
state that no longer serves the active runtime.

## Decision

After accepted C12 evidence, C4-C6 retirement may proceed independently of the
currently blocked NetBox image-upgrade branch. A revision-bound, root-run,
read-only inventory must precede every retirement plan and mutation.

The image-upgrade branch remains mandatory and incomplete. C13 and Phase C do
not become complete until a genuinely newer official release passes admission,
atomic activation, session pinning, rollback, and closeout. v1.2.0 and same-
digest simulations are not acceptable substitutes.

Retirement remains split into separately reviewed transactions:

1. Inventory C4 paths, host dependencies, C5 UID/GID ownership, processes,
   authority references, C6 metadata, backups, and transaction residue.
2. Retire or quarantine only the exact inactive C4 runtime under an agreed
   recovery disposition.
3. Atomically migrate C6 bytes from `root:netbox-mcp 0640` to `root:root 0600`
   while updating and validating the root launcher.
4. Remove C5 only after zero remaining dependencies and numeric ownership are
   proved; otherwise retain it locked under an explicit exception.
5. Perform final product, security, administrative-access, smoke-service, and
   zero-residue closeout.

## Design Assumptions

- C12 remains valid and the active container path has no execution dependency
  on the C4 host virtual environment.
- v1.2.1 source and immutable image remain retained.
- Inventory and retirement run on the single lab host under human-controlled
  root authority.
- The protected environment bytes remain secret and must not enter inventory
  output, hashes, process command lines, or durable evidence.
- Every mutation remains separately approved after its check output is reviewed.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Keep C4-C6 indefinitely until upstream releases a candidate | Retains an inactive host dependency graph, extra identity, and broader secret ownership without improving future upgrade evidence. |
| Roll back to v1.2.0 | Reintroduces a documented affected release and contradicts the accepted v1.2.1 selection. |
| Rebuild or relabel v1.2.1 as a candidate | Does not prove release upgrade or restoration to a distinct prior image. |
| Waive the upgrade criterion and close Phase C | Abandons an intended lifecycle goal instead of recording its narrow external blocker. |
| Retire all transitional state in one command | Conflates filesystem deletion, secret ownership, launcher behavior, and identity removal into an unnecessarily broad failure domain. |

## Evidence and Reasoning

**Evidence type:** Mixed

RSR-021 supplies the release-availability and security evidence. EDR-019 and
accepted C12 outputs establish that the container platform, exact remote client
path, Docker recovery, and boot recovery operate while C4 is inactive. Existing
C4-C6 installers define exact paths, metadata, transaction markers, identity,
and environment grammar that a read-only inventory can verify.

The sequencing change is design reasoning, not a claim that retirement has
already passed. Removing unused transitional exposure is independent from the
future proof that a new image can be admitted and rolled back. Preserving the
upgrade acceptance gate avoids turning schedule pressure into a security or
evidence exception.

The human collaborator reviewed and approved this revised sequence and the
repository-only inventory implementation on 2026-08-05. No host retirement or
selector mutation was included in that approval.

## Consequences

- **Gained:** Immediate progress on removing obsolete host state without a fake
  downgrade, while preserving the real upgrade goal.
- **Traded away:** C13 can remain partially complete until upstream publishes a
  suitable release.
- **Constraints introduced:** Project closeout must clearly distinguish
  completed retirement from the externally blocked upgrade branch.
- **Migration implications:** An enterprise orchestrator would normally remove
  superseded node-local runtimes independently while its deployment controller
  retains release history and rollback evidence.
- **Required follow-on work:** Run and accept the read-only inventory, design
  the exact C4 recovery disposition, build retirement/migration transactions,
  and later admit the first newer upstream release.

## Failure and Edge Conditions

Inventory fails closed on a dirty repository, uncommitted inspector bytes,
unexpected runtime releases, malformed C6 grammar, ambiguous account metadata,
unbounded cross-filesystem ownership output, unproved sudo denial, or unreadable
dependency evidence. It reports no secret bytes or file-content hash.

Unexpected UID/GID ownership, active processes, installed runtime references,
transaction markers, or backups block automatic retirement and require an
explicit plan. C4 removal does not imply C5 removal. C6 migration must precede
C5 removal because the current launcher validates the transitional group.

A new upstream release does not resume work automatically. It triggers a new
release review and separately approved candidate-admission transaction.

## Validation

- Unit-test exact environment grammar, ownership classification, reference
  scanning, bounded CLI, revision binding, and redacted output.
- Run the committed inspector as root and require `check_complete=no_changes`.
- Require zero active C5 processes and no unexpected UID/GID ownership before
  preparing retirement.
- Preserve v1.2.1 selector, image, source, network policy, and zero session
  residue throughout retirement.
- Validate local and remote product behavior after C6 migration and again after
  C5 disposition.
- Keep the C13 upgrade checklist incomplete until a distinct newer release has
  passed the original activation and rollback criteria.

## Open Questions

- The C4 backup-versus-explicit-lab-disposal choice remains for review after the
  inventory reports exact state.
- Candidate identity and schema changes remain unknown until upstream publishes
  a newer release.

## Revisit Triggers

- A newer official NetBox MCP release becomes available.
- The inventory finds an active C4 consumer or unexpected C5 ownership.
- C12 evidence is invalidated by launcher, image, policy, or lifecycle changes.
- The deployment moves to an orchestrator with independent revision and secret
  lifecycle controllers.

## Related Records

- [`ADR-004`](ADR-004-isolated-immutable-mcp-workloads.md)
- [`DDR-004`](DDR-004-persistent-netbox-workload-boundary.md)
- [`RSR-021`](../research/RSR-021-netbox-mcp-c13-release-availability.md)
- `EDR-015` (private repo)
- `EDR-019` (private repo)
- `BUILD_PLAN.md`, C13 (private repo)
- `C13 retirement guide` (private repo)
