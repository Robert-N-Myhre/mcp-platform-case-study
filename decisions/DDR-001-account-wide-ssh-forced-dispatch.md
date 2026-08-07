# DDR-001: Account-Wide SSH Forced Dispatch

**Status:** Accepted
**Date:** 2026-07-26

## Classification

**Record type:** Design Decision Record

**Design concern:** SSH authentication, forced-command dispatch, and the
boundary between remote client input and privileged service launch

**Scope:** The Phase A reference transport on `mcp-host`

**Architectural requirement supported:** ADR-001 dedicated client identities
and ADR-002 dedicated restricted execution principal

**Production prescription:** Reference implementation only

## Context

Two automated clients need to reach MCP services over SSH without acquiring an
interactive shell, forwarding capability, arbitrary command execution, or
direct container-runtime authority. The `mcp-client` principal created in A6 is
deliberately unable to authenticate until A7 installs the complete command and
session boundary.

The design must remain safe when a client supplies an empty command, additional
arguments, shell syntax, a subsystem request, or a forwarding request. It must
also keep authentication authority separate from the privileged launcher that
will be introduced in A8.

## Decision

Apply an account-wide OpenSSH `ForceCommand` to `mcp-client`, authorize only the
two dedicated MCP public keys with the `restrict` key option, and route the
original client command to a root-owned dispatcher that recognizes exact
allowlisted service tokens.

The initial dispatcher recognizes only `smoke-test`. It replaces itself with
the exact noninteractive command
`/usr/bin/sudo -n -- /usr/local/bin/run-mcp-smoke-test`; every other command is
rejected on stderr. OpenSSH independently requires public-key authentication,
denies interactive and forwarding facilities, and keeps the existing
administrative account on its separate access path.

## Design Assumptions

* The reference deployment is a single Ubuntu host using OpenSSH.
* Both MCP clients may connect concurrently through independent Ed25519 keys.
* Service names form a small, exact command vocabulary; remote arguments are
  not required.
* A8 owns launcher installation and narrowly scoped sudo authorization.
* Administrative recovery sessions remain available during SSH activation.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Put a `command=` restriction only on each key line | A missed or malformed key option could bypass the account boundary, and policy would be duplicated across keys. |
| Use both per-key `command=` and account-wide `ForceCommand` | Two forced-command sources create avoidable precedence and maintenance ambiguity without narrowing the accepted design further. |
| Parse a general command line or pass client arguments to a launcher | Expands the injection and validation surface beyond the single-token service contract. |
| Depend on the locked password alone | Password state is not an explicit public-key-only SSH session policy and does not restrict commands or forwarding. |
| Restrict keys with `from=` immediately | Couples availability to current client addressing; it can be added later if stable source networks justify the operational cost. |
| Edit the existing hardening fragment | A separate repository-owned fragment makes installation and rollback smaller and independently reviewable. |

## Evidence and Reasoning

**Evidence type:** Mixed

The OpenSSH and sudo behavior supporting this design is synthesized in
`artifacts/research/RSR-003-openssh-forced-command-controls.md`. The selected
mechanism is requirements- and constraint-driven; no comparative performance
testing was needed.

Repository tests execute malformed and unauthorized command forms, verify
protocol-pure rejection behavior, and inspect the exact allowed execution and
SSH policy contracts. Live `sshd -T -C` and client denial tests remain required
because a repository fragment cannot prove the host's merged effective policy.

## Consequences

* **Gained:** One account-wide authorization boundary, exact service routing,
  independent key revocation, and layered denial of shell and forwarding
  features.
* **Traded away:** Adding a service requires a reviewed dispatcher and launcher
  change rather than accepting arbitrary remote commands.
* **Constraints introduced:** The dispatcher and launcher paths must be
  root-owned, absolute, and not writable by `mcp-client`; dispatcher stdout is
  reserved for the MCP protocol.
* **Migration implications:** A different transport or broker may replace this
  OpenSSH-specific design while retaining the architectural authority boundary.
* **Required follow-on work:** A7 live activation and denial testing, followed
  by the A8 launcher and sudo rule.

## Failure and Edge Conditions

An empty command, interactive request, subsystem, whitespace variation,
additional argument, newline, or shell metacharacter fails closed. An accepted
`smoke-test` token reaches `sudo -n`; before A8 this fails without prompting
because the launcher and authorization rule do not exist.

SSH configuration is not reloaded unless syntax and connection-specific
effective-policy checks pass. Existing administrator sessions remain open so
the new fragment and key file can be rolled back if fresh administrator access
or MCP denial tests fail.

## Validation

* Run the dispatcher rejection suite and repository static-contract tests.
* Validate the repository SSH fragment with OpenSSH.
* Validate the installed merged configuration with `sshd -t` and
  `sshd -T -C` for both the restricted and administrative accounts.
* Authenticate each MCP identity independently and reject administrative-key
  crossover.
* Test shell, PTY, subsystem, forwarding, agent, X11, tunnel, and unknown
  command denial.
* Confirm fresh administrative SSH access from both management clients.

## Open Questions

None for the A7 design. Live host results remain implementation evidence, not
an unresolved design choice.

## Revisit Triggers

* Client source networks become stable enough to justify `from=` restrictions.
* Service routing requires structured arguments or project-scoped authority.
* The transport moves from SSH stdio to the deferred HTTPS architecture.
* A managed broker replaces the host dispatcher and local sudo boundary.

## Related Records

* `artifacts/ADR/ADR-001-dedicated-per-client-mcp-identities.md`
* `artifacts/ADR/ADR-002-dedicated-restricted-execution-principal.md`
* `artifacts/research/RSR-003-openssh-forced-command-controls.md`
* `artifacts/diagrams/A7-forced-dispatch-sequence.md`
* superseded v1 build plan (private repo), section 12
