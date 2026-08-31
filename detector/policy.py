"""
Maps Falco rule names + priority to a remediation action.

Design principle (from Week 2 findings): Falco's default rules fire on a lot
of benign startup noise at Critical priority (e.g. 'Drop and execute new
binary in container' on kubelet mount operations). Priority alone is NOT a
safe signal to act on. Instead we maintain an explicit allowlist of rule
names we trust enough to auto-remediate on, each mapped to a specific
action. Anything not in this map is logged but not acted upon.

Self-targeting guard (found in Week 3 testing): the detector's own pod
talks to the Kubernetes API to do its job, which legitimately triggers
Falco's 'Contact K8S API Server From Container' rule. Without a guard, the
detector would try to auto-isolate itself the moment it took its first
action — cutting off its own network access, including the webhook it
needs to keep receiving alerts. EXCLUDED_PODS_PREFIXES stops remediation
from ever targeting known security-tooling pods, regardless of which rule
fired.
"""

from enum import Enum


class Action(str, Enum):
    KILL_POD = "kill_pod"
    ISOLATE_NETWORK = "isolate_network"
    SCALE_TO_ZERO = "scale_to_zero"
    LOG_ONLY = "log_only"


# rule name -> action
# Tune this as you observe more alert patterns from your own testing.
RULE_ACTION_MAP = {
    "Terminal shell in container": Action.ISOLATE_NETWORK,
    "Write below etc": Action.KILL_POD,
    "Unexpected outbound connection destination": Action.ISOLATE_NETWORK,
    "Drop and execute new binary in container": Action.LOG_ONLY,  # noisy on kind; log only until tuned
    # 'Contact K8S API Server From Container' deliberately omitted: too many
    # legitimate pods (including this detector) talk to the K8s API. Needs a
    # smarter allowlist (e.g. by service account) before it's safe to act on.
}

DEFAULT_ACTION = Action.LOG_ONLY

# Pod name prefixes that must NEVER be remediated against, regardless of
# which rule fired. Prevents the detector (or other security tooling) from
# taking action against itself or its own dependencies.
EXCLUDED_POD_PREFIXES = (
    "detector-",
    "falco-",
)


def is_excluded(pod_name: str) -> bool:
    if not pod_name:
        return False
    return pod_name.startswith(EXCLUDED_POD_PREFIXES)


def get_action(rule_name: str, pod_name: str = "") -> Action:
    if is_excluded(pod_name):
        return Action.LOG_ONLY
    return RULE_ACTION_MAP.get(rule_name, DEFAULT_ACTION)
