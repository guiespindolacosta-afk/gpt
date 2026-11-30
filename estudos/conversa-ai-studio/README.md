# Conversa com o AI Studio: agente de revisão integrado ao GitHub

> Registro feito pelo Claude em 2026-11-30 e atualizado no mesmo dia com o fim da conversa, a partir da conversa que o Guilherme teve com o Google AI Studio e colou numa sessão do Claude Code. O código proposto **não** foi adicionado ao repositório; abaixo está o motivo e o que precisaria mudar.

## O que foi pedido e o que o AI Studio entregou

1. **"Revisar meu código e corrigir"**: o AI Studio só conseguiu abrir a página inicial do repositório e pediu arquivos ou diffs. Apontou um `import os` duplicado no exemplo "Offline Serve Code" do `README.md`. Esse trecho vem do `openai/gpt-oss` e fica como está, para não atrapalhar a sincronização com o original (o segundo import não quebra nada).
2. **"Gere um agente"**: propôs `.agents/revisor-codigo.md` (papel, checklist e formato da resposta) e `review_agent.py`, um laço de *tool calling* só com a biblioteca padrão, que fala com qualquer `/v1/chat/completions` (vLLM, Ollama, OpenAI). Ferramentas: `list_files`, `read_file`, `search_text`, `apply_edit` (dry-run por padrão) e `run_tests` (lista de comandos permitidos).
3. **"Integre com meu GitHub"**: acrescentou um cliente da API REST (ler issues e PRs, comentar, abrir PR), as opções `--pr`, `--issue`, `--post-comment` e `--open-pr`, e o workflow `code-review-agent.yml` (revisão em PR e execução manual).
4. **"Continue"**: acrescentou `agent-chatops.yml` (comentários `/review` e `/fix`) e `tests/test_review_agent.py`.
5. **"Gere nossa conversa lá"**: o AI Studio não tem acesso de escrita e sugeriu commitar um resumo e dar `git push origin main`. Este arquivo é esse registro, feito por branch e PR, como pede o `AGENTS.md`.

## Continuação: "conclua" e "gere tudo em um arquivo"

Depois do registro acima, a conversa seguiu com mais dois pedidos:

- **"Conclua"**: o AI Studio resumiu os seis arquivos e repetiu o passo a passo, de novo terminando em `git push origin main`.
- **"Gere tudo em um arquivo"**: entregou `setup_agente.py`, que grava os seis arquivos na raiz do repositório e roda os testes com `python -m unittest`. Trouxe duas mudanças em `run_tests`: tira `OPENAI_API_KEY`, `GITHUB_TOKEN` e `GH_TOKEN` do ambiente dos testes, e bloqueia `-c`, `-o`, `--override-ini`, `--basetemp`, `--confcutdir`, argumentos que começam com `/` e argumentos com `..` como parte do caminho.

As mudanças ajudam, mas não resolvem o item 1 da revisão abaixo:

- **O `conftest.py` continua rodando.** Com `--apply`, o modelo pode editá-lo e executar qualquer código; tirar as variáveis de ambiente não impede isso.
- **O token continua alcançável no Actions.** O `actions/checkout` grava o `GITHUB_TOKEN` em `.git/config` (padrão `persist-credentials: true`), e os workflows propostos não desligam isso. O código dos testes lê esse arquivo sem precisar da variável de ambiente.
- **A lista de bloqueio tem furos.** `-p <módulo>` (carrega plugin) não está na lista, e `--rootdir=../fora` passa, porque `Path("--rootdir=../fora").parts` não tem `..` como parte isolada (conferido nesta sessão). `ruff check --fix` continua gravando arquivos em dry-run.
- **O `setup_agente.py` deixaria o CI vermelho.** Ele coloca `tests/test_review_agent.py` na pasta `tests/`, e o `CI.yml` roda `pytest -q` no repositório inteiro. Com `pytest`, o `from review_agent import ...` falha (item 6), e a falha de coleta derruba a execução. O instalador não percebe porque testa com `python -m unittest`, que põe a raiz no `sys.path`.
- **O instalador sobrescreve sem perguntar.** `write_text` grava por cima de qualquer arquivo com o mesmo caminho.

Os demais itens da revisão continuam iguais.

