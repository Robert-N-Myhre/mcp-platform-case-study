# ADR-003: Verified MCP Server Identity

**Status:** Accepted
**Date:** 2026-07-26

## Classification

**Record type:** Architectural Decision Record

**Architectural concern:** Server-authentication trust boundary and
fail-closed transport establishment

**Scope:** MCP clients connecting to centrally hosted MCP services over SSH

**Invariant created:** An MCP client verifies the server against a previously
authenticated host identity before offering its client credential or sending
MCP protocol data. Unknown, changed, or unapproved server identities fail
closed.

## Context

Dedicated client credentials let the server authenticate and revoke MCP
clients, but do not tell a client whether it reached the intended server.
Disabling host-key checking or automatically trusting the first presented key
could expose an authentication attempt and MCP traffic to a network
intermediary or misdirected endpoint.

Server identity is an architectural trust boundary rather than a client
configuration preference. A future transport or key mechanism may change, but
the client must continue authenticating the endpoint before disclosing
credentials or protocol data.

## Decision

Require MCP clients to establish server trust from identity evidence obtained
through an authenticated path and to reject unknown or changed server
identities during normal operation. Onboarding and rotation are deliberate
maintenance events; routine unattended connections may not weaken or bypass
verification.

The Phase A implementation uses a stable OpenSSH host-key alias and one
explicitly verified Ed25519 host key. It separates the trust name from the
current network address and disables automatic host-key expansion.

## Decision Drivers

* Client credentials and MCP data must not reach an unverified endpoint.
* Name resolution and network routing are not proof of server identity.
* Noninteractive startup must fail safely rather than prompt or accept trust.
* Host-key onboarding and rotation must remain reviewable maintenance actions.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Disable host-key verification | Removes server authentication and permits endpoint substitution. |
| Automatically accept new host keys | Replaces authenticated onboarding with trust on first use. |
| Trust DNS or an IP address alone | Routing information does not cryptographically authenticate an endpoint. |
| Automatically learn alternate server keys | Enlarges the Phase A trust set outside explicit review. |
| Introduce an SSH host certificate authority in Phase A | Preserves the invariant at scale but adds lifecycle machinery disproportionate to the two-client lab. |

## Evidence and Reasoning

**Evidence type:** Mixed

The build plan prohibits disabling host-key checking and requires fingerprint
verification before acceptance. OpenSSH behavior, Windows configuration
precedence, identity accumulation, and the current server fingerprint are
summarized in
`artifacts/research/RSR-005-openssh-server-identity-and-client-aliases.md`.

No empirical attack comparison was performed. The invariant follows from the
trust requirement that client authentication occur only after server
authentication.

## Consequences

* **Gained:** Fail-closed server authentication, resistance to misrouting and
  endpoint substitution, and reviewable trust-anchor lifecycle.
* **Traded away:** First connection and host-key rotation require an
  authenticated comparison and deliberate client update.
* **Implementation freedom retained:** Algorithms, host certificates, trust
  stores, endpoint addressing, and transport may change if the client still
  authenticates the server before credential or protocol disclosure.
* **Required follow-on work:** Onboard both clients, enforce strict
  noninteractive checking, and define Phase B rotation if deployment expands.

## Validation

An implementation conforms when:

* server identity evidence comes through an authenticated path;
* the client trust entry matches that evidence;
* normal launches reject missing and changed identities without interaction;
* server verification precedes offering the client identity;
* configuration and tests never disable host-key checking; and
* key replacement requires explicit, reviewed onboarding.

## Open Questions

none

## Revisit Triggers

* The deployment outgrows manual host-key onboarding.
* The server host key or endpoint changes.
* Host certificates or managed endpoint identities become available.
* MCP transport moves away from SSH.

## Related Records

* `artifacts/ADR/ADR-001-dedicated-per-client-mcp-identities.md`
* `artifacts/ADR/ADR-002-dedicated-restricted-execution-principal.md`
* `artifacts/research/RSR-005-openssh-server-identity-and-client-aliases.md`
* `artifacts/diagrams/A9-host-key-and-client-alias-sequence.md`
* superseded v1 build plan (private repo), sections 3 and 14
