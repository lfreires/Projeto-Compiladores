# PRD — Sistema Embarcado Perimétrico

> Documento de produto: **o quê** e **por quê**. Requisitos verificáveis estão no [SRS](SRS.md);
> o **como** está na [arquitetura](../architecture/SDD.md).

## 1. Problema

Uma invasão e uma falha de sensor podem produzir sinais parecidos. A central de alarme precisa
agir dentro de um prazo definido, informar quando a cobertura ficou degradada e continuar
decidindo mesmo sem Wi-Fi, nuvem ou agente de IA (PDF, slide 2).

## 2. Produto

Central residencial de quatro zonas com:

- **Detecção local determinística** em FPGA (Basys 3): uma MEF por zona e uma MEF central,
  sirene/buzzer e contramedidas demonstradas com segurança em bancada.
- **Supervisão remota** via gateway ESP32 e MQTT seguro: painel web em PC e celular,
  histórico, estatísticas, alertas por dois canais e comandos de arme/desarme.
- **Agente de IA** que explica estatísticas calculadas pelo backend, ajuda a identificar falsos
  positivos e sensores problemáticos e pode *propor* arme/desarme (texto e voz) sob as mesmas
  regras de autorização do painel.

## 3. Zonas (grupo G6 — pares reservados)

| Zona | Sensor A | Sensor B |
|---|---|---|
| Z1 | P — PIR HC-SR501 | O — óptico/IR (FC-51 ou TCRT5000 + LM393) |
| Z2 | R — reed switch | U — ultrassônico HC-SR04 |
| Z3 | V — vibração SW-420 | I — infravermelho reflexivo FC-51/TCRT5000 (saída ativa em 0) |
| Z4 | M — microfone KY-038 | C — capacitivo TTP223 |

## 4. Usuários

| Persona | Necessidade |
|---|---|
| Morador | Saber se a casa está protegida, receber alerta claro, armar/desarmar de qualquer lugar. |
| Avaliador (professor) | Verificar MEFs, temporização, degradação, segurança, rastreabilidade e reprodução. |
| Engenheirando (autor) | Explicar e modificar qualquer parte ao vivo na arguição individual. |

## 5. Etapas

| Etapa | Escopo | Status |
|---|---|---|
| **1 — Software e gateway** | Firmware ESP32 (eventos artificiais por botões/console), MQTT/TLS, backend, banco, painel, notificações, estatísticas, IA, GCP, testes, documentação | Em andamento |
| **2 — FPGA e integração física** | VHDL, MEFs, Block Design, XDC/Tcl, sensores, interface física FPGA–ESP32, watchdog externo, buzzer, contramedidas, maquete, cabos | Futuro |

A interface FPGA–ESP32 é definida na Etapa 1 ([contrato FPGA](../../contracts/fpga/README.md))
para que a Etapa 2 troque apenas a origem dos eventos.

## 6. Princípios de produto

1. **A central decide; a nuvem informa.** Nada fora do FPGA pode impedir ou atrasar um disparo.
2. **Estado confirmado ≠ estado desejado.** O painel mostra pedidos como *pendentes* até a central confirmar.
3. **Dado velho é sinalizado.** Toda informação exibe quando foi atualizada e se está desatualizada.
4. **Teste nunca se passa por real.** Eventos de ensaio são marcados em todo o caminho e podem ser excluídos das estatísticas.
5. **A IA não inventa números.** Só explica resultados calculados pelo backend.

## 7. Métricas de sucesso

| Métrica | Alvo |
|---|---|
| Botão → painel atualizado (rede local) | ≤ 2 s |
| Botão → e-mail entregue (ambiente local) | ≤ 5 s |
| Eventos perdidos em queda de Wi-Fi de até 60 s | 0 |
| Eventos duplicados no banco após reenvios QoS 1 | 0 |
| Rubrica acadêmica | Nível "Completo" em todos os critérios ([rastreabilidade](TRACEABILITY.md#rubricas)) |

## 8. Fora de escopo

Taser ou qualquer dispositivo de uso restrito a forças de segurança; energizador de cerca
próprio (usa-se interface com energizador comercial); testes de contramedidas em pessoas;
aplicativo mobile nativo (D-007).