## O que o repositório já tem para a mesma função

| Proposta do AI Studio | Equivalente que já existe |
| --- | --- |
| `.agents/revisor-codigo.md` | Subagente `.claude/agents/revisor.md`, com trava somente leitura testada no CI |
| `review_agent.py` com dry-run e correção | `estudos/antigravity-revisao/` (revisão somente leitura e correção em sandbox, com testes) |
| `code-review-agent.yml` (revisão em PR) | `claude-review.yml` |
| Execução manual com correção e PR | `agente-revisao-correcao.yml` (modos `somente-revisao`, `revisar-e-corrigir`, `testes`) |
| `agent-chatops.yml` (`/review`, `/fix`) | `claude.yml` (`@claude`) e `gemini.yml` |

Em 2026-11-30, `claude-review.yml` e `claude.yml` ficam pulados nos PRs porque falta a credencial do Claude no Actions (o pedido `@claude revise` no PR #68 também foi pulado). Equivalente aqui quer dizer "já configurado", não "já rodando".

Adicionar o `review_agent.py` criaria um terceiro agente de revisão com as mesmas funções. A única novidade real é falar com um modelo **local** compatível com a API da OpenAI, o que o agente do Antigravity já cobre com `--backend openai_local`.

## Revisão do código proposto

Problemas concretos, do mais grave para o menos grave. Valem se alguém quiser reaproveitar o código.

1. **A lista de comandos permitidos não isola nada.** `run_tests` aceita `pytest` com quaisquer argumentos, e o `pytest` executa `conftest.py` e plugins do repositório. Com `--apply`, o modelo pode editar um `conftest.py` e rodar código arbitrário. No Actions, esse código roda com `GITHUB_TOKEN` (com `contents: write`) e `OPENAI_API_KEY` no ambiente. Some-se a isso que o texto de issues e PRs entra no prompt: uma issue maliciosa pode orientar o modelo a fazer exatamente isso. O agente do Antigravity usa sandbox justamente por isso.
2. **`ruff check --fix` escapa do dry-run.** O prefixo `ruff check` permite `--fix`, que grava arquivos mesmo sem `--apply`.
3. **O dry-run engana o modelo.** Em dry-run, `apply_edit` devolve o diff mas não grava. A edição seguinte no mesmo arquivo é calculada sobre o original, e `run_tests` testa o código antigo; o relatório final pode dizer que a correção passou nos testes sem que ela exista.
4. **`/fix` num PR corrige a `main`, não o PR.** O `agent-chatops.yml` roda em `issue_comment`, que faz checkout da branch padrão. O agente lê o diff do PR pela API, mas edita e testa os arquivos da `main`, e abre um PR novo a partir dela. No `/review` de um PR, `read_file` também mostra a `main`, não o código revisado.
5. **`git add -A` no `--open-pr`.** Commita tudo o que estiver na árvore de trabalho, inclusive arquivos soltos que não têm relação com a correção.
6. **O teste sugerido não é coletado.** `pytest -v tests/test_review_agent.py` falha com `ModuleNotFoundError: review_agent`: o `pytest` põe `tests/` no `sys.path`, não a raiz. Só funciona com `python -m pytest`. Conferido nesta sessão com um arquivo mínimo.
7. **Fora do padrão do repositório.** As actions estão sem SHA fixado (aqui todas são fixadas), `pip install pytest ruff || true` esconde falha de instalação, o Python é 3.11 (o `pyproject.toml` pede `>=3.12`) e a instrução final manda dar `git push origin main`, o que o `AGENTS.md` proíbe.
8. **Menor:** ao bater o limite de passos, `run_agent` lança exceção e o trabalho feito até ali se perde, sem relatório.

## Se quiser seguir com um agente para modelo local

O caminho mais curto é usar o que já existe:

```bash
python estudos/antigravity-revisao/agente_revisao.py --workspace . --somente-revisao --backend openai_local --model gpt-oss:20b --base-url http://localhost:11434/v1
```

Se um agente próprio, só com a biblioteca padrão, ainda fizer sentido como estudo, ele deveria começar somente leitura (sem `apply_edit` nem `run_tests`) e ganhar escrita apenas dentro de um sandbox, nunca no runner com segredos.
