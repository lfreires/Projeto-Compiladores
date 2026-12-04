# FT-005 — Histórico filtrável e estatísticas

| Campo | Valor |
|---|---|
| Status | DRAFT |
| Requisitos | RF-21, RF-23, RF-24, RF-31 (funções do backend) |
| Depende de | FT-001 |

## Objetivo
Estatísticas verificáveis por zona e período, com e sem eventos de teste, que também servirão
de funções para o agente de IA.

## Escopo preliminar
- Backend: módulo `stats` com `consultar_eventos(zona, período, incluir_teste)` e
  `calcular_estatisticas(zona, período, incluir_teste)` → disparos, proporção de disparos degradados,
  tempo em falha/degradado, tempo offline, zonas mais frequentes.
- API: endpoints de estatística (contrato a definir antes de READY).
- Painel: tela Estatísticas com gráficos (shadcn charts) e filtros no Histórico.

## Critério-chave
Cada número exibido é reproduzível por uma consulta SQL documentada.
