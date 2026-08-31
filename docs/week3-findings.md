# Week 3 — Detection → Auto-Remediation: Findings

## What was built

A Python (Flask) service, `detector/`, deployed in-cluster with a
ServiceAccount granted RBAC to delete pods, create NetworkPolicies, and
scale deployments. Falco's `falcosidekick` sidecar was reconfigured to
forward every alert to the detector's `/webhook` endpoint. The detector:

1. Parses the incoming alert (`rule`, `priority`, `k8s.pod.name`, namespace)
2. Looks up the rule in an explicit **allowlist** (`policy.py`) — chosen
   over acting on priority alone, per the Week 2 finding that Falco's
   default rules fire "Critical" alerts on harmless startup noise
3. Executes the mapped action via the Kubernetes API (`remediator.py`):
   kill pod, apply a deny-all NetworkPolicy, or scale a deployment to 0
4. Records every decision — acted on or not — to an append-only audit log
   (`audit.py`), for the Week 5 dashboard and for after-the-fact review

## Test methodology

Re-used the Week 2 attack pod pattern. With the detector wired to Falco's
webhook output, re-ran the "shell into pod" attack against a disposable
`attacker` pod and watched the detector's logs + `kubectl get
networkpolicy` for evidence of automatic remediation.

## Result: the loop works

```
Alert received: rule='Terminal shell in container' pod='attacker'
Resolved action for rule 'Terminal shell in container' (pod='attacker') -> Action.ISOLATE_NETWORK
```//
```
kubectl get networkpolicy
NAME                POD-SELECTOR      AGE
isolate-attacker    app=attacker      ...
```

Confirmed end-to-end: **Falco detects → falcosidekick forwards → detector
decides → Kubernetes API acts**, with no human in the loop.

## Bug found during testing: self-targeting

The detector itself calls the Kubernetes API (via the `kubernetes` Python
client) to do its job. Falco correctly flags that as `Contact K8S API
Server From Container` — a rule that was, at the time, mapped to
`ISOLATE_NETWORK`. The result: the detector's first legitimate API call
triggered an alert about *itself*, which it then "remediated" by applying
a deny-all NetworkPolicy to its own pod — cutting off its own network
access, including the very webhook it needs to keep receiving alerts.

Confirmed in the cluster: an `isolate-detector-<pod-hash>` NetworkPolicy
was created automatically, matching the detector's own pod.

**This is a textbook self-targeting failure mode in security automation** —
a remediation system needs to be aware of its own footprint, or it can
disable itself the moment it takes its first action.

### Fix

`policy.py` now has two changes:
1. `Contact K8S API Server From Container` was removed from the auto-action
   map entirely — too many legitimate pods, including the detector, talk
   to the K8s API; it needs a smarter allowlist (e.g. by ServiceAccount)
   before it's safe to auto-act on.
2. An explicit `EXCLUDED_POD_PREFIXES` guard (`detector-`, `falco-`) was
   added. `get_action()` now takes the target pod name and short-circuits
   to `LOG_ONLY` for any pod matching an excluded prefix, regardless of
   which rule fired — a second line of defense independent of the rule map.

Re-tested after the fix: the same alert (`Contact K8S API Server From
Container`, pod=`detector-779d6994d7-98stk`) now correctly resolves to
`Action.LOG_ONLY`, while the genuine attack on `attacker` still correctly
resolves to `Action.ISOLATE_NETWORK`.

## Takeaway for the writeup / interview talking points

- Auto-remediation systems must explicitly exclude their own footprint
  (and other security tooling) from their action space — this is not
  optional hardening, it's a basic correctness requirement.
- An allowlist-of-trusted-rules approach (from Week 2) is necessary but
  not sufficient: even a "trusted" rule can produce a dangerous action
  if the *target* isn't validated too. Defense needs to check both what
  fired and what it would act against.

## Deliverable status

- [x] Python service receives Falco alerts via webhook
- [x] Parses severity + rule type, maps to remediation action
- [x] Calls the Kubernetes API to isolate/kill workloads
- [x] Logs every action taken (audit trail)
- [x] End-to-end loop verified: attack -> alert -> auto-remediation
- [x] Self-targeting bug found, fixed, and re-verified
