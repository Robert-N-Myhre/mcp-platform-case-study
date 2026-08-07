# ADR-001: Dedicated Per-Client MCP Identities

**Status:** Accepted
**Date:** 2026-07-25

## Classification

**Record type:** Architectural Decision Record

**Architectural concern:** Authentication authority, trust boundaries, and
revocation

**Scope:** Client authentication for MCP services carried over SSH

**Invariant created:** Each client machine uses its own MCP-only private
identity. MCP identities are not shared between machines, reused for
administrative access, or stored on the MCP service host.

## Context

MCP clients invoke centrally hosted services through SSH. Reusing an
administrative identity would allow an automated MCP process to possess broader
authority than it needs. Sharing one MCP private key across clients would also
make attribution and revocation ambiguous because the server could not
distinguish which client held the credential.

This is an architectural decision because it defines the credential and
revocation boundary. Replacing the key-generation tool or storage mechanism
would not change that boundary, but sharing, reusing, or centrally storing the
identity would.

## Decision

Issue one dedicated MCP-only identity to each authorized client machine. A
private identity remains on its owning client and is authorized only for the
restricted MCP account; its public identity remains independently identifiable
and revocable.

The Phase A clients are the Windows workstation, identified as
`windows-client-mcp`, and the inference VM `client-host`, identified as
`client-host-mcp`.

## Decision Drivers

* Automated MCP processes must not inherit administrative SSH authority.
* A compromised client must be revocable without disabling another client.
* Authentication evidence must identify a client-machine boundary.
* Private credential distribution must remain narrow and understandable.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Reuse each client's administrative key | Gives the MCP process access to an identity with broader authority and couples service revocation to administrative access. |
| Share one MCP private key across clients | Prevents independent attribution and revocation and increases the credential's distribution surface. |
| Create a key for every project | Adds lifecycle overhead without improving version 1 authorization, which is intentionally per client machine. |
| Store client private keys on the MCP host | Reverses the authentication boundary and exposes credentials on the system they authenticate to. |

## Evidence and Reasoning

**Evidence type:** Mixed

The build-plan authorization model requires per-client, MCP-only identities and
separation from administrative credentials. OpenSSH public-key authentication
supports a public identity on the server while the private identity remains on
the client. Client-key protection guidance is summarized in
`artifacts/research/RSR-001-openssh-client-key-protection.md`.

No empirical security comparison was performed. The trust and revocation
properties follow from the stated authority boundary; A5 validation confirms
implementation conformance rather than proving the security model itself.

## Consequences

* **Gained:** Least-authority separation, per-client identification, and
  independent revocation.
* **Traded away:** Each client identity requires separate generation, storage,
  onboarding, rotation, and removal.
* **Implementation freedom retained:** Key algorithms, agents, secure storage,
  and rotation tooling may change while preserving unique client ownership and
  restricted authorization.
* **Required follow-on work:** Restrict the server account, install only the
  public keys, configure client aliases, validate both clients, and implement
  the Phase B key registry and revocation test.

## Validation

An implementation conforms when:

* each client has a distinct MCP-only key pair and identity comment;
* neither private key exists on the MCP host or in the repository;
* neither MCP public key is authorized for an administrative account;
* existing administrative access remains functional; and
* removing one MCP public key can revoke that client without affecting another.

## Open Questions

None for the Phase A identity boundary.

## Revisit Triggers

* Authentication moves away from SSH public keys.
* Authorization becomes project-scoped rather than client-machine-scoped.
* A managed identity, certificate authority, or hardware-backed credential
  service replaces locally managed client keys.

## Related Records

* superseded v1 build plan (private repo), sections 3.2, 3.3, and 10
* `artifacts/research/RSR-001-openssh-client-key-protection.md`
* `artifacts/diagrams/A5-client-key-sequence.md`
