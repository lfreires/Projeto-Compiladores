# Integração contínua

O workflow [CI](../../.github/workflows/ci.yml) executa quatro jobs independentes em Ubuntu 24.04 a cada push, em qualquer branch, e a cada pull request com destino a `main`. Uma execução mais recente cancela a anterior da mesma referência. Os quatro checks devem passar para a alteração ser aprovada.

| Job | Verifica | Ambiente |
|---|---|---|
| `backend` | Ruff no backend e nas ferramentas; testes unitários, de contrato MQTT/API e de integração | Python 3.13, uv 0.11.8 e PostgreSQL 17 descartável |
| `frontend` | Instalação pelo lockfile; tipos OpenAPI sem diferença; formatação, ESLint, Vitest e build | Node 22; pnpm obtido de `frontend/package.json` |
| `firmware` | Compilação debug/release, testes nativos e cppcheck | Python 3.12, PlatformIO 6.1.18, configuração de exemplo |
| `secrets` | Gitleaks sobre todo o histórico disponível, incluindo branches e tags | Gitleaks 8.24.2; checkout com `fetch-depth: 0` |

Os caches guardam dependências de uv, o store do pnpm e `~/.platformio`. O workflow tem somente permissão de leitura do conteúdo, não publica artefatos nem imagens e não faz deploy. Não exige segredos cadastrados no GitHub: a senha do PostgreSQL é exclusiva do serviço de teste; o firmware usa `secrets.example.h`. Gitleaks é executado pela CLI em contêiner, com saída redigida e sem licença de action adicional.

## Reproduzir os checks

Execute a partir de um checkout limpo. Use um banco exclusivo de teste: a suíte de integração recria suas tabelas. Nunca aponte `TEST_DATABASE_URL` para o banco de desenvolvimento ou produção.

### Backend

Na raiz, inicie um PostgreSQL 17 isolado na porta local 55432:

```powershell
docker run --rm --detach --name ft010-postgres --publish 127.0.0.1:55432:5432 --env POSTGRES_PASSWORD=ci-only postgres:17-alpine
docker exec ft010-postgres pg_isready -U postgres -d postgres
```

Quando `pg_isready` indicar que o serviço aceita conexões, execute em `backend/`:

```powershell
$env:UV_LOCKED = 'true'
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://postgres:ci-only@127.0.0.1:55432/perimeter_test'
uv sync --locked
uv run ruff check . ../tools
uv run pytest
```

O usuário do banco precisa poder criar `perimeter_test`, se ele ainda não existir. Sem a variável, os testes de integração são ignorados e a execução não equivale ao job. Ao terminar, remova o serviço descartável com `docker stop ft010-postgres`.

### Frontend

Em `frontend/`, com Node 22 e a versão de pnpm declarada no projeto:

```powershell
pnpm install --frozen-lockfile
pnpm gen:api
git diff --exit-code -- src/api/schema.d.ts
pnpm lint
pnpm test
pnpm build
```

Uma diferença no schema é falha: ele deve ser atualizado na frente responsável pelo contrato, com a revisão correspondente.

Coordene mudanças em `contracts/api/openapi.json` com a frente do painel: o contrato atualizado deve entrar junto com `frontend/src/api/schema.d.ts` regenerado por `pnpm gen:api`, no mesmo merge de integração. Na FT-002, a WS-A introduz a API v0.2 de comandos e a WS-C precisa entregar essa regeneração antes da integração. Mesclar somente o OpenAPI deixa o job `frontend` falhando até a atualização dos tipos; essa falha não deve ser contornada nem o check afrouxado.

### Firmware

Em um checkout de teste, sem credenciais reais, execute em `firmware/esp32/`:

```powershell
python -m pip install platformio==6.1.18
Copy-Item include/secrets.example.h include/secrets.h
pio run -e debug -e release
pio test -e native
pio check -e debug --fail-on-defect high --fail-on-defect medium --fail-on-defect low
```

No Windows sem compilador C++ nativo, execute os testes nativos pelo script existente `tools/test_firmware_native.ps1`, a partir da raiz. No Linux do CI, `pio test -e native` executa diretamente. Não sobrescreva um `secrets.h` real para reproduzir o job: use outro checkout. `--fail-on-defect` faz a análise estática retornar falha quando houver achados; as regras e supressões do projeto permanecem em `platformio.ini`.

