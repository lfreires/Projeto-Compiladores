output "ip" {
  description = "IP externo fixo da VM."
  value       = google_compute_address.central.address
}

output "host" {
  description = "Nome público do painel e do broker (sslip.io resolve para o IP)."
  value       = "${replace(google_compute_address.central.address, ".", "-")}.sslip.io"
}

output "ssh" {
  description = "Acesso à VM pelo túnel do IAP."
  value       = "gcloud compute ssh central --zone ${var.zone} --project ${var.project_id} --tunnel-through-iap"
}

output "project_id" {
  value = var.project_id
}

output "zone" {
  value = var.zone
}
