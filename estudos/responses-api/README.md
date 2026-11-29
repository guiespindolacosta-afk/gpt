# Caminho de uma requisição na Responses API

> Registro feito pelo Claude em 2026-11-29, a partir da leitura do código e da execução do workflow "Experimento Responses API" no GitHub Actions ([execução](https://github.com/guiespindolacosta-afk/gpt/actions/runs/46283291872)). Revise e acrescente suas observações na seção do fim.

Etapa 2 do [roteiro](../roteiro.md): seguir a mensagem `oi` desde a chegada no servidor até os eventos que ele devolve.

## Como repetir

- **Pelo celular:** no app ou no site do GitHub, abra **Actions > Experimento Responses API > Run workflow**, escreva a mensagem e rode. Os eventos aparecem no passo "Show the output events", e o resultado dos testes no passo "Run the endpoint tests".
- **No computador:** suba o servidor como na etapa 1 e mande a mensagem com `"stream": true`:

  ```bash
  curl -s -N -X POST localhost:8000/v1/responses -H 'content-type: application/json' -d '{"input":"oi","stream":true}'
  ```

## O caminho, em uma frase por passo

Os números de linha são de [`api_server.py`](../../gpt_oss/responses_api/api_server.py) nesta revisão.

1. **Subida do servidor** ([`serve.py`](../../gpt_oss/responses_api/serve.py)). Lê `--inference-backend`, importa o `setup_model` do backend escolhido e carrega o codificador Harmony. O backend entrega uma única função, `infer_next_token(tokens) -> próximo token`. Tudo o mais é do servidor.
2. **Entrada HTTP** (`POST /v1/responses`, linha 1136). O FastAPI valida o JSON contra `ResponsesRequest` ([`types.py`](../../gpt_oss/responses_api/types.py)). O que você não manda vem dos padrões: modelo `gpt-oss-120b`, raciocínio `low`, temperatura 0, `stream` e `store` desligados.
3. **Ferramentas** (linhas 1141–1175). Se `tools` pedir `web_search` ou `code_interpreter`, o servidor cria o navegador ou o Python. Com `oi`, nenhuma.
4. **Conversa anterior** (linhas 1177–1198). Com `previous_response_id`, junta a pergunta e a resposta guardadas antes da mensagem nova.
5. **Montagem das mensagens Harmony** (linhas 1200–1321). Primeiro a `system` (data, nível de raciocínio, ferramentas embutidas). Depois uma `developer`, só se houver `instructions` ou funções. Por fim a sua mensagem como `user`.
6. **Tokens de entrada** (linha 1325). `render_conversation_for_completion` transforma a conversa nos 68 tokens da etapa 1, terminando em `<|start|>assistant`. O servidor imprime esse prompt no terminal.
7. **Laço de geração** (`StreamResponsesEvents.run`, linha 494). Pede um token por vez ao backend e passa cada um ao `StreamableParser` do Harmony, que diz em que canal o modelo está e qual texto novo apareceu.
8. **Eventos** (linhas 556–835). Conforme o parser, o servidor emite os eventos de abertura, de pedaço de texto (delta) e de fechamento de cada item.
9. **Parada** (linhas 846–1104). Um token de parada (`<|return|>`) sem ferramenta encerra o laço. Se fosse uma chamada ao navegador ou ao Python, o servidor rodaria a ferramenta, poria o resultado nos tokens e continuaria (é a etapa 3).
10. **Resposta final** (linhas 1109–1134). `generate_response` relê todos os tokens de saída e monta o objeto completo. Ele vai no evento `response.completed`.
11. **Saída HTTP** (linhas 1346–1353). Com `stream: true`, cada evento sai na hora como Server-Sent Events (`event:` e `data:`). Sem stream, o servidor percorre os mesmos eventos e devolve só o objeto do último.

## Os eventos que saíram

Com `oi` e o `stub`, foram 41 eventos em cerca de 4 segundos (o `stub` espera 0,1 s por token):

| Ordem | Evento | Item |
| --- | --- | --- |
| 0 | `response.created` | resposta vazia, `in_progress` |
| 1 | `response.in_progress` | |
| 2 | `response.output_item.added` | `reasoning` |
| 3 | `response.content_part.added` | `reasoning_text` |
| 4–21 | `response.reasoning_text.delta` (18) | pedaços do raciocínio |
| 22 | `response.reasoning_text.done` | raciocínio inteiro |
| 23 | `response.content_part.done` | |
| 24 | `response.output_item.done` | `reasoning` |
| 25 | `response.output_item.added` | `message` |
| 26 | `response.content_part.added` | `output_text` |
| 27–36 | `response.output_text.delta` (10) | pedaços de "2 + 2 = 4. 🐔" |
| 37 | `response.output_text.done` | texto inteiro |
| 38 | `response.content_part.done` | |
| 39 | `response.output_item.done` | `message` |
| 40 | `response.completed` | resposta completa, 68 tokens de entrada e 38 de saída |

Cada item segue o mesmo padrão: abre (`added`), recebe deltas, fecha (`done`). O canal `analysis` vira o item `reasoning` e o canal `final` vira o item `message`.

## O que chamou atenção

- **O backend é só "dê o próximo token".** Montar o prompt, entender o Harmony, chamar ferramentas e emitir eventos é tudo do servidor. Por isso trocar `stub` por `ollama` ou `vllm` não muda nada no caminho, só de onde vem o token.
- **Nem todo token vira delta.** Dos 39 tokens do `stub`, 10 são de cabeçalho ou de parada (`<|channel|>`, `analysis`, `<|message|>`, `<|end|>`, `<|start|>`, `assistant`, `final`, `<|return|>`) e não têm texto. Os 29 de conteúdo deram 28 deltas; o que falta é provavelmente um pedaço do 🐔, que só vira texto junto com os outros pedaços.
- **O `output_index` está deslocado em uma posição.** O raciocínio abre com índice -1 e fecha com 0; a mensagem abre com 0 e fecha com 1. O servidor só soma 1 ao índice quando o parser volta ao estado "espera `<|start|>`", o que acontece no fim de cada mensagem, e não no começo. Na API da OpenAI, esse índice é a posição do item na lista `output` e não muda do `added` ao `done` (seria 0 para o raciocínio e 1 para a mensagem). É do código original; não mexi.
- **O `<|return|>` não conta como saída.** O `stub` tem 39 tokens, mas `usage` mostra 38: o token de parada sai do laço antes de entrar em `output_tokens`.
- **Os testes não passam pelo `stub` nem pelo `serve.py`.** [`tests/conftest.py`](../../tests/conftest.py) cria o servidor com um gerador próprio, que responde `Test response` sem raciocínio. Os 22 testes de [`test_api_endpoints.py`](../../tests/test_api_endpoints.py) passaram.

## Observações do Guilherme

- 