### Segredos e sintaxe

Em Bash, na raiz de um clone com histórico completo:

```bash
docker run --rm \
  -e GIT_CONFIG_COUNT=1 \
  -e GIT_CONFIG_KEY_0=safe.directory \
  -e GIT_CONFIG_VALUE_0=/repo \
  -v "$PWD:/repo:ro" \
  ghcr.io/gitleaks/gitleaks:v8.24.2 \
  git --redact --no-banner --log-opts="--all" /repo

docker run --rm -v "$PWD:/repo:ro" -w /repo \
  rhysd/actionlint:1.7.7 .github/workflows/ci.yml
```

Um git worktree tem um arquivo `.git` que aponta para o repositório original. Para validar em contêiner, use um clone independente com diretório `.git` próprio; assim o histórico está disponível dentro da montagem. Não exclua achados nem adicione exceções apenas para obter aprovação. Se houver segredo real, interrompa a publicação e providencie sua revogação e o tratamento do histórico.

## Duração e cota

Medição em 04/12/2026, em clone independente e limpo, com contêineres Linux no Docker Desktop/Windows e os quatro jobs em paralelo. Os tempos incluem a instalação das ferramentas e dependências sem cache, mas excluem checkout, download das imagens e preparação do serviço PostgreSQL. Não medem as actions de preparação nem substituem as durações dos runners Ubuntu do GitHub.

| Job | Tempo local | Resultado |
|---|---|---|
| `backend` | Aproximadamente 1 min 49 s | Ruff aprovado; 44 testes passaram, incluindo integração com PostgreSQL 17 |
| `frontend` | Aproximadamente 5 min 19 s | Lockfile, geração sem diferença, lint, 60 testes e build aprovados |
| `firmware` | Aproximadamente 6 min 20 s | Debug/release compilados, 21 testes nativos aprovados e cppcheck sem defeitos |
| `secrets` | Aproximadamente 21 s | Histórico sem achados; controle negativo separado retornou 1 para um segredo sintético |

Consulta em 04/12/2026: a [documentação oficial de cobrança](https://docs.github.com/en/billing/concepts/product-billing/github-actions#included-compute-usage-and-storage) informa crédito mensal de computação de US$ 12 no GitHub Free, compartilhado com outros usos elegíveis. Isso equivale aproximadamente a 2.000 minutos a US$ 0,006/minuto no runner Linux padrão; não é uma reserva exclusiva deste repositório. Há 500 MB para artefatos e 10 GB de cache por repositório. Este workflow não envia artefatos.

Some os tempos dos quatro jobs: o paralelismo reduz a espera, mas todos consomem cota. Um push em uma branch com pull request aberto pode gerar duas execuções. Após o primeiro push autorizado, registre as durações reais, estime a frequência mensal e confira o saldo e o orçamento da conta em **Settings → Billing & licensing** antes de permitir consumo excedente. Os limites de tempo dos jobs e o cancelamento de execuções antigas limitam trabalho desnecessário.

A soma local foi aproximadamente 13 min 49 s. Como referência inicial, 14 minutos de Linux custam cerca de US$ 0,084 por execução; 100 execuções representariam aproximadamente 1.400 minutos ou US$ 8,40. A cota equivalente de 2.000 minutos cobriria cerca de 142 execuções nesse ritmo, se estivesse inteiramente disponível. Essa estimativa exclui diferenças de preparação e cobrança dos runners; a frequência de pushes e pull requests e o saldo real da conta ainda precisam ser conferidos pelo proprietário.

## Proteção do main e primeira execução

Após a primeira execução registrar os nomes dos checks, o proprietário deve configurar manualmente uma regra para `main` em **Settings → Rules → Rulesets** (ou **Branches → Branch protection rules**, conforme o plano): exigir pull request e os checks `backend`, `frontend`, `firmware` e `secrets`. Disponibilidade de proteção em repositório privado depende do plano; confira a [documentação de branches protegidas](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Se o plano não oferecer a regra, isso permanece pendente; o workflow por si só não bloqueia merges.

Depois do push autorizado, confirme os quatro jobs na aba **Actions**. Em uma branch descartável, nunca mesclada, valide também que um commit contendo somente um segredo sintético faz `secrets` falhar. Essa prova no GitHub e a atualização do selo dependem da primeira publicação; testes locais não demonstram execução hospedada.
