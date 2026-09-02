# Week 1 — Infra Foundation: Findings

## Key decision: AWS EKS → local `kind` cluster

The original plan targeted AWS EKS. Before writing any Terraform, weighed
the cost: EKS's control plane alone runs ~$0.10/hr (~$73/month if left
running), plus EC2 costs for worker nodes — not free-tier eligible. AWS's
newer account credits ($100–$200) could have covered it if the cluster
was destroyed after every session, but that adds real operational risk
(a forgotten `terraform destroy` becomes a real bill) for a project with
no actual need to run on real cloud infrastructure.

Decided instead to build entirely on [`kind`](https://kind.sigs.k8s.io/)
(Kubernetes-in-Docker) — a real Kubernetes API server, running locally as
Docker containers, completely free. Falco, OPA, a Python remediation
service, and a dashboard don't care whether the cluster is EKS or `kind`;
Kubernetes is Kubernetes. Terraform is still used to provision the
cluster (via the `tehcyx/kind` provider), so the infra-as-code story and
skill stay intact — only the target changed, not the practice.

Trade-off accepted: no hands-on practice with real AWS IAM/VPC
networking. Documented as a known limitation rather than hidden — the
production-equivalent AWS architecture (VPC, IAM roles, EKS) is
describable even though it was never deployed for this project.

## Toolchain setup (Linux)

Installed and verified: Docker Engine, kubectl, `kind`, Terraform
(>= 1.5), Helm, Trivy. All confirmed working via version checks before
writing any Terraform.

## What was built

Terraform module (`infra/`) provisioning a 3-node `kind` cluster:
- `versions.tf` — pins the `tehcyx/kind` provider
- `variables.tf` — cluster name, Kubernetes version (`kindest/node:v1.31.0`), worker count (2, matching the original "2 worker nodes" plan)
- `main.tf` — the `kind_cluster` resource: 1 control-plane node + N worker nodes via a `dynamic "node"` block
- `outputs.tf` — exposes the cluster name, kubeconfig path, and API endpoint

Repo structure established up front: `/infra`, `/detector`, `/policies`,
`/dashboard`, `/.github/workflows` — so every later week had a
predictable place to land its files.

## Verification

```
terraform apply
export KUBECONFIG=$(terraform output -raw kubeconfig_path)
kubectl get nodes
```

Result: 3 nodes, all `Ready` —
`threat-detection-control-plane`, `threat-detection-worker`,
`threat-detection-worker2`, running Kubernetes v1.31.0. Took under 2
minutes end-to-end on a clean machine (dominated by the `kindest/node`
image pull).

Committed as the Week 1 deliverable: `terraform apply` reproduces a
working cluster from a clean checkout, with a README documenting exactly
how.

## Deliverable status

- [x] Terraform modules provision a minimal working cluster (reproducible via `terraform apply`)
- [x] Clean repo structure established for all future weeks
- [x] Zero cloud cost — verified decision, documented trade-off
- [x] README documents how to reproduce it from scratch
