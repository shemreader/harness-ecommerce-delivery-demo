output "namespace" {
  value = kubernetes_namespace.env.metadata[0].name
}

output "db_host" {
  value = "postgres.${kubernetes_namespace.env.metadata[0].name}.svc.cluster.local"
}
