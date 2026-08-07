# C8 NetBox MCP Session Lifecycle

This sequence separates persistent platform ownership from one ephemeral MCP
session.

```mermaid
sequenceDiagram
    participant Client as MCP client
    participant Dispatch as Restricted dispatcher
    participant Launcher as Root launcher
    participant Policy as Persistent policy
    participant Docker as Docker Engine
    participant MCP as NetBox MCP container
    participant NetBox as NetBox HTTPS
    participant Reconciler as Root reconciler

    Client->>Dispatch: exact netbox route over stdio
    Dispatch->>Launcher: exact zero-argument sudo
    Launcher->>Policy: validate bridge and firewall state
    Policy-->>Launcher: exact and healthy
    Launcher->>Launcher: validate selector secret CA and runtime state
    Launcher->>Docker: run immutable digest with confinement and labels
    Docker->>MCP: create one attached ephemeral container
    Client<<->>MCP: MCP JSON-RPC over inherited stdio
    MCP->>NetBox: verified TLS read through allowed TCP 443
    NetBox-->>MCP: authorized read response
    alt normal EOF signal or MCP exit
        MCP-->>Docker: exit
        Launcher->>Docker: exact cleanup by full container ID
    else launcher loss SIGKILL or expiry
        Reconciler->>Docker: validate labels owner and image
        Reconciler->>Docker: remove exact stale container
    else network-policy drift
        Reconciler->>Docker: terminate all recognized NetBox sessions
        Reconciler->>Policy: repair exact policy after termination
    end
    Launcher-->>Client: original session exit status
```

Selector changes affect new sessions only. Existing sessions retain their
resolved immutable image until they exit or are reconciled.

