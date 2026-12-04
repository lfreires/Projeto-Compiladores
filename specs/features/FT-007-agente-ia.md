# FT-007 — Agente de IA (texto e voz)

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-31, RF-32, RF-33, RF-34, RNF-03 |
| Depende de | FT-005 (funções), FT-003 (autorização), FT-002 (propor comandos); decisão **P-06** |

## Objetivo
Um assistente que responde com números calculados pelo backend, ajuda a identificar falsos
positivos e sensores problemáticos e pode **propor** arme/desarme — nunca executar por conta própria.

## Separação explícita
| Técnica | Papel |
|---|---|
| Regras e estatística (backend) | Calcula todos os números e indicadores (ex.: zona com muitos `AL_DEG` = suspeita de sensor) |
| Modelo de linguagem | Interpreta a pergunta, chama funções, explica o resultado |
| Machine learning | Fora do escopo inicial: poucos dados reais; reavaliar com estratégia de rotulagem |

## Decisão pendente (P-06)
Modelo/serviço (proposta: Gemini via Vertex AI com chamada de funções), voz (Web Speech API no
navegador x serviço de transcrição), custo e limites.

## Critérios preliminares
- Pergunta com resposta conhecida → números idênticos aos da API.
- Pedido de dado inexistente → o agente diz que não sabe.
- Desarme por voz → mesma confirmação autenticada do painel.
