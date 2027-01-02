#Custom VPC
resource "google_compute_network" "vpc" {
  name                    = "kubepulse-vpc-${var.environment}"
  auto_create_subnetworks = false
}

# Custom Subnet
resource "google_compute_subnetwork" "subnet" {
  name          = "kubepulse-subnet-${var.environment}"
  ip_cidr_range = "10.10.0.0/16"
  region        = var.region
  network       = google_compute_network.vpc.id
}

# Firewall rule to allow SSH, HTTP, and HTTPS traffic
resource "google_compute_firewall" "allow_web_ssh" {
  name    = "kubepulse-allow-web-ssh-${var.environment}"
  network = google_compute_network.vpc.name
  allow {
    protocol = "tcp"
    ports    = ["22", "80", "443"]
  }
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["kubepulse-proxy"]
}

# Ubuntu Linux VM (for Ansible hardening + Nginx reverse proxy)
resource "google_compute_instance" "nginx_vm" {
  name         = "kubepulse-nginx-vm-${var.environment}"
  machine_type = "e2-micro"
  zone         = var.zone
  tags         = ["kubepulse-proxy"]

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2204-lts"
      size  = 20
    }
  }
  network_interface {
    network = google_compute_subnetwork.subnet.id
    access_config {
      // Ephemeral public IP
    }
  }

  metadata = {
    enable-oslogin = "TRUE"
  }
}

# GKE Cluster (minimal node pool for cost efficiency)
resource "google_container_cluster" "gke" {
  name                     = "kubepulse-gke-${var.environment}"
  location                 = var.zone
  network                  = google_compute_network.vpc.id
  subnetwork               = google_compute_subnetwork.subnet.id
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = false
}

resource "google_container_node_pool" "primary_nodes" {
  name       = "kubepulse-node-pool-${var.environment}"
  cluster    = google_container_cluster.gke.name
  location   = var.zone
  node_count = 1

  node_config {
    machine_type = "e2-medium"
    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform",
    ]
  }
}