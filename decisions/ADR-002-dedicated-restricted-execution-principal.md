# ADR-002: Dedicated Restricted Execution Principal

**Status:** Accepted
**Date:** 2026-07-26

## Classification

**Record type:** Architectural Decision Record

**Architectural concern:** Authentication authority, privilege separation, and
remote-execution trust boundary

**Scope:** Host-side principal used by remote clients to invoke centrally hosted
MCP services

**Invariant created:** Remote MCP authentication terminates at a dedicated
non-administrative principal that has no general host or container authority.
Any privileged service launch must cross a separately reviewed, exact,
allowlisted execution boundary.

## Context

MCP clients need to invoke centrally hosted services without receiving an
administrator's shell or direct access to the container runtime. If automated
clients authenticate as an administrator or as a member of the Docker group,
their credential authority would extend far beyond the intended MCP service
surface.

A dedicated principal creates a visible trust boundary between remote client
authentication and privileged workload launch. This is an architectural
decision because replacing it with an administrative or Docker-capable identity
would change the system's least-authority promise, not merely its
implementation.

## Decision

Terminate MCP client authentication at a dedicated, non-administrative
execution principal. The principal has no usable password, no general sudo
authority, no direct container-runtime access, and no unrestricted remote
shell.

The reference implementation names this principal `mcp-client`. SSH access will
be enabled only after an account-wide forced dispatcher and forwarding
restrictions are installed. Privileged workload launch will later be exposed
only through exact, separately reviewed launcher commands.

## Decision Drivers

* Automated MCP clients must not inherit administrative host authority.
* Docker daemon access is effectively privileged and must not be granted
  directly to the remote principal.
* Authentication, command authorization, and privileged execution must remain
  independently reviewable boundaries.
* A compromised client identity must be contained to the approved MCP service
  surface.

## Alternatives Considered

| Option | Why It Was Not Selected |
| --- | --- |
| Authenticate MCP clients as an administrator | Couples automated service access to unrestricted host authority and administrative credential lifecycle. |
| Add the remote principal to the Docker group | Grants broad control of the Docker daemon rather than authority to launch only reviewed service definitions. |
| Create one operating-system account per client | Duplicates host-account lifecycle without improving the accepted per-client key attribution and revocation model. |
| Use a nonfunctional login shell as the primary boundary | Conflicts with OpenSSH's login-shell invocation of the planned forced dispatcher and substitutes one coarse mechanism for explicit authorization controls. |

## Evidence and Reasoning

**Evidence type:** Mixed

The build plan requires separation between remote MCP access, administrative
access, and Docker authority. Ubuntu and OpenSSH behavior relevant to the
restricted principal is summarized in
`artifacts/research/RSR-002-linux-restricted-account-controls.md`.

No empirical security comparison was performed. The authority boundary is
requirements- and architecture-based. A6 host validation demonstrates that the
reference account conforms to the initial identity, password, group, and
filesystem constraints; A7 and A8 must validate the remaining command and
privilege boundaries.

## Consequences

* **Gained:** A narrow authentication principal, explicit privilege boundaries,
  and reduced impact from compromise of an MCP-only client identity.
* **Traded away:** More account, SSH-policy, dispatcher, launcher, and
  validation lifecycle work than direct administrator or Docker-group access.
* **Implementation freedom retained:** The account name, numeric identifier,
  operating-system tooling, shell, transport, dispatcher implementation, and
  container runtime may change while preserving the authority separation.
* **Required follow-on work:** Install the A7 forced dispatcher and SSH
  restrictions, authorize only MCP public keys, install the A8 exact launcher
  boundary, and test denial paths.

## Validation

An implementation conforms when:

* the remote MCP principal is distinct from administrative identities;
* password authentication is unavailable;
* the principal has no administrative or container-runtime group membership;
* unrestricted shell, forwarding, and arbitrary command execution are denied;
* privileged launch authority is limited to exact reviewed service launchers;
  and
* administrative access remains independent and functional.

## Open Questions

None for the architectural principal boundary. Dispatcher and launcher details
remain subject to their milestone design reviews.

## Revisit Triggers

* The transport moves away from operating-system SSH principals.
* A capability-based broker or managed workload identity replaces the local
  execution principal.
* Authorization becomes project-scoped or user-scoped rather than client- and
  service-scoped.
* The container runtime is removed or its privilege model materially changes.

## Related Records

* `artifacts/ADR/ADR-001-dedicated-per-client-mcp-identities.md`
* `artifacts/research/RSR-002-linux-restricted-account-controls.md`
* `artifacts/diagrams/A6-restricted-account-sequence.md`
* superseded v1 build plan (private repo), sections 3.4, 11, and 12
