# Publication Notes — Provenance and Redactions

Every file under `decisions/`, `research/`, `diagrams/`, and `code/` is a
**semantically faithful public edition** of a dated record or working file
from the private project repository (`mcp-core`). Original dates, decisions,
findings, and technical substance are preserved. This page records exactly
what was changed for publication.

## Provenance

- Decision records (`ADR-*`, `DDR-*`) were written *before* their
  implementations; research records (`RSR-*`) were written when their
  findings occurred. The dates in each record's header are the original
  dates.
- This public repository was created fresh, so its Git history **cannot
  prove** that the records predate the project's outcome. The private
  repository retains the full commit history (hundreds of gated commits,
  referenced by short hashes inside several records); those hashes resolve
  only there.
- Nothing here is a reconstruction: no record was written or rewritten
  after the fact for this publication.
- Records were drafted by the AI assistant during the work and reviewed by
  me; several refer to me as "the human collaborator." That phrasing is
  preserved as-is — it is part of the evidence of how the AI-assisted
  process described in the README actually operated.

## Redaction and substitution map

Applied uniformly across prose, diagrams, code, and tests, so all
cross-references and test assertions remain consistent:

| Original | Public edition | Reason |
| --- | --- | --- |
| Lab management addresses (private RFC 1918) | RFC 5737 documentation addresses (`192.0.2.x`) | Environmental coordinates are generalized by policy |
| MCP host name | `mcp-host` | Same |
| Client VM name | `client-host` / `client-host-mcp` | Same |
| Windows client key name | `windows-client-mcp` | Same |

Retained deliberately:

- The dedicated container subnet `172.30.254.0/28` — a design element
  (collision checking, exact policy rendering), not an environmental
  coordinate.
- Public upstream identifiers: the NetBox MCP Server v1.2.1 release commit,
  image digests, and advisory ID are public information and load-bearing
  evidence.
- Private-repository commit hashes cited inside records — they anchor
  claims to specific checkpoints but disclose nothing.

## Link repairs

Records cross-reference the private repository's layout. For publication:

- Relative links whose targets are included here were re-pointed to the
  public layout (`decisions/`, `research/`, `diagrams/`).
- Links to records **not** included (EDR-series execution records, the
  build plan, operator docs, other RSR/DDR records) were converted to plain
  text annotated "(private repo)". The reference text is unchanged, so the
  citation trail remains visible.
- Plain-text path references (e.g. `artifacts/research/RSR-001-…`) keep
  their original private-repo form; they are citations, not hyperlinks.

## What changed technically

Nothing, with one qualification: the address/hostname substitutions above
alter code constants and matching test assertions (e.g. the network
controller's `NETBOX_IP` and its expected iptables rules). The substitution
was applied consistently on both sides, and the complete included test set
passes in this tree (81 tests) after substitution. No logic, policy
structure, ordering, or behavior was modified.

## Selection

This is a curated subset: 4 of 4 ADRs, 3 of 5 DDRs, 6 of 21 RSRs, 5 of 27
diagrams, and 4 of ~40 code components with their focused tests. Selection
favored records that carry the case study's argument; the private
repository remains the complete record.
