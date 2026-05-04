locals {
  tags = {
    Environment = var.environment_label
    Project     = var.project_name
    Owner       = var.owner
  }

  naming_prefix = "${var.project_name}-${var.environment_label}"

  environment_label = var.environment_label
}