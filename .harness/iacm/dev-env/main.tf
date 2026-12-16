terraform {
  required_providers {
    kubernetes = { source = "hashicorp/kubernetes", version = "~> 2.30" }
    random     = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

# The delegate runs in-cluster, so no kubeconfig is needed
provider "kubernetes" {}

locals {
  namespace = "dev-${var.developer}"
  labels = {
    "app.kubernetes.io/managed-by" = "harness-iacm"
    "env-type"                     = "temp-dev"
    "owner"                        = var.developer
  }
}

resource "kubernetes_namespace" "env" {
  metadata {
    name   = local.namespace
    labels = local.labels
  }
}

resource "kubernetes_resource_quota" "env" {
  metadata {
    name      = "dev-quota"
    namespace = kubernetes_namespace.env.metadata[0].name
  }
  spec {
    hard = {
      "requests.cpu"    = "2"
      "requests.memory" = "4Gi"
      "limits.cpu"      = "4"
      "limits.memory"   = "8Gi"
      "pods"            = "20"
    }
  }
}

resource "random_password" "db" {
  length  = 20
  special = false
}

resource "kubernetes_secret" "db" {
  metadata {
    name      = "postgres-credentials"
    namespace = kubernetes_namespace.env.metadata[0].name
  }
  data = {
    POSTGRES_USER     = "app"
    POSTGRES_PASSWORD = random_password.db.result
    POSTGRES_DB       = "app"
  }
}

resource "kubernetes_stateful_set" "postgres" {
  metadata {
    name      = "postgres"
    namespace = kubernetes_namespace.env.metadata[0].name
    labels    = { app = "postgres" }
  }
  spec {
    service_name = "postgres"
    replicas     = 1
    selector { match_labels = { app = "postgres" } }
    template {
      metadata { labels = { app = "postgres" } }
      spec {
        container {
          name  = "postgres"
          image = "postgres:16-alpine"
          port { container_port = 5432 }
          env_from {
            secret_ref { name = kubernetes_secret.db.metadata[0].name }
          }
          volume_mount {
            name       = "data"
            mount_path = "/var/lib/postgresql/data"
            sub_path   = "pgdata"
          }
          resources {
            requests = { cpu = "100m", memory = "256Mi" }
            limits   = { cpu = "500m", memory = "512Mi" }
          }
        }
      }
    }
    volume_claim_template {
      metadata { name = "data" }
      spec {
        access_modes = ["ReadWriteOnce"]
        resources { requests = { storage = var.db_storage } }
      }
    }
  }
}

resource "kubernetes_service" "postgres" {
  metadata {
    name      = "postgres"
    namespace = kubernetes_namespace.env.metadata[0].name
  }
  spec {
    selector = { app = "postgres" }
    port {
      port        = 5432
      target_port = 5432
    }
  }
}
