#!/usr/bin/env bash
# setup.sh — reproduces the full Kubernetes Runtime Threat Detection
# platform from a clean checkout, using pre-built Docker Hub images
# (no local build step, no risk of hitting the environment-specific
# bugs documented in docs/week5-findings.md).
#
# Prerequisites (must already be installed): Docker, kubectl, kind,
# Terraform >= 1.5, Helm.
#
# Usage: ./setup.sh

set -euo pipefail

echo "==> Checking prerequisites..."
for cmd in docker kubectl kind terraform helm; do
  if ! command -v "$cmd" &> /dev/null; then
    echo "ERROR: $cmd is not installed. See README.md prerequisites."
    exit 1
  fi
done

echo "==> Provisioning the kind cluster via Terraform..."
cd infra
terraform init -input=false
terraform apply -auto-approve
export KUBECONFIG
KUBECONFIG=$(terraform output -raw kubeconfig_path)
cd ..

echo "==> Waiting for nodes to be Ready..."
kubectl wait --for=condition=Ready nodes --all --timeout=120s

echo "==> Installing Falco..."
helm repo add falcosecurity https://falcosecurity.github.io/charts >/dev/null
helm repo update >/dev/null
kubectl create namespace falco --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install falco falcosecurity/falco \
  --namespace falco \
  -f infra/falco-values.yaml \
  --wait --timeout 3m

echo "==> Deploying the detector (pulling hr2005/k8s-threat-detector from Docker Hub)..."
kubectl apply -f detector/k8s/rbac.yaml
kubectl apply -f detector/k8s/deployment.yaml
kubectl rollout status deployment/detector --timeout=90s

echo "==> Deploying the dashboard (pulling hr2005/k8s-threat-dashboard from Docker Hub)..."
kubectl apply -f dashboard/k8s/deployment.yaml
kubectl rollout status deployment/dashboard --timeout=90s

echo ""
echo "==> Setup complete."
echo ""
echo "Add this to your shell profile so kubectl keeps working in new terminals:"
echo "  export KUBECONFIG=\$(cd $(pwd)/infra && terraform output -raw kubeconfig_path)"
echo ""
echo "View the dashboard:"
echo "  kubectl port-forward svc/dashboard 8090:8090"
echo "  then open http://localhost:8090"
echo ""
echo "Trigger a test attack (see README.md 'Try it yourself'):"
echo "  kubectl run attacker --image=alpine --restart=Never -- sleep 3600"
echo "  kubectl wait --for=condition=Ready pod/attacker"
echo "  kubectl exec -it attacker -- sh   # then type: exit"
