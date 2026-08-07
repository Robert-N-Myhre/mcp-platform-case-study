# Next Lab: Kubernetes + IAM for MCP Servers

The rejection in this repository is an architecture-fit conclusion, not an
abandonment of the goals. This page is the design seed for the next lab:
rebuilding the surviving principles on an industry substrate, with the gap
this project exposed — per-tenant identity for MCP servers — as the central
problem.

## Concern mapping

The mapping is by architectural *concern*. Client identity, workload
identity, and server identity are distinct concerns and stay distinct —
this lab kept them separate and the next one must too.

| Architectural concern | This lab's mechanism | Next-lab candidate |
| --- | --- | --- |
| MCP client identity | Per-client MCP-only SSH key ([ADR-001](decisions/ADR-001-dedicated-per-client-mcp-identities.md)) | OAuth/OIDC subject or registered machine client |
| Restricted workload authority | Dedicated `mcp-client` principal + exact zero-argument sudo boundary ([ADR-002](decisions/ADR-002-dedicated-restricted-execution-principal.md)) | Dedicated ServiceAccount, RBAC, restricted Pod Security; no unnecessary API token mounted |
| MCP server identity | Verified SSH host key, fail-closed on change ([ADR-003](decisions/ADR-003-verified-mcp-server-identity.md)) | HTTPS/TLS server identity; optionally mTLS or SPIFFE internally |
| Immutable workload & supply chain | Digest pin + Cosign signature + SLSA provenance verification ([ADR-004](decisions/ADR-004-isolated-immutable-mcp-workloads.md), [RSR-013](research/RSR-013-netbox-mcp-container-prototype.md)) | Digest-pinned images + admission-time signature/provenance policy |
| Destination-only egress | Dedicated bridge + exact iptables state + 30 s reconciler ([DDR-004](decisions/DDR-004-persistent-netbox-workload-boundary.md)) | NetworkPolicy with native controller reconciliation — [RSR-015](research/RSR-015-iptables-nft-canonical-rule-rendering.md) is the direct argument for structured policy APIs over CLI-rendered state |
| Downstream API authority | One shared read-only NetBox token — **the exposed gap** | Per-tenant downstream identity, or an explicit credential broker between MCP server and backing service |
| Reviewed, reversible host change | Transactional check/apply/recover installers with manifest-backed backups | GitOps: declared state, PR review, controller reconciliation — noting that rollback still depends on retained artifacts, compatible state, and validated recovery, not merely `git revert` |

## Open problems (what makes this a lab, not a tutorial)

**Transport.** MCP's stdio transport shaped this entire platform — it is
why SSH carried the protocol and why every session got its own container.
In-cluster, stdio does not map cleanly onto services. Two candidate shapes,
both genuinely open: a per-session Job/Pod with an exec-style bridge
(preserving this lab's one-workload-per-session isolation), or a
persistent Streamable HTTP deployment behind an authenticating gateway
(better fit for cluster primitives, weaker per-session isolation). The
per-session pod is a *hypothesis carried over from this lab*, not an
automatic equivalent — the persistent deployment may win.

**An honest constraint reversal.** The current
[MCP authorization specification](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization)
applies to HTTP transports; stdio servers receive
credentials from their environment, which is exactly the pattern that
produced this lab's shared-token gap. Pursuing Streamable HTTP + OAuth/OIDC
therefore *deliberately relaxes this lab's "no HTTP exposure" constraint*.
That constraint was load-bearing here (it selected SSH), so the reversal
is a finding to be argued in the open, not slipped past.

**Per-tenant downstream authority.** Kubernetes gives workload identity
(ServiceAccounts) essentially for free — but workload identity is not
client identity, and neither is authority over the *backing service*. The
real problem: when tenant A and tenant B both reach the NetBox MCP server,
what ensures A's session exercises A's NetBox permissions? Token-per-tenant
secret projection, a credential broker, and upstream token exchange are the
candidates to evaluate.

**Admission as the new trust boundary.** This lab verified signatures and
provenance in a launcher it wrote. The next lab moves that to
admission-time policy — which raises its own questions about policy-engine
trust, failure modes (fail-open vs. fail-closed admission), and what
replaces the launcher's other preflight checks.

## What carries over unchanged

The methodology: design records before implementation, separately gated
live validation, honest negative results, and retirement executed with
build-grade rigor. The substrate changes; the discipline is the product.

One addition, learned the hard way: the AI development contract is
established *before* implementation begins — architectural boundaries,
evidence requirements, scope controls, and the conditions that force an
architectural review instead of another milestone. In this lab that
framework arrived after the complexity did, and the retrospective records
what that cost.
