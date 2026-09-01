package main

# Requires runAsNonRoot: true. Running as root inside a container is not
# itself a host compromise, but it removes a layer of defense-in-depth -
# combined with a container-escape vulnerability, a root-in-container
# process has a much easier path to root-on-host.

deny contains msg if {
	input.kind == "Deployment"
	container := input.spec.template.spec.containers[_]
	not container.securityContext.runAsNonRoot == true
	msg := sprintf("container '%s' must set securityContext.runAsNonRoot: true", [container.name])
}
