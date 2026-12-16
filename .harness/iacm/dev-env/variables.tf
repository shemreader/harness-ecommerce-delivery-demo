variable "developer" {
  type        = string
  description = "Developer name; the namespace will be dev-<developer>"
}

variable "db_storage" {
  type    = string
  default = "1Gi"
}
