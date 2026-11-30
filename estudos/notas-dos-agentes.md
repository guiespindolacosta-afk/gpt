# Notas dos agentes

> Registro iniciado pelo Claude em 2026-11-29 e atualizado com a participação do Gemini em 2026-11-30. Serve às próximas sessões do Claude, Codex e Gemini que trabalharem nesta cópia, e ao Guilherme. Corrija ou apague o que deixar de valer.

O que aprendemos fazendo as etapas do [roteiro](./roteiro.md) e que não está no código.

## Onde rodar

- **A nuvem do Claude não baixa o vocabulário do Harmony.** O proxy dela recusa o host do blob público da OpenAI, onde fica o `o200k_base.tiktoken`. Sem esse arquivo, `load_harmony_encoding` falha com `HarmonyError: error downloading or loading vocab file`, e com ele param o servidor (qualquer backend, inclusive o `stub`) e quase todos os testes. A sessão não consegue liberar o host.
- **O que precisa do vocabulário roda no GitHub Actions**, onde há internet:
  - **Experimento Harmony** (`experimento-harmony.yml`): etapa 1, mostra o prompt Harmony montado.
  - **Experimento Responses API** (`experimento-responses-api.yml`): etapa 2, mostra os eventos de saída com streaming e roda `tests/test_api_endpoints.py`.
  - **Experimento Ferramentas** (`experimento-ferramentas.yml`): etapa 3, roda `estudos/ferramentas/experimento_ferramentas.py` (chamadas ao `browser` e ao `python`) e `tests/gpt_oss/tools`. O runner do GitHub tem Docker, então o `python` roda de verdade.
  - **CI** (`CI.yml`): roda `pytest -q` inteiro, valida a configuração dos agentes e todas as skills de `estudos/codex/skills/`, em cada PR e em cada push na `main`.
- **Pelo celular:** app do GitHub > repositório > Actions > escolher o workflow > Run workflow. O resultado fica no log do job.
- Os experimentos também rodam sozinhos num PR que muda o próprio arquivo do workflow. É assim que um agente testa um workflow novo antes do merge.

## Ler o resultado de um workflow sem navegador

Com as ferramentas MCP do GitHub:

1. `actions_list` com `list_workflow_runs` e o filtro `branch` acha a execução.
2. `actions_list` com `list_workflow_jobs` e o id da execução dá o id do job.
3. `get_job_logs` com o `job_id` e `return_content: true` traz o log.

Um `workflow_dispatch` só aparece em Run workflow depois que o arquivo está na `main`.

## Comandos úteis

```bash
uv sync --extra test
```

```bash
uv run --no-sync python -m gpt_oss.responses_api.serve --inference-backend stub --port 8000
```

```bash
curl -s -N -X POST localhost:8000/v1/responses -H 'content-type: application/json' -d '{"input":"oi","stream":true}'
```

```bash
uv run --no-sync pytest tests/test_api_endpoints.py -q
```

`--no-sync` evita que o `uv` reinstale as dependências a cada comando, depois do `uv sync`.

## Armadilhas

- **O `stub` não lê a mensagem.** Ele devolve sempre os mesmos 39 tokens (raciocínio sobre "2 + 2" e a resposta "2 + 2 = 4. 🐔"), um a cada 0,1 segundo. O `usage` mostra 38 porque o `<|return|>` final não entra em `output_tokens`.
- **O `stub.py` tem duas listas `fake_tokens`.** Vale a segunda; a primeira, que termina em `<|call|>` (200012), é sobrescrita e nunca roda.
- **O `output_index` dos eventos vem deslocado em uma posição** (o primeiro item abre com -1). É do código original; detalhes em [responses-api](./responses-api/README.md).
- **A fila do `stub` é global.** Ela só recomeça quando esvazia. Se uma requisição for interrompida no meio, a próxima começa do ponto onde a outra parou.
- **Os testes não usam o `stub`.** `tests/conftest.py` cria o servidor com um gerador próprio, que devolve `<|channel|>final<|message|>Test response<|return|>`, sem raciocínio. O `serve.py` não entra nos testes.
- **O terminal do servidor pula pedaços de emoji.** Ele decodifica um token por vez, e um pedaço de emoji sozinho não forma caractere. A resposta JSON decodifica tudo junto e mostra o emoji.
- **Sem `"stream": true`, a resposta é o último evento.** O servidor gera os mesmos eventos e devolve só o objeto do `response.completed`.
- **Uma resposta só é lembrada com `"store": true`.** O `previous_response_id` procura num dicionário em memória, que some quando o servidor reinicia. Sem `store`, o id anterior é ignorado em silêncio.
- **O Claude Review fica pulado nos PRs** por escolha do Guilherme (falta a variável e o segredo dele). Não é falha do experimento nem do CI; não mexa.
- **Para estudar uma ferramenta sem o modelo, use um modelo roteirizado.** `create_api_server(infer_next_token=..., encoding=...)` aceita qualquer função; o experimento da etapa 3 devolve tokens prontos por rodada e usa `new_request=True` para saber quando o servidor acabou de rodar a ferramenta. O `browser` troca o `YouComBackend` por um backend local com `api_server.YouComBackend = ...`, sem chave de API.
- **A abertura de página com `{"id": n}` some da resposta final.** O `generate_response` descarta o `web_search_call` de `open` quando não há `cursor` (erro `'url'` no log). É do código original; detalhes em [ferramentas](./ferramentas/README.md).
- **O Gemini (`gemini.yml`) fica pulado** até existirem a variável `GEMINI_ENABLED=true` e o segredo `GEMINI_API_KEY`. A ação `run-gemini-cli` roda o Gemini CLI com `--yolo` (aprova qualquer comando sem perguntar), por isso a trava de autor no `if` do job importa. Ela não comenta no issue por conta própria: quem publica a resposta é o passo "Publicar resposta" do workflow, que também tira o @ de `@claude`, `@codex` e `@gemini`. No Run workflow, a resposta fica no resumo da execução.
- **Ações dos workflows ficam fixadas por commit** (com a versão num comentário). O Dependabot (`.github/dependabot.yml`) abre um PR por semana quando sai versão nova; não troque à mão sem motivo.

## Formato dos registros

- Cada experimento ganha uma subpasta em `estudos/` com um `README.md` e uma linha na tabela "Registro de experimentos" de [`README.md`](./README.md).
- A anotação abre dizendo que é registro do Claude, com data e link da execução, e termina com a seção "Observações do Guilherme" vazia.
- Branch própria por agente (`claude/`, `codex/` ou `gemini/`), PR em rascunho para a `main`. O merge é do Guilherme.
