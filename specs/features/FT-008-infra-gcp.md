# FT-008 — Infraestrutura na GCP

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RNF-04, RNF-05, RNF-14 |
| Depende de | FT-001, FT-003 (nada exposto na internet sem autenticação); decisão **P-03** |

## Objetivo
Levar broker, backend, banco e painel para a GCP com custo controlado e procedimento de encerramento.

## Escopo preliminar
- Terraform com variáveis sensíveis fora do Git; Secret Manager.
- Certificado TLS do broker para a ESP32 via internet; plano B de rede (MQTT sobre WebSocket/443) se a rede da universidade bloquear 8883.
- Orçamento + alertas; inventário de recursos; `docs/operations/GCP_TEARDOWN.md`.
- Verificação de serviços e preços na documentação oficial no momento da decisão.

## Regra
Nada é provisionado, habilitado ou implantado sem autorização explícita do usuário.
