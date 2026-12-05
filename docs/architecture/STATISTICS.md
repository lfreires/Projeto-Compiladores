# Estatísticas — de onde vem cada número (FT-005)

Critério-chave da FT-005: todo número de `GET /api/stats` é reproduzível por uma consulta SQL.
O backend calcula em Python (`app/modules/stats/service.py`, função `calcular_estatisticas`) e os
testes de integração conferem o resultado; as consultas abaixo dão o mesmo valor direto no PostgreSQL.

Parâmetros: `:device`, `:zone` (ou nulo), `:start`, `:end`, `:include_test`, e
`:horizon = least(:end, now())` (tempo futuro não conta).

## Disparos (D-023: disparo = incidente)

```sql
-- triggers e degraded_triggers (com :zone, acrescente: AND :zone = ANY(zones))
SELECT count(*) AS triggers,
       count(*) FILTER (WHERE degraded) AS degraded_triggers
FROM incidents
WHERE device_id = :device AND opened_at >= :start AND opened_at < :end
  AND (:include_test OR NOT test);

-- hidden_test_triggers (só quando :include_test = false)
SELECT count(*) FROM incidents
WHERE device_id = :device AND opened_at >= :start AND opened_at < :end AND test;

-- by_zone[].triggers / degraded_triggers e top_zones (ordem: triggers desc, zona asc)
SELECT z AS zone, count(*) AS triggers, count(*) FILTER (WHERE degraded) AS degraded_triggers
FROM incidents, unnest(zones) AS z
WHERE device_id = :device AND opened_at >= :start AND opened_at < :end
  AND (:include_test OR NOT test)
GROUP BY z ORDER BY triggers DESC, z;

-- series (troque 'day' por 'hour' quando o período tem até 48 h)
SELECT date_trunc('day', opened_at AT TIME ZONE 'America/Sao_Paulo') AS bucket,
       count(*) AS triggers, count(*) FILTER (WHERE degraded) AS degraded_triggers
FROM incidents
WHERE device_id = :device AND opened_at >= :start AND opened_at < :end
  AND (:include_test OR NOT test)
GROUP BY bucket ORDER BY bucket;
```

`degraded_ratio = degraded_triggers / triggers`, com 4 casas; nulo quando não há disparos.

## Tempos

Uma condição vale da linha que a ativa até a próxima linha que a desfaz. Para o período,
cada trecho ativo é recortado em [`:start`, `:horizon`). Linhas repetidas com o mesmo valor
não reiniciam o trecho. O total é truncado em segundos inteiros.

```sql
-- offline_s: eventos device_offline / device_online (gerados pelo backend; não dependem de teste)
WITH marks AS (
  SELECT received_at AS at, type = 'device_offline' AS active
  FROM events
  WHERE device_id = :device AND type IN ('device_offline', 'device_online')
    AND received_at < :horizon
), spans AS (
  SELECT active, at, lead(at, 1, :horizon) OVER (ORDER BY at) AS until FROM marks
)
SELECT coalesce(floor(sum(extract(epoch FROM least(until, :horizon) - greatest(at, :start)))), 0)
FROM spans WHERE active AND until > :start;

-- degraded_s: mesma consulta sobre condition_changes
--   FROM condition_changes WHERE device_id = :device AND condition = 'degraded' AND zone IS NULL
--     AND (:include_test OR NOT test) AND at < :horizon   (active já é a coluna)
-- by_zone[].fault_s: idem com condition = 'fault' AND zone = :z
```

## De onde vêm as linhas de `condition_changes`

O firmware não gera evento quando só a degradação (`degraded`) ou a falha de uma zona
(`zones[].fault`) muda. Essas mudanças chegam apenas no retrato `state`. Ao processar um retrato
mais novo, o backend compara com o anterior e grava uma linha por virada (`active` = novo valor,
`test` = `test` do retrato, `at` = horário de recebimento). Sem retrato novo, vale o último valor,
inclusive com a central offline.
