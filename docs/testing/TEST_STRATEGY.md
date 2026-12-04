# Estratégia de testes

Regra: **nenhum teste é declarado aprovado sem ter sido executado** (regra R5 de `docs/engineering/ENGINEERING_GUIDELINES.md`).
Evidência = comando + data + resultado, registrada na seção *Evidências* da feature.

## 1. Níveis

| Nível | O que cobre | Ferramenta | Onde roda |
|---|---|---|---|
| Contrato | Exemplos ↔ JSON Schema ↔ modelos Pydantic; OpenAPI ↔ fixtures | pytest + jsonschema | PC |
| Unitário backend | Regras puras (incidentes, frescor, conteúdo do alerta) | pytest | PC |
| Unitário firmware | `domain`, `report_diff`, `codec`, `outbox` | Unity (`pio test -e native`) | PC |
| Unitário frontend | Mapeamentos de domínio, formatação | Vitest | PC |
| Integração | Stack Docker + simulador de dispositivo publicando no broker real | `tools/simulate_device.py` | PC |
| Hardware ESP32 | Botões, TLS real, queda de Wi-Fi, watchdog, reboot | ESP32 + stack local | Bancada |
| Ponta a ponta | Botão/simulador → painel → e-mail, verificado no navegador | Manual roteirizado (+ Playwright opcional) | PC + ESP32 |
| FPGA (Etapa 2) | Testbench das MEFs, timing, vetores do protocolo | Vivado | Laboratório |

## 2. Três mundos, sempre separados

| Mundo | Exemplos | Quando |
|---|---|---|
| **Software puro** | Contrato, unitários, integração com simulador | Todo commit |
| **ESP32 real** | Fila offline, watchdog, reconexão, TLS na placa | Ao fechar frentes de firmware |
| **FPGA real** | MEFs, Tcorr, atraso 0–120 s, contramedidas | Etapa 2, no laboratório |

Um teste com simulador **não** substitui o teste equivalente na ESP32 real: a evidência informa qual foi executado.

## 3. Casos obrigatórios por tema

| Tema | Caso | Feature |
|---|---|---|
| Duplicidade | Mesmo `event` entregue duas vezes → 1 registro | FT-001 |
| Múltiplas zonas | Duas zonas no mesmo ciclo → 1 incidente com 2 zonas, 2 alertas | FT-001, FT-004 |
| Confirmação | `CONFIRMA → AL_NORMAL` não abre novo incidente | FT-001 |
| Reconexão | Wi-Fi desligado 60 s com eventos → entregues depois, sem duplicar | FT-001 |
| Indisponibilidade | Broker parado → backend reconecta; painel mostra desatualizado | FT-001 |
| Watchdog | Comando `hang` → reset por TWDT, motivo registrado, sistema retoma | FT-001 |
| Comandos expirados | `cmd` com validade vencida → `EXPIRED`, nada executado | FT-002 |
| Comando repetido | Mesmo `cmd_id` → resultado conhecido, sem nova execução | FT-002 |
| Segurança | Conexão sem TLS/credencial recusada; publicar em tópico alheio recusado | FT-001, FT-003 |
| Estatística | Com e sem eventos de teste, números conferidos à mão | FT-005 |
| IA | Pergunta com resposta conhecida; recusa de dado inexistente | FT-007 |

## 4. Simulador de dispositivo

`tools/simulate_device.py` (FT-001, WS-A) publica mensagens do contrato com as credenciais de
`central-sim`, permitindo testar backend e painel sem ESP32. Ele é um **reprodutor de cenários**,
não uma emulação da central.
