terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "local" {}
}

provider "aws" {
  region = var.aws_region
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

module "network" {
  source = "./modules/network"

  name_prefix         = local.name_prefix
  vpc_cidr            = var.vpc_cidr
  public_subnet_cidrs = var.public_subnet_cidrs
  tags                = local.tags
}

module "database" {
  source = "./modules/database"

  name_prefix          = local.name_prefix
  vpc_id               = module.network.vpc_id
  vpc_cidr             = var.vpc_cidr
  subnet_ids           = module.network.public_subnets
  db_username          = var.db_username
  db_password          = var.db_password
  db_instance_class    = var.db_instance_class
  db_allocated_storage = var.db_allocated_storage
  tags                 = local.tags
}

module "cache" {
  source = "./modules/cache"

  name_prefix     = local.name_prefix
  vpc_id          = module.network.vpc_id
  vpc_cidr        = var.vpc_cidr
  redis_node_type = var.redis_node_type
  tags            = local.tags
}

module "registry" {
  source = "./modules/registry"

  project_name = var.project_name
  name_prefix  = local.name_prefix
  tags         = local.tags
}

module "secrets" {
  source = "./modules/secrets"

  name_prefix  = local.name_prefix
  database_url = "postgresql://${var.db_username}:${var.db_password}@${module.database.address}:5432/pulseops"
  tags         = local.tags
}

module "eks" {
  source = "./modules/eks"
  count  = var.enable_eks ? 1 : 0

  name_prefix         = local.name_prefix
  cluster_version     = var.cluster_version
  node_instance_types = var.node_instance_types
  vpc_id              = module.network.vpc_id
  subnet_ids          = module.network.public_subnets
  tags                = local.tags
}
