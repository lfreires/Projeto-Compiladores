variable "project_id" {
  description = "Projeto GCP dedicado à central (D-035)."
  type        = string
}

variable "billing_account" {
  description = "ID da conta de faturamento (XXXXXX-XXXXXX-XXXXXX) para o orçamento."
  type        = string
}

variable "region" {
  description = "Região com e2-micro na faixa gratuita."
  type        = string
  default     = "us-east1"
}

variable "zone" {
  type    = string
  default = "us-east1-b"
}

variable "machine_type" {
  type    = string
  default = "e2-micro"
}

variable "disk_size_gb" {
  description = "Disco padrão; até 30 GB ficam na faixa gratuita."
  type        = number
  default     = 20
}

variable "budget_amount" {
  description = "Teto do orçamento mensal (só avisa; não bloqueia cobranças)."
  type        = number
  default     = 10
}

variable "budget_currency" {
  description = "Moeda da conta de faturamento (precisa ser a mesma da conta)."
  type        = string
  default     = "USD"
}
