# Diretrizes de engenharia

## Regras do projeto

| ID | Regra |
|---|---|
| R1 | **A Basys 3 é a autoridade do estado do alarme.** A ESP32 não implementa MEFs, correlação de sensores nem regras de detecção; no modo debug apenas injeta retratos prontos. |
| R2 | **Contratos primeiro.** Nada em `contracts/` muda sem revisão e aprovação explícitas. Código que diverge do contrato está errado, não o contrato. |
| R3 | **Nenhum segredo versionado.** Senhas, chaves, certificados, `.env` e `secrets.h` são gerados localmente por `tools/dev_setup.py` e ignorados pelo Git. |
| R4 | **Nada de infraestrutura faturável, deploy, merge em `main` ou operação destrutiva no Git sem aprovação.** |
| R5 | **Nenhum teste é declarado aprovado sem ter sido executado.** Registra-se comando, data e resultado. |

## Checks por módulo

| Módulo | Comando |
|---|---|
| Backend | `cd backend; uv run ruff check .; uv run pytest` |
| Frontend | `cd frontend; pnpm lint; pnpm test; pnpm build` |
| Firmware | `cd firmware/esp32; pio run -e debug -e release; pio check -e debug` + testes `native` (`tools/test_firmware_native.ps1` no Windows) |
| Contratos | `cd backend; uv run pytest tests/test_contract_examples.py tests/test_api_examples.py` |

## Princípios

| Princípio | Na prática neste projeto |
|---|---|
| Simplicidade (KISS) | Monólito modular, um broker, um banco. Sem microsserviços, Kafka ou Kubernetes. |
| YAGNI | Implementar só o que uma feature `READY` pede. Nada de "já deixar pronto para depois". |
| Contratos explícitos | Toda fronteira (FPGA↔ESP, ESP↔nuvem, backend↔painel) tem contrato versionado em `contracts/`. |
| Fonte única de verdade | Cada informação vive em um lugar; os demais documentos apontam para ele. |
| Segurança desde o início | TLS, ACL, validação estrita e segredos fora do Git desde a FT-001. |
| Observabilidade | Logs `evento chave=valor`, `/api/health`, `diag` do gateway, histórico de online/offline. |
| Testabilidade | Lógica em funções puras testadas sem hardware nem rede; stack local completa via Docker. |
| Explicabilidade | O autor precisa explicar e modificar qualquer trecho na arguição (RNF-07). |

## Regras de projeto

1. **Determinismo fica no FPGA.** Software nunca reimplementa regras de alarme.
2. **Desejado ≠ confirmado.** Qualquer estado exibido vem da central; pedidos são pendências.
3. **Falhar visível, não silencioso.** Erro de envio, mensagem inválida ou dado velho aparecem em log, métrica ou tela.
4. **Configuração centralizada.** Constantes do firmware em `app_config.h`; backend em variáveis de ambiente; rótulos do painel em `lib/domain.ts`.
5. **Dependências mínimas.** Toda biblioteca nova é justificada no PR/handoff.
6. **Comentários explicam o porquê** (restrição, decisão, armadilha), nunca o óbvio.

## Anti-padrões proibidos

- `main.c`/`main.cpp`/`App.tsx` concentrando lógica.
- Números mágicos (tempos, pinos, tamanhos) fora da configuração.
- Capturar exceção e ignorar sem registrar.
- Duplicar tipos do contrato à mão quando há geração (tipos do front vêm do OpenAPI).
- Alterar contrato para "facilitar" a implementação sem coordenação.

Padrões por linguagem: [CODING_STANDARDS.md](CODING_STANDARDS.md) · [FIRMWARE_STANDARDS.md](FIRMWARE_STANDARDS.md).
