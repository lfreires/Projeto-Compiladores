# Encerramento da central na GCP

Use ao fim da disciplina ou para parar as cobranças. **Apagar é irreversível para o banco**: faça
o backup antes (ver [GCP.md](GCP.md), seção 6). Tudo aqui exige autorização explícita do
responsável pelo projeto.

## Opção A — Apagar o projeto inteiro (recomendado no fim)

```powershell
gcloud projects delete <id-do-projeto>
```

Desliga a cobrança de todos os recursos do projeto. O projeto fica 30 dias em "exclusão pendente"
(pode ser restaurado com `gcloud projects undelete`); depois é apagado de vez. O orçamento fica na
conta de faturamento: apague-o no console (Faturamento → Orçamentos e alertas) se não for mais usar.

## Opção B — Remover só a infraestrutura (manter o projeto)

```powershell
cd infra\gcp\terraform
terraform destroy
```

Remove VM, disco, IP, rede, firewall, conta de serviço e orçamento. As APIs continuam habilitadas
(sem custo).

## Conferência

1. `gcloud compute instances list --project <id>` e `gcloud compute addresses list --project <id>` vazios.
2. Console → Faturamento → Relatórios: sem custo novo nos dias seguintes.
3. ESP32 de volta ao broker local: `uv run tools/dev_setup.py` e gravar o firmware.
4. No PC, os segredos da nuvem (`infra/gcp/.env`, `infra/gcp/generated/`, `terraform.tfstate`)
   podem ser apagados; estão fora do Git.
