# C9 NetBox Exact-Dispatch Sequence

**Status:** Current implementation; C9 complete on 2026-08-03

This diagram shows how the exact `netbox` token crosses the existing restricted
SSH boundary into the accepted C8 launcher. It also separates the denial path
because rejected input must never reach sudo, the launcher, or protocol stdout.

## Accepted Route

```mermaid
sequenceDiagram
    title C9 exact NetBox route
    participant MCPClient
    participant SSHD
    participant Dispatcher
    participant SudoPolicy
    participant NetBoxLauncher
    participant Container
    participant Journal

    MCPClient->>SSHD: Request netbox
    SSHD->>Dispatcher: ForceCommand with original token
    Dispatcher->>SudoPolicy: Exact zero-argument launcher
    SudoPolicy->>NetBoxLauncher: Run as root
    NetBoxLauncher->>Journal: Sanitized started event
    NetBoxLauncher->>Container: Start immutable stdio session
    Container-->>MCPClient: MCP stdout and live stderr
    MCPClient->>Container: Close stdin
    Container-->>NetBoxLauncher: Exit after EOF
    NetBoxLauncher->>Journal: Sanitized completed event
    NetBoxLauncher-->>MCPClient: Exit status
```

## Rejected Route

```mermaid
sequenceDiagram
    title C9 rejected service token
    participant MCPClient
    participant SSHD
    participant Dispatcher
    participant Journal

    MCPClient->>SSHD: Request altered or unknown token
    SSHD->>Dispatcher: ForceCommand with original input
    Dispatcher->>Dispatcher: Exact comparison fails
    Dispatcher->>Dispatcher: Unset original input
    Dispatcher->>Journal: Fixed rejection category
    Dispatcher-->>MCPClient: Generic stderr and exit one
```

## Reading the Boundary

1. OpenSSH authenticates the dedicated client identity, removes forwarding and
   PTY facilities, and always starts the root-owned dispatcher.
2. The dispatcher treats `SSH_ORIGINAL_COMMAND` only as data. Exactly `netbox`
   replaces the dispatcher with noninteractive sudo and the absolute C8
   launcher path.
3. Sudo independently permits only the root-owned zero-argument launcher. The
   client receives no Docker, shell, environment, alternate-user, or persistent
   network-policy authority.
4. The launcher, not the dispatcher, records successful lifecycle categories.
   This avoids duplicate audit events and preserves protocol-pure stdout.
5. Empty, whitespace, case-varied, argument-bearing, quoted, option-like,
   multiline, shell-syntax, and unknown values follow the rejection path. The
   raw value is unset before the fixed journald record is submitted.

## Scope Boundaries

- **C9:** exact route publication, denial matrix, raw EOF, smoke regression,
  sanitized evidence, and independent administrative access.
- **C10:** MCP initialization, tool discovery, read calls, authorization
  failures, invalid input, and application-level TLS/NetBox failures.
- **C11:** trusted Codex pilot configuration in project-scoped
  `.codex/config.toml` on `client-host`.
- **C12:** complete remote concurrency, Docker restart, host reboot, and
  recovery behavior.

In an enterprise platform, an API gateway or workload broker may replace SSH,
the dispatcher, and sudo. The invariant remains the same: authenticated client
identity maps to one exact service capability, which maps to one reviewed
workload admission policy without caller-selected runtime arguments.

## Related Records

- `artifacts/ADR/ADR-001-dedicated-per-client-mcp-identities.md`
- `artifacts/ADR/ADR-002-dedicated-restricted-execution-principal.md`
- `artifacts/DDR/DDR-001-account-wide-ssh-forced-dispatch.md`
- `artifacts/DDR/DDR-004-persistent-netbox-workload-boundary.md`
- `artifacts/EDR/EDR-011-structured-dispatcher-journal-event.md`
- `artifacts/diagrams/C8-local-lifecycle-validation-sequence.md`
