# Estatísticas — de onde vem cada número (FT-005)

Critério-chave da FT-005: todo número de `GET /api/stats` é reproduzível por uma consulta SQL.
O backend calcula em Python (`app/modules/stats/service.py`, função `calcular_estatisticas`).
As consultas abaixo dão o mesmo resultado direto no PostgreSQL, para todos os filtros. O teste
`backend/tests/integration/test_stats_sql.py` **executa os blocos deste arquivo** (identificados
pela linha `-- name:`) e compara com a API em vários cenários: se a regra mudar, este documento
precisa mudar junto.

Parâmetros: `:device`, `:zone` (1–4 ou nulo), `:start`, `:end`, `:include_test`,
`:horizon = least(:end, now())` (tempo futuro não conta), `:bucket` (`'hour'` se `:end - :start`
≤ 48 h, senão `'day'`) e, no tempo em falha, `:z` (a zona).

## Disparos (D-023: disparo = incidente)

```sql
-- name: totals
SELECT count(*) AS triggers,
       count(*) FILTER (WHERE degraded) AS degraded_triggers
FROM incidents
WHERE device_id = :device
  AND opened_at >= CAST(:start AS timestamptz) AND opened_at < CAST(:end AS timestamptz)
  AND (:include_test OR NOT test)
  AND (CAST(:zone AS integer) IS NULL OR CAST(:zone AS integer) = ANY(zones))
```

`degraded_ratio = degraded_triggers / triggers`, com 4 casas; nulo quando não há disparos.

```sql
-- name: hidden_test_triggers
SELECT CASE WHEN :include_test THEN 0 ELSE count(*) END AS hidden_test_triggers
FROM incidents
WHERE device_id = :device AND test
  AND opened_at >= CAST(:start AS timestamptz) AND opened_at < CAST(:end AS timestamptz)
  AND (CAST(:zone AS integer) IS NULL OR CAST(:zone AS integer) = ANY(zones))
```

Por zona: as quatro zonas (ou só a filtrada), inclusive as zeradas. `top_zones` são as linhas com
`triggers > 0`, ordenadas por `triggers` decrescente e, no empate, pela zona.

```sql
-- name: by_zone
SELECT z AS zone,
       count(i.id) AS triggers,
       count(i.id) FILTER (WHERE i.degraded) AS degraded_triggers
FROM unnest(ARRAY[1, 2, 3, 4]) AS z
LEFT JOIN incidents i
  ON z = ANY(i.zones) AND i.device_id = :device
 AND i.opened_at >= CAST(:start AS timestamptz) AND i.opened_at < CAST(:end AS timestamptz)
 AND (:include_test OR NOT i.test)
WHERE CAST(:zone AS integer) IS NULL OR z = CAST(:zone AS integer)
GROUP BY z
ORDER BY z
```

Série: todos os intervalos que começam antes de `:end`, a partir do início da hora/dia (no fuso de
São Paulo, D-025) que contém `:start`, inclusive os zerados.

```sql
-- name: series
WITH buckets AS (
  SELECT generate_series(
           date_trunc(CAST(:bucket AS text),
                      CAST(:start AS timestamptz) AT TIME ZONE 'America/Sao_Paulo'),
           (CAST(:end AS timestamptz) AT TIME ZONE 'America/Sao_Paulo') - interval '1 microsecond',
           CAST('1 ' || CAST(:bucket AS text) AS interval)) AS bucket
)
SELECT b.bucket,
       count(i.id) AS triggers,
       count(i.id) FILTER (WHERE i.degraded) AS degraded_triggers
FROM buckets b
LEFT JOIN incidents i
  ON date_trunc(CAST(:bucket AS text), i.opened_at AT TIME ZONE 'America/Sao_Paulo') = b.bucket
 AND i.device_id = :device
 AND i.opened_at >= CAST(:start AS timestamptz) AND i.opened_at < CAST(:end AS timestamptz)
 AND (:include_test OR NOT i.test)
 AND (CAST(:zone AS integer) IS NULL OR CAST(:zone AS integer) = ANY(i.zones))
GROUP BY b.bucket
ORDER BY b.bucket
```

