# Central perimetral na GCP (FT-008, D-035): uma VM e2-micro com o docker compose.
# Rede própria (sem as regras padrão da rede "default", que abrem SSH para a internet).

locals {
  apis = [
    "compute.googleapis.com",
    "iap.googleapis.com",
    "iam.googleapis.com",
    "billingbudgets.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ]
  tag = "central"
}

data "google_project" "this" {}

resource "google_project_service" "apis" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false
}

# --- Rede --------------------------------------------------------------------------------------

resource "google_compute_network" "vpc" {
  name                    = "central-vpc"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.apis]
}

resource "google_compute_subnetwork" "subnet" {
  name          = "central-${var.region}"
  network       = google_compute_network.vpc.id
  region        = var.region
  ip_cidr_range = "10.10.0.0/24"
}

resource "google_compute_address" "central" {
  name         = "central-ip"
  region       = var.region
  network_tier = "PREMIUM"
  depends_on   = [google_project_service.apis]
}

# Painel (HTTP só para o desafio do Let's Encrypt e redirecionamento) e broker MQTT com TLS.
resource "google_compute_firewall" "public" {
  name          = "central-allow-web-mqtt"
  network       = google_compute_network.vpc.name
  direction     = "INGRESS"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = [local.tag]

  allow {
    protocol = "tcp"
    ports    = ["80", "443", "8883"]
  }
}

# SSH só pelo túnel do IAP (faixa fixa do Google).
resource "google_compute_firewall" "iap_ssh" {
  name          = "central-allow-iap-ssh"
  network       = google_compute_network.vpc.name
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  target_tags   = [local.tag]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

# --- VM ----------------------------------------------------------------------------------------

# Conta de serviço própria, só com escrita de logs e métricas (a padrão do Compute é Editor).
resource "google_service_account" "vm" {
  account_id   = "central-vm"
  display_name = "VM da central perimetral"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "vm_logs" {
  for_each = toset(["roles/logging.logWriter", "roles/monitoring.metricWriter"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.vm.email}"
}

resource "google_compute_instance" "central" {
  name         = "central"
  machine_type = var.machine_type
  zone         = var.zone
  tags         = [local.tag]

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = var.disk_size_gb
      type  = "pd-standard"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.subnet.id
    access_config {
      nat_ip       = google_compute_address.central.address
      network_tier = "PREMIUM"
    }
  }

  service_account {
    email  = google_service_account.vm.email
    scopes = ["cloud-platform"]
  }

  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }

  metadata = {
    enable-oslogin = "TRUE"
    startup-script = file("${path.module}/startup.sh")
  }

  # Trocar a imagem base não deve recriar a VM (e apagar o banco) sem querer.
  lifecycle {
    ignore_changes = [boot_disk[0].initialize_params[0].image]
  }
}

# --- Orçamento ---------------------------------------------------------------------------------

resource "google_billing_budget" "monthly" {
  billing_account = var.billing_account
  display_name    = "Central perimetral - ${var.project_id}"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }

  amount {
    specified_amount {
      currency_code = var.budget_currency
      units         = tostring(var.budget_amount)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 0.9
  }
  threshold_rules {
    threshold_percent = 1.0
  }

  depends_on = [google_project_service.apis]
}
