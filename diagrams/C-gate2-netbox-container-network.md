# Phase C Gate 2 NetBox Container Network

The diagram shows the temporary lab prototype. It is not the persistent C7-C12
deployment design.

```mermaid
flowchart LR
    Operator[Platform operator] -->|one transactional command| Controller[Gate 2 root controller]
    Controller -->|create and later remove| Bridge[Dedicated bridge mcpnb0]
    Controller -->|inject protected env file| Workload[Official NetBox MCP container]
    Controller -->|mount public CA read-only| Workload
    Controller <-->|MCP JSON-RPC over stdio| Workload
    Workload --> Bridge
    Bridge -->|allow TCP 443 only| NetBox[NetBox 192.0.2.15]
    Bridge -.->|drop| Host[MCP host addresses]
    Bridge -.->|drop| LAN[Other LAN destinations]
    Bridge -.->|drop| Internet[Internet]
    Bridge -.->|drop| Peer[Sibling containers]
```

`DOCKER-USER` controls forwarded traffic. A separate `INPUT` rule is required
to deny traffic from the bridge to the Docker host itself.

