# RSR-013: NetBox MCP Official-Container Prototype

**Status:** Complete
**Created:** 2026-08-01
**Last updated:** 2026-08-01

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Prototype finding and decision input for the Phase C runtime
architecture reassessment

**Decision authority:** This record does not approve a decision.

## Research Question

Can the official, signed NetBox Labs `netbox-mcp-server` v1.2.1 image provide a
reproducible, protocol-pure, ephemeral stdio runtime under the reusable Phase
A/B launcher and confinement model, without installing service dependencies on
the base operating system?

## Scope

The official multi-architecture image, image signature and provenance,
linux/amd64 artifact identity, no-secret/no-network stdio behavior, container
confinement, Docker-log suppression, and cleanup are included in Gate 1.

Real NetBox credentials, live NetBox calls, the dedicated egress bridge and
firewall policy, C7-C9 activation, client routing, and retirement of the C4 host
runtime are excluded. They require later gates and separate approval.

## Gate Tracker

| Gate | Purpose | Status | Approval boundary |
| --- | --- | --- | --- |
| Gate 1A | Verify the verifier, image signature, provenance, release, commit, and immutable digests | Passed | Build and execution approved 2026-08-01 |
| Gate 1B | Prove offline stdio initialization and tool discovery with dummy credentials | Passed | Included in Gate 1 approval |
| Gate 1C | Prove effective confinement, Docker-log suppression, EOF/signal cleanup, and no residue | Passed | Included in Gate 1 approval |
| Gate 1 closeout | Review sanitized evidence and accept or reject the prototype result | Accepted | Explicitly accepted 2026-08-01 |
| Gate 2 | Prove system-trusted TLS, protected-secret injection, bounded reads, and write denial | Not started | Requires separate design review and build approval |
| Canonical egress | Enforce and validate destination-only `192.0.2.15:443` runtime egress | Not started | Required before container architecture can become canonical; requires separate approval |

## Summary

Gate 1A-C passed. The official v1.2.1 image signature and GitHub SLSA
provenance bind the accepted manifest to the exact repository workflow, tag,
and C3 commit. The cached linux/amd64 image matches the reviewed non-root
configuration.

