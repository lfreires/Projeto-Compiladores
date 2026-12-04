# Definition of Done

Uma frente de feature só vai para `IN_REVIEW` quando todos os itens aplicáveis estão marcados.
A feature só vira `DONE` depois de `VALIDATED` (critérios de aceitação demonstrados) e merge em `main`.

## Código
- [ ] Implementa somente o escopo da frente; nenhum arquivo fora da lista da spec foi alterado.
- [ ] Segue [CODING_STANDARDS](CODING_STANDARDS.md) / [FIRMWARE_STANDARDS](FIRMWARE_STANDARDS.md).
- [ ] Sem números mágicos, sem segredos, sem código morto ou comentado.
- [ ] Contratos respeitados (validação pelo schema; tipos gerados quando aplicável).

## Testes
- [ ] Checks do módulo passam ([tabela](ENGINEERING_GUIDELINES.md#checks-por-módulo)), com o comando e o resultado registrados.
- [ ] Testes novos cobrem as regras introduzidas (caminho feliz e pelo menos um caso de erro).
- [ ] Testes que exigem hardware ou ambiente foram **executados** ou estão explicitamente marcados como pendentes.

## Documentação
- [ ] Spec da feature atualizada: status, evidências, desvios.
- [ ] Documento de arquitetura do módulo atualizado se o design mudou.
- [ ] Nova decisão? Registrada em `DECISIONS.md` (pendente até aprovação).

## Revisão
- [ ] Revisão de código concluída e apontamentos resolvidos ou justificados.
- [ ] `git status` limpo de arquivos de segredo.
