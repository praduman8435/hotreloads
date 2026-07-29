variable "name_prefix" {
  type = string
}

variable "database_url" {
  type      = string
  sensitive = true
}

variable "tags" {
  type = map(string)
}

resource "aws_secretsmanager_secret" "database_url" {
  name = "${var.name_prefix}/database-url"

  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "database_url" {
  secret_id     = aws_secretsmanager_secret.database_url.id
  secret_string = var.database_url
}

output "secret_arn" {
  value = aws_secretsmanager_secret.database_url.arn
}
