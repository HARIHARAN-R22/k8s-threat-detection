variable "cluster_name" {
  description = "Name of the kind (Kubernetes-in-Docker) cluster"
  type        = string
  default     = "threat-detection"
}

variable "kubernetes_version" {
  description = "Node image tag pinning the Kubernetes version used by kind"
  type        = string
  # kindest/node images: https://github.com/kubernetes-sigs/kind/releases
  default = "kindest/node:v1.31.0"
}

variable "worker_count" {
  description = "Number of worker nodes (mirrors the '2 worker nodes' from the original EKS plan)"
  type        = number
  default     = 2
}
