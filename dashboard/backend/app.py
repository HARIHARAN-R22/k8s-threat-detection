"""
Dashboard backend.

Rather than reading the detector's audit log file directly (which would
require sharing a volume between two pods), this service calls the
detector's existing /history endpoint over the in-cluster Service DNS and
adds aggregation on top. Keeps the detector as the single source of truth
for what actions were taken.
"""

import os
from collections import Counter

import requests
from flask import Flask, jsonify, send_from_directory

DETECTOR_URL = os.environ.get(
    "DETECTOR_URL", "http://detector.default.svc.cluster.local:8080"
)

app = Flask(__name__, static_folder="../frontend", static_url_path="")


def fetch_history():
    try:
        resp = requests.get(f"{DETECTOR_URL}/history", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException:
        return []


@app.route("/api/alerts")
def api_alerts():
    history = fetch_history()
    # newest first
    return jsonify(list(reversed(history)))


@app.route("/api/summary")
def api_summary():
    history = fetch_history()

    total_alerts = len(history)
    action_counts = Counter(entry.get("action", "unknown") for entry in history)
    rule_counts = Counter(entry.get("rule", "unknown") for entry in history)

    remediations_taken = sum(
        count for action, count in action_counts.items()
        if action in ("kill_pod", "isolate_network", "scale_to_zero")
    )

    top_rule = rule_counts.most_common(1)
    top_rule_name = top_rule[0][0] if top_rule else "—"

    return jsonify({
        "total_alerts": total_alerts,
        "remediations_taken": remediations_taken,
        "top_rule": top_rule_name,
        "action_breakdown": dict(action_counts),
    })


@app.route("/healthz")
def healthz():
    return jsonify(status="ok")


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8090)
