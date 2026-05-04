locals {
  tags = {
    Environment = var.environment
    Project     = var.project_name
    Owner       = var.owner
  }

  naming_prefix = "${var.project_name}-${var.environment}"

  environment_label = var.environment
}