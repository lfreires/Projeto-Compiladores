# Segurança

## 1. Ameaças e controles

| Ameaça | Controle | Status |
|---|---|---|
| Escuta ou alteração na rede (Wi-Fi/internet) | TLS ≥ 1.2 em MQTT; ESP32 valida a CA do broker | E1 local ✅ |
| Dispositivo falso publicando eventos | Usuário e senha por dispositivo; ACL por tópico (`%u` = `device_id`); backend confere `device_id` do payload contra o tópico | ✅ |
| Dispositivo publicando em nome de outro | ACL `pattern write perimeter/v1/%u/...` | ✅ |
| Comando antigo reexecutado (replay) | `cmd` nunca retido; `expires_at` curto; `cmd_id` já visto é recusado | FT-002 |
| Comando sem autorização | API autenticada; desarme com confirmação | FT-003 |
| Payload malformado ou malicioso | Validação estrita pelo schema (`extra = forbid`, limites de tamanho) | ✅ |
| Alerta repetido / inundação | Restrição única de notificação; um alerta por incidente/zona | ✅ |
| Segredo vazado no repositório público | `.gitignore` + geração local + varredura no CI (FT-010) | Parcial |
| Abuso da IA (comando por injeção de texto) | Agente só propõe; execução passa pela mesma autorização e confirmação da API | FT-007 |
| Indisponibilidade da nuvem | Central decide localmente (RNF-01); painel mostra desatualizado | Projeto |
| Modo debug em produção | Build `release` sem Debug Source; eventos de debug sempre `test: true` | FT-001 |

## 2. Credenciais

| Credencial | Onde nasce | Onde fica | Versionada? |
|---|---|---|---|
| Senhas MQTT (backend, dispositivos) | `tools/dev_setup.py` (aleatórias) | `infra/local/.env`, `generated/passwd` (hash), `secrets.h` | Não |
| Senha do Postgres | `tools/dev_setup.py` | `infra/local/.env` | Não |
| CA e certificado do broker | `tools/dev_setup.py` | `infra/local/generated/` | Não |
| Wi-Fi | Usuário | `firmware/esp32/include/secrets.h` | Não |
| Segredos na GCP | FT-008 | Secret Manager | Não |

## 3. Repositório público

- Nunca versionar: `.env`, chaves, certificados, `secrets.h`, `terraform.tfvars`, estado do Terraform, IDs de projeto ou IPs públicos de produção.
- Exemplos usam valores fictícios (`central-01`, `morador@exemplo.local`).
- Antes de cada commit: `git status` sem arquivos de segredo (CA-9 da FT-001). No CI: varredura de segredos (FT-010).
- Se um segredo vazar: considerar comprometido, **trocar** (rodar `dev_setup.py --force-certs` / gerar novas senhas) — apagar do histórico não basta.

## 4. Desenvolvimento x produção

| Aspecto | Desenvolvimento | Produção (alvo) |
|---|---|---|
| CA | Autoassinada local | CA própria do projeto ou certificado público (FT-008) |
| Firmware | Build `debug` | Build `release` |
| Usuários do painel | — | FT-003 |
| Banco e broker | Docker local | GCP, sem portas administrativas abertas |
