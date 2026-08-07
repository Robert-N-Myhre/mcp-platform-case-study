# RSR-015: iptables-nft Canonical Rule Rendering

**Status:** Complete
**Created:** 2026-08-02
**Last updated:** 2026-08-02

## Classification

**Record type:** Research Synthesis Record

**Evidence role:** Lab result and implementation input

**Decision authority:** This record does not approve a decision.

## Research Question

Why did the first persistent NetBox boundary apply fail exact-state validation
after apparently installing the intended Docker network and firewall policy?

## Scope

This investigation covers the C7 controller's rule insertion and subsequent
token comparison on `mcp-host`, using iptables v1.8.10 with the nftables
backend. It does not evaluate other iptables releases, legacy backends,
nftables-native APIs, CNI implementations, or enterprise firewall products.

## Summary

The controller installed the intended allow and deny policy, but compared its
input command tokens with the canonical tokens later emitted by `iptables -S`.
The host renderer reordered address and interface clauses, emitted an explicit
TCP match module, and canonicalized one connection-state list. Exact validation
therefore failed closed. Marker-bound recovery removed every owned object and a
subsequent preflight proved wholly absent state. After the canonical-form
correction was installed, a second apply completed and an independent exact
check reported every managed component exact with no transaction marker.

## Verified Facts and Evidence

| Finding | Evidence or Source | Retrieved or Observed |
| --- | --- | --- |
| The host uses iptables v1.8.10 with the nftables backend. | Read-only `/usr/sbin/iptables --version` on `mcp-host`. | 2026-08-02 |
| The failed apply created the exact labeled Docker network, bridge, subnet, gateway, and options with no attached container. | Read-only Docker network inspection and bridge inspection after the failed apply. | 2026-08-02 |
| The transaction marker was a one-link root:root `0600` regular file containing only the expected apply identity. | Root metadata inspection and sanitized marker content supplied during the live gate. | 2026-08-02 |
| `iptables -S` emitted destination/source before interface, inserted `-m tcp`, and rendered the return rule states as `RELATED,ESTABLISHED`. | Root read-only output for `MCP-NETBOX-FWD`, `MCP-NETBOX-IN`, `DOCKER-USER`, and `INPUT`. | 2026-08-02 |
| Every created custom rule and parent jump carried `mcp-core:netbox:v1`. | Same root read-only firewall output. | 2026-08-02 |
| Marker-bound recovery completed and the following preflight reported every managed component absent, no credential read, and no changes. | Controller `--recover` result followed by installed-controller `--preflight`. | 2026-08-02 |
| Canonical-form input round-tripped on the accepted host: corrected apply completed, the marker was absent, and the independent controller check classified the network, both chains, and both jump sets as exact. | Corrected installed-controller `--apply` and `--check` results, plus read-only Docker and bridge inspection. | 2026-08-02 |

## Interpretation

The failure was an exact-state representation defect, not evidence that the
intended network security policy was broader than designed. The controller used
one tuple both as command input and as expected serialized output, but the
iptables frontend normalizes accepted input before returning it. Expressing the
rule in the observed canonical form allows the existing strict comparison to
remain fail closed without introducing a permissive semantic parser.

## Assumptions

- The host iptables implementation will remain stable during this C7
  validation. A package or backend change must trigger renewed admission
  testing before policy is considered exact.
- The fixed address, interface, protocol, ports, states, ownership comment, and
  targets continue to express the accepted DDR-004 policy.

## Open Questions

- Will a future Ubuntu iptables or nftables backend update change canonical
  rendering while preserving rule semantics?
- Should a later lab hardening phase pin the firewall implementation version or
  replace CLI-rendered comparison with a reviewed structured nftables model?

## Recommendations

- Express the two TCP allow rules in the canonical token form observed on the
  accepted lab host.
- Preserve exact token comparison, fixed rule order, and ownership comments.
- Add the captured canonical rendering as a regression fixture and prove a
  missing explicit TCP matcher remains drift.
- Revalidate canonical rendering after firewall-package or backend changes.
- In an enterprise orchestrator, prefer structured network-policy APIs and
  admission status rather than treating a CLI renderer as the policy model.

## Decision Impact

This evidence supports a bounded implementation correction to the C7
controller. It does not change ADR-004, DDR-004, the allowed destination, the
default-deny policy, ownership boundaries, or recovery semantics.

## Related Artifacts

- `artifacts/ADR/ADR-004-isolated-immutable-mcp-workloads.md`
- `artifacts/DDR/DDR-004-persistent-netbox-workload-boundary.md`
- `artifacts/research/RSR-014-netbox-mcp-live-container-gate.md`
- `host/manage-netbox-mcp-network`
- `tests/host/test_netbox_mcp_boundary.py`
- `docs/NETBOX_MCP_NETWORK.md`
