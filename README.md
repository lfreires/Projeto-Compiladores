# Projeto Newton — Sistema embarcado perimétrico
[![CI](https://github.com/lfreires/Projeto-Compiladores/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/lfreires/Projeto-Compiladores/actions/workflows/ci.yml)

Projeto final de Sistemas Embarcados (Universidade Presbiteriana Mackenzie): central residencial
de alarme perimétrico com **quatro zonas**, decisão determinística em **FPGA (Basys 3)**, gateway
**ESP32**, **MQTT com TLS**, backend na **Google Cloud Platform**, painel web, alertas por dois
canais e agente de **IA** que explica estatísticas verificáveis.

> A central continua decidindo sem Wi-Fi, nuvem ou agente.

```text
Sensores (4 zonas) → Basys 3 (MEFs) ⇄ ESP32 ⇄ MQTT/TLS ⇄ Backend (FastAPI + PostgreSQL) ⇄ Painel React
                         ↓                                    ↓
                  Sirene / contramedidas              Alertas · Estatísticas · IA
```

## Status

Etapa 1 (software e gateway) em andamento — veja o [roadmap](specs/ROADMAP.md).
Etapa 2 (FPGA, sensores e maquete) a seguir.

## Documentação

| Para… | Leia |
|---|---|
| Entender o produto | [PRD](docs/requirements/PRD.md) |
| Requisitos e rubricas | [SRS](docs/requirements/SRS.md) · [Rastreabilidade](docs/requirements/TRACEABILITY.md) |
| Arquitetura | [SDD](docs/architecture/SDD.md) |
| Interfaces | [MQTT](contracts/mqtt/README.md) · [API](contracts/api/README.md) · [FPGA](contracts/fpga/README.md) |
| Decisões | [DECISIONS.md](docs/decisions/DECISIONS.md) |
| Rodar localmente | [Ambiente local](docs/operations/LOCAL_ENVIRONMENT.md) |
| Fluxo de desenvolvimento | [Diretrizes](docs/engineering/ENGINEERING_GUIDELINES.md) · [Fluxo Git](docs/engineering/GIT_WORKFLOW.md) |

## Início rápido (ambiente local)

```powershell
uv run tools/dev_setup.py
docker compose -f infra/local/docker-compose.yml --env-file infra/local/.env up -d --build
```

API em http://localhost:8000/docs · e-mails de teste em http://localhost:8025.

## Vídeo

https://youtu.be/s2DkE8LfVLg?is=oW7XxqysSTsKgZJu
