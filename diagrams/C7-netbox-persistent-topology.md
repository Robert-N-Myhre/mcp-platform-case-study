# C7 NetBox MCP Persistent Topology

This is the accepted lab reference design. Components are planned until their
individual C7-C13 implementation gates close.

```mermaid
flowchart LR
    Client[AI client or local validator] -->|SSH stdio or local stdio| Restricted[mcp-client]
    Restricted -->|exact route| Dispatch[mcp-dispatch]
    Dispatch -->|zero-argument sudo| Launcher[Root NetBox launcher]
    Selector[Root image selector] --> Launcher
    Secret[Protected C6 environment] --> Launcher
    CA[Pinned public certificate] --> Launcher
    Policy[Persistent network controller] --> Bridge[mcp-netbox-egress]
    Reconciler[Root reconciler] --> Policy
    Reconciler --> Sessions[Ephemeral session containers]
    Launcher -->|one container per session| Sessions
    Sessions --> Bridge
    Bridge -->|TCP 443 only| NetBox[NetBox 192.0.2.15]
    Bridge -.->|deny| Host[MCP host]
    Bridge -.->|deny| Other[Other LAN Internet DNS IPv6]
    Audit[Sanitized journald events]
    Dispatch --> Audit
    Launcher --> Audit
    Policy --> Audit
    Reconciler --> Audit
```

The launcher can validate the persistent network boundary but cannot modify it.
Policy drift causes recognized NetBox MCP sessions to terminate before repair.

