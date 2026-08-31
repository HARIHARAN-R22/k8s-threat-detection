"""
Detector service: receives Falco alerts (via falcosidekick's generic
webhook output) and triggers automated remediation based on policy.py.

Endpoints:
  POST /webhook   - falcosidekick posts alerts here
  GET  /healthz   - liveness/readiness probe
  GET  /history   - recent remediation actions (for the Week 5 dashboard)
"""

import logging
import os

from flask import Flask, jsonify, request

import audit
from policy import Action, get_action
from remediator import Remediator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("detector.app")

app = Flask(__name__)

# In-cluster by default; set DETECTOR_LOCAL_DEV=1 to use local kubeconfig instead.
_in_cluster = os.environ.get("DETECTOR_LOCAL_DEV") != "1"
remediator = Remediator(in_cluster=_in_cluster)


@app.route("/healthz")
def healthz():
    return jsonify(status="ok")


@app.route("/history")
def history():
    return jsonify(audit.read_all())


@app.route("/webhook", methods=["POST"])
def webhook():
    alert = request.get_json(force=True, silent=True) or {}

    rule = alert.get("rule", "unknown")
    priority = alert.get("priority", "unknown")
    output_fields = alert.get("output_fields", {})

    namespace = output_fields.get("k8s.ns.name") or "default"
    pod_name = output_fields.get("k8s.pod.name")
    container_name = output_fields.get("container.name")

    logger.info(
        "Alert received: rule=%r priority=%r namespace=%r pod=%r",
        rule, priority, namespace, pod_name,
    )

    if not pod_name:
        # Alert isn't attributable to a specific pod (e.g. host-level event) -
        # log it but there's nothing safe to remediate against.
        entry = {
            "rule": rule,
            "priority": priority,
            "action": "log_only",
            "reason": "no k8s.pod.name in alert",
        }
        audit.record(entry)
        return jsonify(entry), 200

    action = get_action(rule, pod_name)
    logger.info("Resolved action for rule %r (pod=%r) -> %s", rule, pod_name, action)

    if action == Action.KILL_POD:
        result = remediator.kill_pod(namespace, pod_name)
    elif action == Action.ISOLATE_NETWORK:
        # Falco alerts don't include full pod label sets, so we isolate by
        # the one label we can reliably derive: the pod name itself, via
        # Kubernetes' built-in metadata.name selector is not supported for
        # NetworkPolicy pod selectors, so in production you'd look up the
        # pod's actual labels via the API first. Kept simple here.
        result = remediator.isolate_network(namespace, pod_name, {"app": pod_name})
    elif action == Action.SCALE_TO_ZERO:
        # Requires mapping pod -> owning deployment; left as a TODO hook.
        result = {"action": "scale_to_zero", "status": "not_implemented"}
    else:
        result = {"action": "log_only", "status": "logged"}

    entry = {
        "rule": rule,
        "priority": priority,
        "namespace": namespace,
        "pod": pod_name,
        "container": container_name,
        **result,
    }
    audit.record(entry)
    return jsonify(entry), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
