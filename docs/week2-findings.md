# Week 2 — Runtime Detection Layer: Findings

## Setup

Falco 0.44.1 installed via the official Helm chart (`falcosecurity/falco`) into
the `falco` namespace, running as a DaemonSet across all 3 kind nodes
(control-plane + 2 workers). Configured with the **modern eBPF probe**
(`driver.kind: ebpf`) rather than the kernel-module driver, since kernel
modules are unreliable inside kind's nested-container node architecture.
`falcosidekick` + its web UI deployed alongside for alert visibility.

Verified startup via `kubectl logs`: event source `syscall` loaded and
enabled, eBPF probe opened successfully, rules schema-validated with no
errors.

## Test methodology

Spun up a disposable `alpine` pod (`attacker`) as the attack target:
```
kubectl run attacker --image=alpine --restart=Never -- sleep 3600
```
Tailed Falco's logs live (`kubectl logs -n falco -l app.kubernetes.io/name=falco -f`)
while running each simulated attack via `kubectl exec`.

## Results

| # | Attack | Command | Falco rule fired | Priority | Result |
|---|--------|---------|-------------------|----------|--------|
| 1 | Interactive shell into a running pod | `kubectl exec -it attacker -- sh` | `Terminal shell in container` | Notice | **Detected** |
| 2 | Write to `/etc/passwd` | `kubectl exec -it attacker -- sh -c "echo 'malicious' >> /etc/passwd"` | `Terminal shell in container` (fired on the `sh -c` invocation, not a dedicated file-write rule) | Notice | **Partially detected** |
| 3 | Outbound connection to an external IP | `kubectl exec -it attacker -- wget -qO- http://1.1.1.1` | *(none)* | — | **Not detected** |

## Analysis

- **Attack 1** worked exactly as expected — Falco's default `Terminal shell
  in container` rule is well-tuned for this and fired within ~1-2 seconds,
  tagged with MITRE ATT&CK technique `T1059` (Command and Scripting
  Interpreter).
- **Attack 2** was caught, but only because the write happened via a shell
  invocation Falco already flags for other reasons. The more specific
  `Write below etc` rule — which should fire on the write syscall itself,
  independent of how it was invoked — never appeared in the logs. This
  suggests either the rule's default conditions exclude this write pattern,
  or it needs an explicit enable/tune in `falco_rules.yaml`. Worth
  investigating further in a later week, or noting as a known limitation.
- **Attack 3 was not detected at all.** This is expected, not a
  misconfiguration: Falco's default ruleset is focused on
  process/file-integrity threats (privilege escalation, shell spawning,
  sensitive file writes) and does **not** alert on outbound network
  connections out of the box. Rules like `Unexpected outbound connection`
  require an explicit allowlist of expected destinations to compare
  against, which Falco doesn't assume for you. This is a legitimate gap to
  call out — and a good candidate for a custom rule in Week 4 alongside the
  OPA policy work, or as a stretch goal.

## Noise observed

Before any attacks ran, Falco fired repeated `Drop and execute new binary
in container` (Critical priority) alerts on `mount` — these came from
normal kubelet/containerd pod-startup activity (mounting projected volumes,
setting `product_uuid`/`product_name`), not malicious behavior. Real
deployments need this kind of baseline noise triaged out (e.g. via rule
exceptions for known-good startup processes) to avoid alert fatigue —
directly relevant to the "detection → response" logic being built in
Week 3, since an auto-remediation service acting on every alert
indiscriminately would kill legitimate pods on startup.

## Deliverable status

- [x] Falco running, alerts visible (via `kubectl logs` and falcosidekick UI)
- [x] 3 documented test-attack scenarios with captured alerts (2 fully/
      partially detected, 1 documented gap)
