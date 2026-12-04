# Padrões de código — backend e frontend

Firmware: [FIRMWARE_STANDARDS.md](FIRMWARE_STANDARDS.md).

## Nomenclatura (todas as linguagens)

| Item | Regra | Exemplo |
|---|---|---|
| Identificadores | Inglês | `open_incident`, `ZoneCard` |
| Valores de domínio do PDF | Preservados | `VIGIA`, `AL_DEG`, `ARMADA` |
| Textos ao usuário, docs, logs de negócio | Português | "Alarme confirmado" |
| Tópicos MQTT | `perimeter/v1/{device_id}/{tipo}` | — |
| Features / requisitos / decisões | `FT-NNN`, `RF-NN`, `D-NNN`, `P-NN` | — |

## Python (backend)

- Python 3.13, tipagem em todas as assinaturas públicas; `ruff` (config em `pyproject.toml`) sem avisos.
- `snake_case` para funções/variáveis, `PascalCase` para classes, `UPPER_CASE` para constantes.
- Um módulo de domínio por pasta em `app/modules/<domínio>/`: `models.py` (ORM), `router.py` (API),
  `service.py` (casos de uso), `rules.py` quando houver lógica pura.
- Regras de negócio em funções puras sempre que possível (testáveis sem banco).
- Modelos Pydantic de entrada com `extra="forbid"`; respostas da API com modelos explícitos (viram o OpenAPI).
- Acesso a banco somente via SQLAlchemy 2 assíncrono; uma transação por mensagem/requisição.
- Toda mudança de modelo vem com migração Alembic revisada.
- Logs com `logging` (`log = logging.getLogger(__name__)`), mensagens curtas com contexto (`uid`, `device_id`).
- Testes `pytest` em `backend/tests/`, nome `test_<comportamento>`.

## TypeScript / React (frontend)

- TypeScript `strict`; ESLint sem avisos; sem `any` (exceto em código gerado).
- Componentes `PascalCase.tsx`, hooks `useCamelCase.ts`, utilitários `camelCase.ts`.
- Um componente por arquivo; componentes de tela em `features/<tela>/`, reutilizáveis em `components/`.
- Dados do servidor só via TanStack Query (`api/queries.ts`); estado local com `useState`. Sem Redux.
- Tipos da API somente de `api/schema.d.ts` (gerado). Nunca redeclarar à mão.
- Estilos com classes Tailwind e tokens do tema; sem cores literais fora de `index.css`/tema.
- Toda tela trata carregando, erro e vazio.
- Textos em português (pt-BR); datas com `date-fns` locale `ptBR`.
