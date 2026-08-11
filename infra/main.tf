provider "kind" {}

resource "kind_cluster" "this" {
  name           = var.cluster_name
  wait_for_ready = true

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role  = "control-plane"
      image = var.kubernetes_version
    }

    dynamic "node" {
      for_each = range(var.worker_count)
      content {
        role  = "worker"
        image = var.kubernetes_version
      }
    }
  }
}
