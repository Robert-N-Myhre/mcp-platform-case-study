# RSR-021: NetBox MCP C13 Release Availability

**Status:** Complete
**Created:** 2026-08-05
**Last updated:** 2026-08-05

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Decision input for C13 upgrade and transitional-state
retirement sequencing

**Decision authority:** This record does not approve a decision.

## Research Question

Is there an admissible official NetBox MCP release newer than the active v1.2.1
image that can support an honest C13 upgrade and rollback exercise, and is
v1.2.0 an acceptable substitute?

## Scope

The official release list, the repository-pinned v1.2.0 and v1.2.1 tags, their
source and dependency differences, the existing v1.2.1 selection decision, and
the published v1.2.0 security advisory are included. Image pulling, signature
or provenance verification, selector changes, and live execution are excluded.

## Summary

No admissible newer release exists as of 2026-08-05. The active v1.2.1 release
is still the latest official release. v1.2.0 has the same four stdio tool
definitions but uses an older FastMCP runtime and lacks the v1.2.1 fix for the
published unauthenticated-HTTP advisory. It is therefore not a sound
operational rollback target and cannot be used merely to make C13 appear
complete.

The unavailable upgrade candidate is independent of whether the already unused
C4 host runtime, transitional C5 identity, and group-readable C6 ownership
should remain on the host. Keeping transitional exposure solely to preserve the
original milestone ordering does not improve future upgrade evidence.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| v1.2.1 is marked as the latest official NetBox MCP Server release; no newer release is listed. | [Official NetBox MCP Server releases](https://github.com/netboxlabs/netbox-mcp-server/releases) | 2026-08-05 |
| v1.2.1 is the accepted active source and image release at commit `8d02e9a4fe0dcaba9aab167b88504c842702b522`. | EDR-015, RSR-011, repository gitlink, and `host/netbox-images.conf.in` | 2026-08-05 |
| The v1.2.0-to-v1.2.1 source diff does not change the four decorated stdio tool definitions or their signatures. | Local comparison of the repository-pinned `v1.2.0` and `v1.2.1` tags in `vendor/netbox-mcp-server` | 2026-08-05 |
| v1.2.0 locks FastMCP 3.2.4, while v1.2.1 locks FastMCP 3.4.2; both lock MCP SDK 1.26.0. | Tag-specific upstream `uv.lock` files in the pinned submodule | 2026-08-05 |
| The upstream advisory affects versions through v1.2.0 and identifies v1.2.1 as patched. | [GHSA-5qg7-j8mr-9477](https://github.com/netboxlabs/netbox-mcp-server/security/advisories/GHSA-5qg7-j8mr-9477) | 2026-08-05 |
| EDR-015 explicitly rejected v1.2.0 as the project source pin because it lacks that fix. | EDR-015 | 2026-08-05 |
| C12 proved the container launcher and remote product path through Docker restart and host reboot while C4 remained inactive. | EDR-019 and accepted C12 evidence | 2026-08-05 |

## Interpretation

An upgrade must change to a separately admitted immutable release. Rebuilding
v1.2.1, assigning two selector names to the same digest, or downgrading to an
already rejected release would test mechanics without proving the accepted
release-management claim.

Although the v1.2.0 advisory concerns HTTP and this deployment prohibits HTTP,
making a known affected release the recorded operational rollback target would
weaken the accepted release baseline. That is unnecessary because the current
v1.2.1 image is healthy and retained.

C4-C6 retirement has a different risk direction. The container path no longer
executes the C4 host virtual environment, and C12 has proved recovery without
it. A read-only dependency and ownership inventory can therefore prepare its
retirement without manufacturing or waiving upgrade evidence.

## Assumptions

- Upstream will eventually publish another signed, provenance-backed release
  that can be evaluated under the existing candidate-admission process.
- The accepted v1.2.1 image and source remain retained until a real upgrade and
  rollback exercise is complete.
- C4-C6 retirement will remain separately transactional and will not change the
  active image selector.

## Open Questions

- When will upstream publish the next admissible release?
- Will that release preserve the four-tool schema and current stdio behavior?

## Recommendations

- Do not admit v1.2.0 as an operational rollback target.
- Preserve the real candidate-admission, activation, session-pinning, and
  rollback acceptance criteria as incomplete until a newer release exists.
- Decouple C4-C6 retirement sequencing from candidate availability after a
  read-only, revision-bound inventory proves exact dependencies and ownership.
- Do not mark C13 or Phase C complete until the real upgrade branch passes.

## Decision Impact

Supports DDR-005 and challenges only the original dependency ordering between
upgrade proof and transitional-state retirement. It does not change ADR-004's
immutable-image or rollback requirements.

## Related Artifacts

- `RSR-011` (private repo)
- `EDR-015` (private repo)
- [`ADR-004`](../decisions/ADR-004-isolated-immutable-mcp-workloads.md)
- [`DDR-004`](../decisions/DDR-004-persistent-netbox-workload-boundary.md)
- `BUILD_PLAN.md`, C13 (private repo)
