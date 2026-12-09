# FT-008 — Infraestrutura na GCP

| Campo | Valor |
|---|---|
| Status | IN_PROGRESS |
| Requisitos | RNF-04, RNF-05, RNF-14 |
| Depende de | FT-001, FT-003 (nada exposto na internet sem autenticação) |
| Decisões | D-035 (VM única na GCP; resolve P-03) |

## Objetivo
Levar broker, backend, banco e painel para a GCP com custo controlado, HTTPS no painel, TLS no
broker para a ESP32 via internet e procedimento de encerramento.

## Arquitetura (D-035)

```mermaid
flowchart LR
    ESP[ESP32] -->|MQTT + TLS 8883<br/>CA própria| MQ
    NAV[Navegador] -->|HTTPS 443<br/>Let's Encrypt| CADDY
    subgraph VM["VM e2-micro · us-east1 · Debian 12 · docker compose"]
        CADDY[Caddy<br/>painel estático + /api] --> BE[Backend FastAPI]
        MQ[(Mosquitto)] <--> BE
        BE --> PG[(PostgreSQL)]
        BE --> MP[Mailpit<br/>só 127.0.0.1]
    end
    DEV[PC do projeto] -->|SSH só via IAP| VM
```

| Item | Escolha |
|---|---|
| Projeto | Projeto GCP dedicado, ligado à conta de faturamento do usuário; encerrar = apagar o projeto |
| Região / zona | `us-east1` / `us-east1-b` (faixa gratuita do e2-micro) |
| Máquina | `e2-micro` (2 vCPU compartilhadas, 1 GB) + 2 GB de swap; disco padrão de 20 GB |
| Endereço | IP externo estático; nome `<ip-com-hífens>.sslip.io` (sem domínio próprio) |
| HTTPS do painel | Caddy com certificado Let's Encrypt automático; painel e API na mesma origem |
| Broker | Mosquitto na porta 8883 com a CA própria do projeto (mesmo esquema do ambiente local) |
| SSH | Só pelo IAP (`35.235.240.0/20`); porta 22 fechada para a internet |
| E-mail | Mailpit dentro da VM (só `127.0.0.1`, acesso por túnel); e-mail real fica para a FT-006 |
| Orçamento | R$ 60/mês (a conta de faturamento é em reais; ≈ US$ 10) com alertas em 50%, 90% e 100% (alertas não bloqueiam cobranças) |
| IaC | Terraform em `infra/gcp/terraform`; estado e variáveis locais fora do Git |
| Segredos | Gerados por `tools/gcp_setup.py` em `infra/gcp/.env` e `infra/gcp/generated/` (fora do Git) e copiados para a VM pelo túnel IAP |

Custo esperado (preços conferidos em 2026-12-08 nas páginas oficiais): VM e2-micro e 20 GB de
disco padrão dentro da faixa gratuita; IP externo em uso US$ 0,005/h (≈ US$ 3,65/mês); 1 GB/mês
de saída gratuito. Fontes: <https://docs.cloud.google.com/free/docs/free-cloud-features> e
<https://cloud.google.com/vpc/pricing>.

## Regras

| Situação | Resultado |
|---|---|
| Acesso ao painel | Só por HTTPS; cookie de sessão com `Secure` |
| Acesso à API | Mesma origem do painel (`/api`), exige login como no local |
| ESP32 | Conecta em `<host>.sslip.io:8883` com TLS e senha própria; ACL igual à local |
| Banco, backend, Mailpit | Sem porta aberta para a internet |
| SSH | Só via IAP com a conta do usuário |
| Mudança de infraestrutura | Nada é criado, habilitado, implantado ou apagado na GCP sem autorização explícita do usuário |

## Critérios de aceitação
- [x] CA-1 `terraform validate` e `terraform fmt -check` passam; o plano cria só VM, IP, regras de firewall, APIs e orçamento.
- [ ] CA-2 Painel abre em `https://<host>.sslip.io` com certificado válido; login e SSE funcionam.
- [ ] CA-3 A ESP32 com `secrets.h` da nuvem conecta ao broker na VM e o painel mostra o retrato da central.
- [x] CA-4 Portas abertas na VM: só 80, 443 e 8883 (verificado de fora); SSH só pelo IAP.
- [x] CA-5 Orçamento de R$ 60 com alertas em 50/90/100% criado na conta de faturamento.
- [x] CA-6 Runbooks: implantação (`docs/operations/GCP.md`) e encerramento (`docs/operations/GCP_TEARDOWN.md`), com inventário de recursos e limites/cotas (RNF-14).
- [ ] CA-7 Nenhum segredo, estado do Terraform ou `tfvars` no Git (gitleaks no CI).

## Frentes de trabalho

| Frente | Branch | Arquivos | Status |
|---|---|---|---|
| WS-E Infra | `ft-008/infra-gcp` | `infra/gcp/**`, `tools/gcp_setup.py`, `tools/gcp_deploy.ps1`, `tools/dev_setup.py` (funções reaproveitadas), `docs/operations/GCP*.md`, `docs/architecture/INFRASTRUCTURE.md`, `.gitignore`, `.github/workflows/ci.yml` (job `infra`) | IN_PROGRESS |

## Evidências
| Data | Frente | Comando / procedimento | Resultado |
|---|---|---|---|
| 2026-12-08 | WS-E | `terraform fmt -check` e `terraform validate` (local e no contêiner `hashicorp/terraform:1.14.4` do CI) | Configuração válida; lock com provedores para Linux, Windows e macOS |
| 2026-12-08 | WS-E | Pacote da nuvem rodando no Docker do PC (mesmos arquivos do deploy, `PUBLIC_HOST=localhost`, portas remapeadas) | Painel 200 e API pelo Caddy com HTTPS, HSTS e `X-Frame-Options`; HTTP → HTTPS (308); backend com `mqtt_connected: true` no broker da CA da nuvem; `simulate_device.py --nuvem` publicou e o backend abriu e fechou o incidente; login com cookie `Secure` + `HttpOnly`; SSE entregou eventos ao vivo através do Caddy; memória total ~135 MB |
| 2026-12-09 | WS-E | Projeto `projeto-newton-2612` (exibido como "Projeto Embarcados") criado e ligado à conta de faturamento; `terraform apply` | CA-1/CA-5: 14 recursos (APIs, VPC, sub-rede, IP 35.229.68.154, 2 regras de firewall, conta de serviço + 2 papéis, VM e2-micro, orçamento). Ajustes no caminho: API de IAM faltando (corrigida em `main.tf`) e orçamento na moeda da conta (R$ 60, alertas 50/90/100%) |
| 2026-12-09 | WS-E | `uv run tools/gcp_setup.py` + `.\tools\gcp_deploy.ps1`; verificação de fora | CA-2 (parcial): `https://35-229-68-154.sslip.io` com certificado Let's Encrypt válido, HSTS e HTTP → HTTPS (308); `/api/health` com `mqtt_connected: true`. CA-4: de fora, só 80, 443 e 8883 aceitam conexão (22, 5432, 8000, 8025 e 1025 fechadas); SSH funciona só pelo IAP. `simulate_device.py --nuvem` publicou pela internet com TLS e os eventos foram gravados no banco da VM. Memória da VM: ~640 MB usados + 97 MB de swap. Corrigidos no deploy: permissões (pasta 755, chave/passwd/ACL só do Mosquitto) e recriação dos contêineres |
