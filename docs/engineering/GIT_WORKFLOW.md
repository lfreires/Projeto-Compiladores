# Fluxo Git

O repositório é a fonte de verdade do projeto. O desenvolvimento acontece em frentes paralelas
(D-012): cada frente numa **branch própria**, em sua própria pasta de trabalho (git worktree),
integrada ao `main` por pull request.

## 1. Branches

| Branch | Uso |
|---|---|
| `main` | Integração. Sempre com os checks passando. Só recebe merge revisado e aprovado. |
| `ft-NNN/<frente>` | Trabalho de uma frente de uma feature (ex.: `ft-001/ws-b-firmware`, `ft-001/ws-c-frontend`). |
| `contracts/<assunto>` | Mudança de contrato (regra R2). |

## 2. Pastas de trabalho (worktrees)

Uma pasta só pode estar numa branch por vez. Para trabalhar em duas frentes ao mesmo tempo sem
uma interferir na outra, cada frente usa uma worktree — outra pasta ligada ao mesmo repositório:

```powershell
git worktree add "..\<pasta-da-frente>" -b ft-001/ws-c-frontend main
git worktree list
git worktree remove "..\<pasta-da-frente>"   # ao terminar a frente
```

A pasta principal do repositório é a dona do ambiente Docker local e dos segredos gerados
(`infra/local/.env`, `infra/local/generated/`, `firmware/esp32/include/secrets.h`), que por serem
ignorados pelo Git não existem nas worktrees. As outras frentes usam os serviços que rodam a
partir da pasta principal (API em `localhost:8000`).

## 3. Quem altera o quê

- Cada spec de feature lista os **arquivos e módulos** de cada frente; uma frente só altera os seus.
- Arquivos compartilhados — `contracts/**`, `docs/decisions/**`, `specs/ROADMAP.md`,
  `docs/requirements/**` — só mudam com aprovação explícita.
- Cada frente atualiza a própria seção na spec da feature (status e evidências).

## 4. Ciclo de uma frente

1. Branch criada a partir do `main` atualizado.
2. Commits pequenos: `tipo(escopo): resumo` e `Refs: FT-NNN` no corpo
   (tipos: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `build`, `ci`).
3. Checks do módulo passando ([ENGINEERING_GUIDELINES.md](ENGINEERING_GUIDELINES.md#checks-por-módulo)) e evidências na spec.
4. Pull request para o `main` com resumo, critérios atendidos e evidências.
5. Revisão de código; correções na mesma branch.
6. Merge com `--no-ff` (preserva a história da frente).
7. As demais branches incorporam o `main`: `git merge main` (sem rebase em branch compartilhada).

## 5. Operações proibidas sem aprovação

`git push --force`, `git reset --hard`, `git clean -fdx`, rebase de branch alheia, apagar branch
ou worktree alheia, merge em `main`, commit de arquivo de segredo.

## 6. Remoto

`origin`: repositório público no GitHub. `main` protegida e CI rodando os checks (FT-010).
