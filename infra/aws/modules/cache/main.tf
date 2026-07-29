variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "redis_node_type" {
  type = string
}

variable "tags" {
  type = map(string)
}

resource "aws_security_group" "redis" {
  name        = "${var.name_prefix}-redis"
  description = "Allow Redis traffic from within the VPC only"
  vpc_id      = var.vpc_id

  ingress {
    description = "Redis from within the VPC only"
    from_port   = 6379
    to_port     = 6379
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, { Name = "${var.name_prefix}-redis-sg" })
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id = "${var.name_prefix}-redis"
  description          = "PulseOps job queue"
  engine               = "redis"
  engine_version       = "7.1"
  node_type            = var.redis_node_type
  num_cache_clusters   = 1
  port                 = 6379
  security_group_ids   = [aws_security_group.redis.id]

  tags = merge(var.tags, { Name = "${var.name_prefix}-redis" })
}

output "address" {
  value = aws_elasticache_replication_group.redis.configuration_endpoint_address
}
