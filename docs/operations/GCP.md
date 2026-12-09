# Central na GCP — implantação e operação

Arquitetura e decisões: [FT-008](../../specs/features/FT-008-infra-gcp.md) e D-035. Encerramento:
[GCP_TEARDOWN.md](GCP_TEARDOWN.md).

> **Regra:** nada é criado, habilitado, implantado ou apagado na GCP sem autorização explícita do
> responsável pelo projeto. Os comandos abaixo que criam ou alteram recursos estão marcados com **(cria recurso)**.

## Pré-requisitos (no PC)

`gcloud`, `terraform` (≥ 1.6), Docker Desktop, `uv` e `pnpm`. Conta Google com permissão de criar
projetos e de usar a conta de faturamento.

## 1. Projeto e credenciais (uma vez)

```powershell
gcloud auth login
gcloud auth application-default login          # credencial que o Terraform usa
gcloud billing accounts list                   # anote o ID da conta (XXXXXX-XXXXXX-XXXXXX)
gcloud projects create <id-do-projeto> --name "Projeto Embarcados"                  # (cria recurso)
gcloud billing projects link <id-do-projeto> --billing-account <id-da-conta>    # (cria recurso)
gcloud auth application-default set-quota-project <id-do-projeto>
```

## 2. Infraestrutura (Terraform)

```powershell
cd infra\gcp\terraform
Copy-Item terraform.tfvars.example terraform.tfvars    # preencha project_id, billing_account e a moeda do orçamento
terraform init
terraform plan                                         # confira: só VM, IP, rede, firewall, APIs e orçamento
terraform apply                                        # (cria recurso)
terraform output                                       # ip, host (<ip>.sslip.io) e comando de SSH
```

A VM leva 1–2 minutos no primeiro boot para instalar o Docker (script `startup.sh`).

## 3. Segredos e implantação

```powershell
uv run tools/gcp_setup.py          # .env, CA da nuvem, certificado do broker e passwd
.\tools\gcp_deploy.ps1             # build do painel, cópia pelo IAP e docker compose up na VM (cria recurso)
```

O deploy mostra no fim `https://<ip-com-hífens>.sslip.io`. O primeiro acesso pode levar alguns
segundos enquanto o Caddy obtém o certificado. Para atualizar a aplicação, basta rodar
`.\tools\gcp_deploy.ps1` de novo (o banco e os certificados ficam nos volumes).

## 4. Contas do painel

```powershell
.\tools\gcp_create_user.ps1 ana -Papel admin -Nome "Ana"
```

A senha é pedida no PowerShell, sem eco, e vai para a VM num arquivo temporário copiado pelo
túnel do IAP, apagado nas duas pontas. Não use `gcloud compute ssh ... --ssh-flag=-t` com a senha
digitada no terminal remoto: no Windows o gcloud usa o PuTTY, que pode prender o teclado na pergunta
de confiança da chave da VM. Os outros comandos do `app.cli` (`set-password`, `disable-user`,
`list-users`; ver [LOCAL_ENVIRONMENT.md](LOCAL_ENVIRONMENT.md)) rodam com
`gcloud compute ssh ... --command "cd /opt/central && sudo docker compose exec -T backend python -m app.cli <comando>"`.

## 5. ESP32 apontando para a nuvem

```powershell
uv run tools/gcp_setup.py --firmware                   # reescreve o secrets.h (mantém o Wi-Fi)
cd firmware\esp32; pio run -e release -t upload
```

Para voltar ao broker local: `uv run tools/dev_setup.py` e gravar de novo. Sem a ESP32, o
simulador testa a nuvem: `uv run tools/simulate_device.py --nuvem`.

## 6. Operação

| Tarefa | Comando |
|---|---|
| Entrar na VM | `gcloud compute ssh central --zone us-east1-b --project <id> --tunnel-through-iap` |
| Estado dos serviços | `... --command "cd /opt/central && sudo docker compose ps"` |
| Logs do backend | `... --command "cd /opt/central && sudo docker compose logs --tail 100 backend"` |
| Caixa de e-mails (Mailpit) | `... --ssh-flag="-L 18025:localhost:8025"` e abrir http://localhost:18025 |
| Backup do banco | `... --command "cd /opt/central && sudo docker compose exec -T postgres pg_dump -U perimeter perimeter" > backup.sql` |
| Saúde da API | `curl https://<host>/api/health` |

## 7. Inventário de recursos

| Recurso | Nome | Observação |
|---|---|---|
| Projeto | `<id-do-projeto>` | Dedicado à central |
| VM | `central` (`e2-micro`, `us-east1-b`, Debian 12, disco padrão 20 GB) | Faixa gratuita |
| IP externo estático | `central-ip` | ≈ US$ 3,65/mês |
| Rede / sub-rede | `central-vpc` / `central-us-east1` (`10.10.0.0/24`) | Sem as regras padrão da rede `default` |
| Firewall | `central-allow-web-mqtt` (80, 443, 8883), `central-allow-iap-ssh` (22 só do IAP) | |
| Conta de serviço | `central-vm` | Só escrita de logs e métricas |
| Orçamento | `Central perimetral - <id>` | R$ 60/mês (moeda da conta de faturamento); alertas em 50/90/100% |
| APIs | Compute, IAP, Billing Budgets, Cloud Resource Manager | |

## 8. Limites e cotas (RNF-14)

| Item | Limite | Consequência |
|---|---|---|
| Memória da VM | 1 GB + 2 GB de swap | Serviços usam ~150 MB em repouso; o build do backend usa o swap |
| CPU da VM | e2-micro: fração de 2 vCPUs com rajadas | Builds ficam lentos; operação normal não sente |
| Saída de dados grátis | 1 GB/mês (América do Norte) | Acima disso, cobrança por GB |
| Disco grátis | 30 GB-mês de disco padrão | Usamos 20 GB |
| VM grátis | 1 e2-micro por mês, só em us-west1, us-central1 ou us-east1 | Outra VM ou região é cobrada |
| Let's Encrypt | Limite de certificados por domínio por semana | Recriar a VM muitas vezes pode esgotar; o Caddy tenta a ZeroSSL como reserva |
| sslip.io | Serviço público de DNS de terceiros | Se cair, o painel fica inacessível pelo nome (o IP continua respondendo) |
| Orçamento | Só avisa; **não bloqueia** cobranças | Acompanhar os e-mails de alerta |
| Rede da universidade | Pode bloquear a porta 8883 | Plano B (MQTT sobre WebSocket na 443) ainda não implementado |

Preços conferidos em 2026-12-08: <https://docs.cloud.google.com/free/docs/free-cloud-features> e
<https://cloud.google.com/vpc/pricing>.
