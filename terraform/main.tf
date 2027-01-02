terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

variable "project_id" {
  description = "kubepulse-local-project"
  type        = string
}

variable "region" {
  description = "kubepulse-local-region"
  type        = string
  default     = "asia-south1"
}

module "gcp_infra" {
  source = "./modules/gcp-infra"

  project_id  = var.project_id
  region      = var.region
  environment = "dev"
}

output "nginx_vm_ip" {
  value = module.gcp_infra.nginx_vm_ip
}

output "gke_cluster_name" {
  value = module.gcp_infra.gke_cluster_name
}

