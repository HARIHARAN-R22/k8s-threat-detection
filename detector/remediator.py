"""
Executes remediation actions against the Kubernetes API.

Runs in-cluster using the pod's own ServiceAccount credentials (via
config.load_incluster_config()). The ServiceAccount needs RBAC permissions
to delete pods, create NetworkPolicies, and patch deployment scale — see
../policies/detector-rbac.yaml.
"""

import logging
from datetime import datetime, timezone

from kubernetes import client, config
from kubernetes.client.rest import ApiException

logger = logging.getLogger("detector.remediator")


class Remediator:
    def __init__(self, in_cluster: bool = True):
        if in_cluster:
            config.load_incluster_config()
        else:
            config.load_kube_config()  # for local dev/testing

        self.core_v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()
        self.networking_v1 = client.NetworkingV1Api()

    def kill_pod(self, namespace: str, pod_name: str) -> dict:
        try:
            self.core_v1.delete_namespaced_pod(name=pod_name, namespace=namespace)
            return self._result("kill_pod", namespace, pod_name, "success")
        except ApiException as e:
            return self._result("kill_pod", namespace, pod_name, "error", str(e))

    def isolate_network(self, namespace: str, pod_name: str, pod_labels: dict) -> dict:
        """Applies a deny-all NetworkPolicy scoped to this pod's labels."""
        policy_name = f"isolate-{pod_name}"[:253]
        body = client.V1NetworkPolicy(
            metadata=client.V1ObjectMeta(name=policy_name, namespace=namespace),
            spec=client.V1NetworkPolicySpec(
                pod_selector=client.V1LabelSelector(match_labels=pod_labels),
                policy_types=["Ingress", "Egress"],
                ingress=[],
                egress=[],
            ),
        )
        try:
            self.networking_v1.create_namespaced_network_policy(namespace=namespace, body=body)
            return self._result("isolate_network", namespace, pod_name, "success")
        except ApiException as e:
            return self._result("isolate_network", namespace, pod_name, "error", str(e))

    def scale_to_zero(self, namespace: str, deployment_name: str) -> dict:
        try:
            self.apps_v1.patch_namespaced_deployment_scale(
                name=deployment_name,
                namespace=namespace,
                body={"spec": {"replicas": 0}},
            )
            return self._result("scale_to_zero", namespace, deployment_name, "success")
        except ApiException as e:
            return self._result("scale_to_zero", namespace, deployment_name, "error", str(e))

    @staticmethod
    def _result(action: str, namespace: str, target: str, status: str, detail: str = "") -> dict:
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "namespace": namespace,
            "target": target,
            "status": status,
            "detail": detail,
        }
