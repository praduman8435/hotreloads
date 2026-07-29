output "ecr_api_repository_url" {
  value = module.registry.api_repository_url
}

output "ecr_worker_repository_url" {
  value = module.registry.worker_repository_url
}

output "ecr_web_repository_url" {
  value = module.registry.web_repository_url
}

output "rds_endpoint" {
  description = "Postgres hostname (no port/credentials)"
  value       = module.database.address
}

output "redis_endpoint" {
  value = module.cache.address
}

output "database_secret_arn" {
  value = module.secrets.secret_arn
}
