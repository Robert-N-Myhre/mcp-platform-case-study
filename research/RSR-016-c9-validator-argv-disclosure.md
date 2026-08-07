# RSR-016: C9 Validator Command-Line Disclosure

**Status:** Complete
**Created:** 2026-08-03
**Last updated:** 2026-08-03

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Live validation finding and implementation input for the C9
dispatcher validator

**Decision authority:** This record does not approve a decision.

## Research Question

Why did the first C9 live dispatcher validation find its synthetic raw-command
sentinel in the system journal even though the dispatcher submits only fixed
structured rejection fields?

## Scope

The first approved C9 local live-validator run, its bounded journal-attribution
query, repository dispatcher and validator behavior, and the installed
`runuser(1)` environment behavior are included.

Remote SSH behavior, MCP protocol requests, NetBox tool calls, dispatcher or
launcher redesign, and host-policy changes are excluded.

## Summary

The first C9 live dispatcher validation failed closed at its final
whole-journal disclosure check. A bounded follow-up query found exactly two
matching records. Both were root-owned `runuser` syslog records, and only the
trusted `_CMDLINE` field contained the synthetic value. The dispatcher event
schema did not contain it.

The validator had represented `SSH_ORIGINAL_COMMAND` as an assignment argument
to `/usr/bin/env` after `runuser`. That made the synthetic value process argv,
where journald could attach it to trusted command-line metadata. Real OpenSSH
provides `SSH_ORIGINAL_COMMAND` through the child environment. The finding
therefore identifies a validator-harness defect, not a dispatcher disclosure or
authorization defect.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| The approved live run reached the final whole-journal disclosure assertion and failed with the sanitized raw-input error. | Sanitized C9 validator output at clean revision `0db5ee98f450be91466fd189bb41fa9fd2381744` | 2026-08-03 |
| Before the failing assertion, the validator had completed both allowed raw-EOF routes, the denial matrix, effective-authority revalidation, exact rejection reason/schema checks, and NetBox lifecycle-event checks. | Reviewed execution order in `scripts/validate-netbox-mcp-dispatch.py` and sanitized live output | 2026-08-03 |
| The original disclosure error survived the validator's `finally` block, proving the final managed-container and runtime-directory inventory equaled the starting baseline. | Reviewed exception and cleanup control flow plus sanitized live output | 2026-08-03 |
| A bounded query over `2026-08-03 02:57:00–02:59:00 UTC` returned exactly two matching records. Both had `SYSLOG_IDENTIFIER=runuser`, `_COMM=runuser`, `_EXE=/usr/sbin/runuser`, `_UID=0`, `_TRANSPORT=syslog`, no message ID, and only `_CMDLINE` as a matching field. | Sanitized field-name and trusted-attribution query reviewed with the human collaborator | 2026-08-03 |
| The dispatcher unsets `SSH_ORIGINAL_COMMAND` before invoking `/usr/bin/logger --journald`, and each logger payload is a literal fixed record. | `host/mcp-dispatch` and its repository tests | 2026-08-03 |
| The first validator encoded the simulated original command as an `/usr/bin/env` assignment argument after `runuser`. | Accepted pre-correction `route_command` implementation and tests | 2026-08-03 |
| The installed `runuser(1)` manual states that `--preserve-environment` preserves the caller environment before final PAM modification. | Local util-linux `runuser(1)` manual | 2026-08-03 |
| The repository correction uses a static `runuser --preserve-environment` argv and a minimal fixed subprocess environment. All 44 focused checks and all 475 repository tests pass; Python compilation, Ruff lint and formatting, and Git whitespace checks are clean. | Corrected validator, regression tests, and local repository validation | 2026-08-03 |
| The separately approved corrected rerun passed allowed raw-EOF routes, zero protocol stdout, exact denial records, lifecycle evidence, effective-authority revalidation, whole-journal synthetic-input exclusion, and zero final workload residue. | Sanitized corrected C9 live-validator output at clean revision `81b68735b6ff8860a20e59b5b825520ea4ee5975` | 2026-08-03 |

## Interpretation

The synthetic command entered trusted journal metadata because the validator
placed it in argv. This does not demonstrate that the dispatcher sent raw input
to journald. The local harness also differed unnecessarily from OpenSSH's real
environment-based delivery mechanism.

The whole-journal sentinel assertion remains valuable. Narrowing it to only
dispatcher records or excluding `_CMDLINE` would conceal a real evidence-path
disclosure created by the test harness. The harness should instead keep a
static argv and pass the simulated original command only through a fixed child
environment.

The two historical records contain a synthetic non-secret test value. Removing
or rewriting journal history would be destructive and would weaken evidence
integrity. The corrected live run used a new bounded time window and passed the
unchanged whole-journal assertion.

## Assumptions

- The inspected util-linux and PAM behavior remains unchanged for the corrected
  rerun; the live gate must verify this rather than treating it as accepted.
- No unrelated dispatcher activity occurs during the next exact-count journal
  window.
- The synthetic test value is not a credential, token, endpoint secret, tool
  argument, or user payload.

## Open Questions

- None within the bounded validator-disclosure investigation. C9 closeout and
  later remote protocol validation retain their separate milestone gates.

## Recommendations

- Pass `SSH_ORIGINAL_COMMAND` through the validator subprocess environment and
  execute a static `runuser --preserve-environment` command tuple.
- Keep the minimal fixed environment, whole-journal sentinel assertion, exact
  denial counts, lifecycle checks, and zero-residue requirement unchanged.
- Add regression tests proving every route value is absent from argv and the
  route environment contains only the fixed baseline plus the simulated
  original-command variable when present.
- Do not change the installed dispatcher, sudoers, SSH policy, or launcher for
  this validator-only defect.

## Decision Impact

This finding supports a bounded C9 validator implementation correction. It does
not challenge ADR-001, ADR-002, ADR-004, DDR-001, DDR-002, DDR-004, or the
accepted dispatcher audit schema in EDR-011.

## Related Artifacts

- `EDR-011` (private repo)
- [`C9 dispatch sequence`](../diagrams/C9-netbox-dispatch-sequence.md)
- `NetBox service record` (private repo)
- `BUILD_PLAN.md`, C9 (private repo)
