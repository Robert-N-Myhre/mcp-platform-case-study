# RSR-019: C10 Dependency-Fault Protocol Termination

**Status:** Complete
**Created:** 2026-08-04
**Last updated:** 2026-08-04

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Repeated live-validation finding, accepted C10 closeout
exception, and future client operational-risk input

**Decision authority:** This record does not approve a decision.

## Research Question

What did the minimal C10 Gate N2 live runs establish about invalid-token,
unrelated-CA, and unreachable-endpoint failure behavior, and should the project
continue adapting the validator to obtain a passing result?

## Scope

The three separately approved fixed Gate N2 live invocations, sanitized launcher
lifecycle records, Docker task-deletion records, repository checkpoints
`164b5db`, `5f87276`, and `6b34135`, and the accepted validation contract are
included.

Raw MCP messages, protected C6 content, temporary private diagnostics, a
caller-selected fault, upstream image modification, and the unexecuted
TEST-NET-1 case are excluded.

## Summary

Three clean-checkpoint live invocations produced the same bounded sequence. The
dummy-token case completed through the MCP tool-result surface in 11 seconds.
The unrelated-CA case then ended as `upstream_failure` after 5 seconds and the
controller returned only the sanitized category `Dependency fixture protocol
sequence did not complete: unrelated_ca`. The fixed sequence stopped before the
unreachable TEST-NET-1 case.

Two accepted repository adaptations attempted to preserve a trusted `McpError`
and then to distinguish a lower-level `protocol_disconnect` using size-bounded,
token-safe, post-call private diagnostics. Neither changed the live result.
Continuing to modify the validator would risk fitting the acceptance mechanism
to the observed failure rather than preserving the agreed contract. The human
collaborator therefore approved stopping Gate N2 and recording it as not passed,
with the upstream dependency-failure behavior retained as a known limitation
for C10 closeout.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| The first live invocation at clean checkpoint `164b5db` recorded dummy-token `started`/`completed` with duration 11 seconds, then unrelated-CA `started`/`upstream_failure` with duration 5 seconds. | Sanitized lifecycle journal query and operator-reported error | 2026-08-04 |
| The second live invocation at clean checkpoint `5f87276` reproduced the same lifecycle outcomes and durations. | Sanitized lifecycle journal query and operator-reported error | 2026-08-04 |
| The third live invocation at clean checkpoint `6b34135` reproduced the same lifecycle outcomes and durations. | Sanitized lifecycle journal query and operator-reported error | 2026-08-04 |
| Each invocation stopped in the unrelated-CA case and returned exact sanitized stderr `ERROR: Dependency fixture protocol sequence did not complete: unrelated_ca`. | Operator-reported outputs | 2026-08-04 |
| Docker recorded task-deletion events for both fixture containers in all three invocation windows. | Read-only `docker.service` journal queries | 2026-08-04 |
| The invalid-token case necessarily reached the structured tool-result matcher because the original baseline had no `McpError` or generic-disconnect acceptance path. | Checkpoint `6944327`, accepted tests, and completed first-case lifecycle | 2026-08-04 |
| The `McpError` preservation correction passed 72 focused and all 545 repository tests and was accepted at checkpoint `09dd4a1`, but the next live run was unchanged. | Repository test evidence and second live invocation | 2026-08-04 |
| The evidence-surface adaptation passed 74 focused and all 547 repository tests and was accepted at checkpoint `663f472`, but the third live run was unchanged. | Repository test evidence and third live invocation | 2026-08-04 |
| Operator-visible output contained no raw MCP payload, diagnostic text, token, or credential material. | Three sanitized operator-reported outputs | 2026-08-04 |
| The fixed TEST-NET-1 unreachable-endpoint case was never reached. | Fixed case order and all three live results | 2026-08-04 |

## Interpretation

The invalid-token path behaves as a structured MCP tool failure. The
unrelated-CA condition reproducibly terminates below the failure surfaces the
validator can safely accept while preserving the agreed evidence contract. The
evidence proves fail-closed session termination and container deletion, but it
does not prove a client-usable MCP error response or the unexecuted endpoint
case.

The repeated result is an upstream product/reliability limitation, not a reason
to weaken TLS, retain raw diagnostics, accept arbitrary exceptions, or continue
changing the validator until the gate passes. In an enterprise platform this
would normally enter a defect and risk workflow, with ownership and remediation
separate from acceptance testing.

## Assumptions

- The Docker task-deletion events establish container process deletion but do
  not independently prove every administrative postflight result because the
  primary validation error retains precedence over later cleanup errors.
- The upstream termination may occur during SDK transport teardown or another
  lower protocol layer; raw diagnostic retention was intentionally prohibited,
  so the exact internal exception is not claimed.
- The TEST-NET-1 case may exhibit similar behavior, but it was not executed and
  no outcome is inferred.

## Closeout Resolution

The separately approved final healthy administrative validation at clean
revision `3767fc3` independently confirmed the complete product and host-plane
contracts after the failed Gate N2 attempts. It reported no secret disclosure,
clean shutdown, and zero final managed residue, and left the repository
unchanged. The human collaborator explicitly accepted that outcome on
2026-08-04 and closed C10 with this N2 finding retained as an exception rather
than a technical pass. C11 operational guidance must treat dependency failure
as possible session termination and must not assume transparent retry.

## Open Questions

- Should a future upstream-remediation milestone reproduce the failure with a
  purpose-built disposable diagnostic environment outside C10 acceptance?

## Recommendations

- Record Gate N2 as not passed: invalid token passed, unrelated CA failed closed
  by protocol termination, and unreachable endpoint was not executed.
- Do not rerun Gate N2 or further adapt its validator within C10.
- Preserve TLS verification, raw-evidence deletion, exact category matching,
  fixed fixtures, and fail-closed behavior.
- Preserve the accepted C10 closeout classification: this finding is an explicit
  residual-risk exception, not an accepted dependency-fault outcome.
- Defer upstream diagnostic or remediation work to a separately designed and
  approved milestone if it remains valuable after C10 closeout.

## Decision Impact

This finding challenges completion of the Gate N2 live acceptance criteria but
does not change ADR-004, DDR-004, EDR-003, EDR-009, the C7 network boundary, the
C8 launcher, or the protected C6 trust configuration. It is an explicit input
to the accepted C10 exception and future client operational guidance.

## Related Artifacts

- `RSR-018` (private repo)
- `C10 negative semantic validation sequence` (private repo)
- `C10 local product validation sequence` (private repo)
- `NetBox MCP validation guide` (private repo)
- `NetBox service record` (private repo)
- `BUILD_PLAN.md`, C10 (private repo)
