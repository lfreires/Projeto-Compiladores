# FT-010 — Repositório público e CI

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RNF-04, RNF-11, RNF-12 |
| Depende de | decisão **P-08** |

## Objetivo
Publicar o repositório no GitHub com CI que garanta qualidade e ausência de segredos.

## Escopo preliminar
- GitHub Actions: backend (ruff + pytest), frontend (lint + build + testes), firmware (`pio run` debug/release + `pio test -e native`), contrato.
- Varredura de segredos (ex.: gitleaks) em todo push.
- `main` protegida; merge por pull request com revisão cruzada.
- README de reprodução do zero; link do vídeo no YouTube.