Despite upstream documentation saying that Docker requires HTTP, the exact
official image completed MCP initialization and advertised the four expected
tools over attached stdio. The no-network prototype used only a dummy token,
preserved protocol-only stdout, kept application diagnostics visible on the
attached stderr stream, disabled Docker log retrieval, met all inspected
confinement and resource controls, and left no container or temporary-file
residue after normal EOF and `SIGTERM`. Gate 1 awaits explicit outcome
acceptance. Gate 1 was explicitly accepted on 2026-08-01. It does not authorize
Gate 2 or NetBox service activation. ADR-004 separately establishes the broader
isolated-workload architecture.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| The host is x86_64 and runs Docker Engine 29.7.0 with cgroup v2, AppArmor, Docker's default seccomp profile, and live-restore. | Read-only local Docker and host inspection | 2026-08-01 |
| Docker uses its iptables firewall backend. The default bridge is not internal and enables IP masquerading and inter-container communication. | Read-only `docker info` and `docker network inspect bridge` | 2026-08-01 |
| The official v1.2.1 multi-platform manifest digest is `sha256:eba97a5ce807a8a77d627d55f46a5fdc70799e84383224de8dba5436e3cac92d`; its linux/amd64 child digest is `sha256:9719049120045ff983cd062e78f27e7764a69db42469d6f65c9621bf86104188`. | Docker Hub Registry metadata for `netboxlabs/netbox-mcp-server:1.2.1` | 2026-08-01 |
| The v1.2.1 release targets commit `8d02e9a4fe0dcaba9aab167b88504c842702b522`, matching the C3 source pin. | [Official v1.2.1 release](https://github.com/netboxlabs/netbox-mcp-server/releases/tag/v1.2.1) and GitHub release metadata | 2026-08-01 |
| The upstream workflow signs the published manifest with keyless Cosign and publishes build provenance. | [Pinned v1.2.1 publication workflow](https://github.com/netboxlabs/netbox-mcp-server/blob/v1.2.1/.github/workflows/docker-publish.yml) | 2026-08-01 |
| The image is built from a digest-pinned Python 3.14 Alpine base, installs the locked production graph, creates UID/GID 1000, runs as that non-root user, and starts `netbox-mcp-server`. | [Pinned v1.2.1 Dockerfile](https://github.com/netboxlabs/netbox-mcp-server/blob/v1.2.1/Dockerfile) | 2026-08-01 |
| The pinned code defaults to stdio and explicitly runs the stdio transport, although the README says Docker deployments require HTTP. | Pinned v1.2.1 configuration, server source, and README | 2026-08-01 |
| Docker's `none` logging driver makes container logs unavailable through Docker. | [Docker logging-driver documentation](https://docs.docker.com/engine/logging/configure/) | 2026-08-01 |
| Hash-pinned Cosign 3.0.6 verified its own Sigstore bundle before use. It then verified the final manifest's keyless signature against the exact workflow identity and GitHub Actions issuer. | Successful execution of `scripts/verify-netbox-mcp-container-artifact.sh` | 2026-08-01 |
| The signed SLSA v1 statement names `docker.io/netboxlabs/netbox-mcp-server`, the accepted manifest digest, tag `v1.2.1`, workflow `.github/workflows/docker-publish.yml`, and commit `8d02e9a4fe0dcaba9aab167b88504c842702b522`. | Cryptographically verified GitHub artifact-attestation bundle and exact claim predicates | 2026-08-01 |
| The first provenance invocation failed closed because the verifier's implicit predicate type was `custom`. The reviewed correction explicitly requires `https://slsa.dev/provenance/v1`; the complete verifier then passed. | Gate 1A diagnostic and corrected verifier execution | 2026-08-01 |
| Pulling the accepted multi-platform digest for linux/amd64 produced a cached immutable image with Linux/amd64, user `appuser`, no entrypoint, command `netbox-mcp-server`, workdir `/app`, and the reviewed OCI labels. | Local Docker pull and null-safe image inspection | 2026-08-01 |
| The manifest index contains the expected linux/amd64 child digest `sha256:9719049120045ff983cd062e78f27e7764a69db42469d6f65c9621bf86104188`, linux/arm64 child, and their BuildKit attestation manifests. | `docker buildx imagetools inspect` of the accepted digest | 2026-08-01 |
| A dummy-only, `--network none` session initialized server `NetBox` over stdio and listed exactly the four C3 tools. The SDK accepted every stdout message as MCP protocol. | Successful execution of `scripts/prototype-netbox-mcp-container.py` | 2026-08-01 |
| Live inspection proved UID/GID `1000:1000`, read-only root filesystem, all capabilities dropped, `no-new-privileges`, no network, no mounts or published ports, one CPU, 256 MiB memory, 64 PIDs, nofile 1024, bounded tmpfs, and Docker log driver `none`. | Gate 1B live Docker inspection with exact assertions | 2026-08-01 |
| `docker logs` was unavailable while the attached stderr stream remained visible and redacted the dummy token. Normal EOF removed the first container; `SIGTERM` returned 143 and removed the second. | Gate 1B-C live prototype | 2026-08-01 |
| Final residue was zero matching containers and zero verifier/prototype temporary directories. The verified image remains intentionally cached. | Post-prototype local Docker and `/tmp` inspection | 2026-08-01 |
| Three focused prototype-policy tests and all 344 repository tests passed; Ruff, Python compilation, Bash parsing, and whitespace validation passed. | Local repository validation | 2026-08-01 |

## Interpretation

The official container packages the upstream-selected interpreter and locked
dependencies behind an immutable artifact boundary. This removes the repeated
host-interpreter and host-virtual-environment pattern that prompted the
reassessment, while leaving Docker-administrator authority as a lab-specific
shared trust boundary.

The documentation-versus-code disagreement is resolved for this exact artifact:
attached stdio works. This evidence does not create an upstream support promise;
future release upgrades must repeat the test.

Disabling Docker's log driver avoids a transient second copy of protocol and
diagnostic streams without suppressing the attached stderr experience. A
canonical launcher can therefore preserve live diagnostics while keeping
durable audit events sanitized and metadata-only.

The default Docker bridge cannot satisfy the canonical egress requirement.
Because this host uses the stable iptables backend, a dedicated per-service
bridge plus operator-owned `DOCKER-USER` policy is the current recommendation
for a later gate. That recommendation is not approved or implemented by this
record.

## Assumptions

- The official v1.2.1 image remains available by the recorded immutable digest
  during Gate 1.
- The prototype may retain the verified image locally for Gate 2, but it must
  leave no running container or temporary verifier behind.

## Open Questions

- What exact persistent lifecycle should own the dedicated bridge and
  `DOCKER-USER` policy in the canonical design?

## Recommendations

- Accept Gate 1A-C as evidence that the official immutable container is a viable
  offline stdio candidate.
- Design Gate 2 around the protected C6 environment, public CA mount, and a
  separately approved live read-only test before making a canonical decision.
- Retain the inactive C4 host runtime until the container alternative passes
  its later live and restricted-egress gates and receives explicit acceptance.

## Decision Impact

Gate 1 results support ADR-004 and replacement of the stale C7 host-runtime
launcher plan. The architectural direction is accepted; the NetBox-specific
Gate 2, egress, launcher, and activation design remains separately gated.

## Related Artifacts

- `BUILD_PLAN.md` (private repo)
- `RSR-004` (private repo)
- `RSR-007` (private repo)
- `RSR-011` (private repo)
- `RSR-012` (private repo)
- `DDR-002` (private repo)
- `DDR-003` (private repo)
- [`ADR-004`](../decisions/ADR-004-isolated-immutable-mcp-workloads.md)
