# Kubernetes Runtime Threat Detection & Auto-Remediation Platform

A local-first, fully open-source runtime security platform for Kubernetes.
**Falco** detects suspicious syscall behavior in real time, a **Python
service** automatically remediates the offending workload (kill / isolate /
scale-to-zero), **OPA policies gated in CI** stop insecure manifests and
images before they ever reach the cluster, and a **live dashboard**
visualizes it all as it happens.

Runs entirely on a local [`kind`](https://kind.sigs.k8s.io/)
(Kubernetes-in-Docker) cluster — no cloud account, no billing, zero cost.
Every layer is provisioned as code and reproducible from a clean checkout.

![Architecture](docs/architecture-drawio.png)


## Why this exists

Most "detect an attack" demos stop at an alert in a log. This project closes
the loop: detection triggers an automatic, policy-driven response, with an
audit trail and a UI to see it happen — while also shifting left with
CI-gated policy checks so bad configs never get the chance to run in the
first place.

Every week of this build turned up a real bug — a missing egress-detection
rule, a security service that nearly isolated itself, Kubernetes' strict
requirements around `runAsNonRoot`, a JS tooling gotcha. Those are
documented in [`docs/`](docs/) rather than glossed over, because finding and
fixing them was most of the actual engineering.



## Architecture

```
/infra        Terraform: provisions the local kind cluster
/detector     Python (Flask) service: receives Falco alerts, decides and
              executes remediation via the Kubernetes API, keeps an audit log
/dashboard    Flask API + React UI: live alert feed, remediation history,
              posture summary — reads from the detector's audit trail
/policies     OPA/Rego policies (no-privileged, resource-limits,
              no-latest-tag, non-root) enforced in CI via conftest
/.github/workflows   CI: Trivy image scan + OPA policy check on every push
/docs         Per-week findings, architecture diagram
```
<img width="1502" height="801" alt="image" src="https://github.com/user-attachments/assets/5050e0fb-e3c2-4c13-a793-75320facd397" />

![Architecture](docs/architecture-drawio.png)

**Detection → remediation loop:** Falco (DaemonSet, eBPF probe) watches
syscalls on every node → alerts route through `falcosidekick` → the detector
service matches the alert against an explicit rule allowlist
(`detector/policy.py`) → executes the mapped Kubernetes API action → logs
the decision to an audit trail → the dashboard reads that trail and
renders it live.

**Policy-as-code loop:** every push builds the container image, scans it
with Trivy (fails on unfixed CRITICAL/HIGH CVEs), and validates every
Kubernetes manifest against 4 OPA policies with `conftest` (fails on
privileged containers, missing resource limits, `:latest` tags, or missing
`runAsNonRoot`) — both jobs run on real GitHub Actions infrastructure.

## Prerequisites

- Docker
- kubectl
- [kind](https://kind.sigs.k8s.io/)
- Terraform >= 1.5
- Helm
- [Trivy](https://trivy.dev/) (for local scanning; CI runs its own copy)
- [conftest](https://www.conftest.dev/) (for local policy checks)

## Reproduce it

```bash
# 1. Provision the cluster
cd infra
terraform init
terraform apply
export KUBECONFIG=$(terraform output -raw kubeconfig_path)
kubectl get nodes   # expect 3 nodes: Ready

# 2. Install Falco
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update
kubectl create namespace falco
helm install falco falcosecurity/falco --namespace falco -f infra/falco-values.yaml

# 3. Build and deploy the detector
cd ../detector
docker build -t detector:local .
kind load docker-image detector:local --name threat-detection
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/deployment.yaml

# 4. Build and deploy the dashboard
cd ../dashboard
docker build -t dashboard:local .
kind load docker-image dashboard:local --name threat-detection
kubectl apply -f k8s/deployment.yaml

# 5. View the dashboard
kubectl port-forward svc/dashboard 8090:8090
# open http://localhost:8090
```

To tear everything down:
```bash
cd infra
terraform destroy
```

## Try it yourself

Trigger a real attack and watch the whole loop fire, live, on the dashboard:

```bash
kubectl run attacker --image=alpine --restart=Never -- sleep 3600
kubectl wait --for=condition=Ready pod/attacker
kubectl exec -it attacker -- sh   # then type: exit
```

Within ~5 seconds the dashboard shows a new row — `Terminal shell in
container`, pod `attacker`, action `isolate_network` — and a real
`NetworkPolicy` gets created automatically:

```bash
kubectl get networkpolicy
```

Clean up after:
```bash
kubectl delete pod attacker
kubectl delete networkpolicy isolate-attacker
```

## Policy checks locally

```bash
# Vulnerability scan
trivy image --severity CRITICAL,HIGH --ignore-unfixed detector:local

# Manifest policy check
conftest test --policy policies/ detector/k8s/deployment.yaml
conftest test --policy policies/ policies/testdata/bad-example.yaml  # should fail — proves the policies catch real violations
```

## Findings and bugs found along the way

Each week's write-up documents what was verified, and — more usefully —
what broke and why:

- [`docs/week1-findings.md`](docs/week1-findings.md) — the AWS EKS → local `kind` decision and why; cluster provisioning verified
- [`docs/week2-findings.md`](docs/week2-findings.md) — Falco detection results; a real gap found in default outbound-connection detection
- [`docs/week3-findings.md`](docs/week3-findings.md) — auto-remediation loop verified end-to-end; a self-targeting bug found and fixed (the detector nearly isolated its own network access)
- [`docs/week4-findings.md`](docs/week4-findings.md) — CI pipeline live on GitHub Actions; policies verified against both a compliant and a deliberately broken manifest
- [`docs/week5-findings.md`](docs/week5-findings.md) — dashboard live; four real bugs found and fixed (missing non-root user despite policy, `COPY` inheriting strict host file permissions, Kubernetes' numeric-UID requirement for `runAsNonRoot`, a Babel/JSX tooling failure)

## Status

- [x] Week 1 — Terraform-provisioned local cluster
- [x] Week 2 — Falco runtime detection layer
- [x] Week 3 — Detection → auto-remediation service
- [x] Week 4 — Policy-as-code & CI/CD hardening
- [x] Week 5 — Dashboard

## Stack

AWS EKS *(originally planned; built on local `kind` instead — see below)* ·
Terraform · Falco · Python (Flask) · kubernetes-client · React ·
GitHub Actions · Trivy · OPA / Gatekeeper (conftest)

**Note on infrastructure choice:** the original plan targeted AWS EKS. To
keep the entire build cost-free (no cloud billing risk during development),
it was retargeted to run on a local `kind` cluster instead — every other
component (Falco, OPA, the detector, the dashboard) is unmodified plain
Kubernetes and would work identically on EKS or any other cluster.