`bucket` sai como horário local de São Paulo (sem fuso); a API devolve o mesmo instante com `-03:00`.

## Tempos

Cada linha (evento ou virada) vale até a linha seguinte; o último trecho vai até `:horizon`.
Os trechos ativos são recortados em [`:start`, `:horizon`) e somados; o total é truncado em segundos.

```sql
-- name: offline_s
WITH marks AS (
  SELECT id, received_at AS at, type = 'device_offline' AS active
  FROM events
  WHERE device_id = :device AND type IN ('device_offline', 'device_online')
    AND received_at < CAST(:horizon AS timestamptz)
), spans AS (
  SELECT active, at,
         lead(at, 1, CAST(:horizon AS timestamptz)) OVER (ORDER BY at, id) AS until
  FROM marks
)
SELECT coalesce(floor(sum(extract(epoch FROM
         least(until, CAST(:horizon AS timestamptz)) - greatest(at, CAST(:start AS timestamptz))))),
       0) AS offline_s
FROM spans
WHERE active AND until > CAST(:start AS timestamptz)
```

Degradação e falha vêm de `condition_changes` (ver abaixo). Sem testes (D-024), um trecho que veio
de retrato de teste conta como **inativo**; as linhas de teste não são descartadas, porque são elas
que marcam onde um trecho real termina ou recomeça.

```sql
-- name: degraded_s
WITH marks AS (
  SELECT id, at, active AND (:include_test OR NOT test) AS active
  FROM condition_changes
  WHERE device_id = :device AND condition = 'degraded' AND zone IS NULL
    AND at < CAST(:horizon AS timestamptz)
), spans AS (
  SELECT active, at,
         lead(at, 1, CAST(:horizon AS timestamptz)) OVER (ORDER BY at, id) AS until
  FROM marks
)
SELECT coalesce(floor(sum(extract(epoch FROM
         least(until, CAST(:horizon AS timestamptz)) - greatest(at, CAST(:start AS timestamptz))))),
       0) AS degraded_s
FROM spans
WHERE active AND until > CAST(:start AS timestamptz)
```

```sql
-- name: fault_s
WITH marks AS (
  SELECT id, at, active AND (:include_test OR NOT test) AS active
  FROM condition_changes
  WHERE device_id = :device AND condition = 'fault' AND zone = CAST(:z AS integer)
    AND at < CAST(:horizon AS timestamptz)
), spans AS (
  SELECT active, at,
         lead(at, 1, CAST(:horizon AS timestamptz)) OVER (ORDER BY at, id) AS until
  FROM marks
)
SELECT coalesce(floor(sum(extract(epoch FROM
         least(until, CAST(:horizon AS timestamptz)) - greatest(at, CAST(:start AS timestamptz))))),
       0) AS fault_s
FROM spans
WHERE active AND until > CAST(:start AS timestamptz)
```

## De onde vêm as linhas de `condition_changes`

O firmware não gera evento quando só a degradação (`degraded`) ou a falha de uma zona
(`zones[].fault`) muda; essas mudanças chegam apenas no retrato `state`. Ao processar um retrato
mais novo, o backend compara com o anterior e grava uma linha (`active`, `test` do retrato,
`at` = recebimento) quando:

- a condição liga ou desliga; ou
- a condição continua ativa, mas o retrato trocou entre teste e real (sem essa linha, a conta sem
  testes não saberia onde o trecho real termina).

Sem retrato novo, vale o último valor, inclusive com a central offline. Na atualização para a
migração `0004`, cada condição já ativa ganha uma linha inicial no horário do último retrato que a
confirmou (`devices.state_received_at`, `zone_status.updated_at`); antes disso, o sistema não
guardava o histórico dessas flags, então nada é inventado para trás.
