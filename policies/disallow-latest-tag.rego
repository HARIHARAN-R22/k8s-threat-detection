package main

# Disallows the :latest tag.
deny contains msg if {
    input.kind == "Deployment"
    container := input.spec.template.spec.containers[_]
    endswith(container.image, ":latest")
    msg := sprintf("container '%s' must not use the ':latest' tag (image: %s)", [container.name, container.image])
}

# Disallows images without an explicit tag.
deny contains msg if {
    input.kind == "Deployment"
    container := input.spec.template.spec.containers[_]
    not contains(container.image, ":")
    msg := sprintf("container '%s' image has no explicit tag (image: %s)", [container.name, container.image])
}
