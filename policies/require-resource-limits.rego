package main

# Requires every container to declare CPU and memory limits. Without
# limits, a single misbehaving or compromised container can starve every
# other workload on the node - relevant here since our detector service
# and Falco itself both need guaranteed headroom to keep working during
# an active incident.

deny contains msg if {
    input.kind == "Deployment"
    container := input.spec.template.spec.containers[_]
    not container.resources.limits.cpu
    msg := sprintf("container '%s' is missing spec.resources.limits.cpu", [container.name])
}

deny contains msg if {
    input.kind == "Deployment"
    container := input.spec.template.spec.containers[_]
    not container.resources.limits.memory
    msg := sprintf("container '%s' is missing spec.resources.limits.memory", [container.name])
}
