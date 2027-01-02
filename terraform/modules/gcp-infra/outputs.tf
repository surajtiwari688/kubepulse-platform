output "vpc_name" {
  value = google_compute_network.vpc.name
}

output "nginx_vm_ip" {
  value = google_compute_instance.nginx_vm.network_interface[0].access_config[0].nat_ip
}

output "gke_cluster_name" {
  value = google_container_cluster.gke.name
}