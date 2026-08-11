# Kubernetes Runtime Threat Detection & Auto-Remediation Platform

A local-first, fully open-source runtime security platform for Kubernetes:
Falco detects suspicious syscall behavior at runtime, a Python service
automatically remediates the offending workload (kill/isolate/scale-to-zero),
and OPA/Gatekeeper policies plus a Trivy-gated CI pipeline stop insecure
manifests and images from ever reaching the cluster.

Runs entirely on a local [`kind`](https://kind.sigs.k8s.io/) (Kubernetes-in-Docker)
cluster — no cloud account or billing required. The Terraform module can be
retargeted at a real cloud provider (e.g. AWS EKS) later with minimal changes,
since everything downstream (Falco, OPA, the remediation service, the
dashboard) is plain Kubernetes and doesn't care where the cluster runs.

## Architecture

```
/infra        Terraform: provisions the kind cluster
/detector     Python service: receives Falco alerts, takes remediation action
/policies     OPA/Gatekeeper constraint templates + constraints
/dashboard    Flask API + React frontend: live alerts & remediation history
/.github/workflows   CI: Trivy image scan + OPA policy checks on every PR
```

## Prerequisites

- Docker
- kubectl
- [kind](https://kind.sigs.k8s.io/)
- Terraform >= 1.5
- Helm
- Trivy

## Reproduce

```bash
cd infra
terraform init
terraform apply

# point kubectl at the new cluster
export KUBECONFIG=$(terraform output -raw kubeconfig_path)
kubectl get nodes
```

To tear the cluster down:

```bash
cd infra
terraform destroy
```

## Status

- [x] Week 1 — Terraform-provisioned local cluster
- [ ] Week 2 — Falco runtime detection layer
- [ ] Week 3 — Detection → auto-remediation service
- [ ] Week 4 — Policy-as-code & CI/CD hardening
- [ ] Week 5 — Dashboard
- [ ] Week 6 — Polish, docs, demo video, open-source PR
