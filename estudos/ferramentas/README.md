# Ferramentas `browser` e `python`

> Registro feito pelo Claude em 2026-11-29, a partir da leitura do código e da execução do workflow "Experimento Ferramentas" no GitHub Actions ([execução](https://github.com/guiespindolacosta-afk/gpt/actions/runs/46291470620)). Revise e acrescente suas observações na seção do fim.

Etapa 3 do [roteiro](../roteiro.md): como o modelo chama uma ferramenta e como o resultado volta para a conversa.

## Como repetir

- **Pelo celular:** no app ou no site do GitHub, abra **Actions > Experimento Ferramentas > Run workflow**. Tudo sai no passo "Run the tool experiment", e os testes no passo "Run the tool tests".
- **No computador, com Docker:**

  ```bash
  uv run --no-sync python estudos/ferramentas/experimento_ferramentas.py
  ```

## Como o experimento funciona

O `stub` não chama ferramentas (sempre responde "2 + 2 = 4"). Por isso o [script](./experimento_ferramentas.py) sobe a Responses API no próprio processo com um **modelo roteirizado**: uma função `infer_next_token` que devolve tokens prontos, uma rodada por vez. Cada rodada pede uma ferramenta, e a seguinte começa depois que o servidor põe o resultado nos tokens.

- **`browser`:** um backend local, com uma página de busca e uma página fixas, no lugar do You.com. Não precisa de chave de API.
- **`python`:** o backend `docker`, que é o padrão do `PythonTool`. Roda de verdade num contêiner `python:3.11`.

## A ida e a volta, com o `python`

Pergunta: "Quanto é a soma de 1 a 10?", com `"tools": [{"type": "code_interpreter"}]`.

1. **A ferramenta aparece no prompt.** A mensagem `system` ganha uma seção `# Tools` > `## python` com a descrição da ferramenta, e o servidor acrescenta uma mensagem `developer` (vazia, porque não há `instructions`).
2. **O modelo chama a ferramenta pelo cabeçalho.** Ele escreve:

   ```
   <|channel|>analysis to=python code<|message|>print(sum(range(1, 11)))<|call|>
   ```

   O destinatário vai em `to=python`, o conteúdo é o código, e a mensagem fecha com `<|call|>` (200012) em vez de `<|end|>`.
3. **O `<|call|>` para o laço.** Ele é um dos tokens de parada de ações do assistente. O servidor olha o destinatário da última mensagem, vê `python` e chama `PythonTool.process` ([`docker_tool.py`](../../gpt_oss/tools/python_docker/docker_tool.py)). O contêiner devolve `55\n`.
4. **O resultado volta como uma mensagem nova, de outro autor.** O servidor acrescenta aos tokens:

   ```
   <|call|><|end|><|start|>python to=assistant<|channel|>analysis<|message|>55
   <|end|><|start|>assistant
   ```

   O autor é a própria ferramenta (`python`), o destinatário é `assistant`, e o canal é o mesmo da chamada (`analysis`). O `<|start|>assistant` do fim devolve a vez ao modelo.
5. **O modelo continua já sabendo o resultado.** Com `new_request=True`, ele recebe a conversa inteira de novo e responde `<|channel|>final<|message|>A soma de 1 a 10 é 55.<|return|>`.
6. **A API mostra a chamada como um item próprio.** A lista `output` fica com um `code_interpreter_call` (com o código e `outputs: [{"type": "logs", "logs": "55\n"}]`) e depois a `message`.

## A ida e a volta, com o `browser`

Pergunta: "O que é o formato Harmony?", com `"tools": [{"type": "browser_search"}]`. Três rodadas: buscar, abrir o primeiro resultado e responder citando.

- **A ferramenta é descrita como funções.** A seção `## browser` do prompt traz um `namespace browser` com `search`, `open` e `find` no estilo TypeScript, e as regras de citação `【{cursor}†L{início}-L{fim}】`.
- **O nome da função vai no destinatário.** `to=browser.search` com `{"query":"formato harmony"}` e depois `to=browser.open` com `{"id":0}`. Os argumentos são JSON.
- **O resultado volta com o nome da função no autor:** `<|start|>browser.search to=assistant<|channel|>analysis<|message|>[0] formato harmony ...`. A página vem com linhas numeradas (`L0:`, `L1:`...) e cada link vira `【0†O formato Harmony†exemplo.org】`.
- **O número entre colchetes é o cursor.** A busca é a página `[0]` e a página aberta é a `[1]`. O `{"id":0}` abriu o link 0 da página atual.
- **A citação vira link na resposta.** O modelo escreveu `【1†L0-L1】`, e a API trocou por `([exemplo.org](https://exemplo.org/harmony))`, com uma anotação `url_citation` no texto.

## O que chamou atenção

- **O backend do modelo não sabe que existe ferramenta.** Ele só dá o próximo token. Quem lê o destinatário, roda a ferramenta e escreve o resultado nos tokens é o servidor, como na etapa 2.
- **O `<|call|>` fica e ganha um `<|end|>` depois.** O servidor guarda o `<|call|>` que o modelo gerou e acrescenta um `<|end|>` logo em seguida, antes da mensagem da ferramenta. Não sei se é assim que o modelo foi treinado a ver o histórico; vale comparar com o [guia do Harmony](https://cookbook.openai.com/articles/openai-harmony).
- **O resultado da ferramenta conta como saída.** No `usage`, `output_tokens` inclui os tokens que o servidor inseriu: 289 no `browser`, a maior parte das duas páginas.
- **A abertura de página some da resposta final.** No streaming saem dois `web_search_call` (busca e abertura), mas a lista `output` do `response.completed` só tem a busca. O log mostra `Error processing browser tool arguments: 'url'`: com `{"id":0}` sem `cursor`, o `process_arguments` não preenche `url`, e o `generate_response` (em [`api_server.py`](../../gpt_oss/responses_api/api_server.py)) descarta o item. É do código original; não mexi.
- **Cada ferramenta pula um `output_index`.** No `browser`, a busca saiu com índice 1 e a abertura com 3; a mensagem abre com 4 e fecha com 5. O servidor soma 1 quando o parser fecha a mensagem da chamada e soma mais 1 depois de rodar a ferramenta. Isso se junta ao deslocamento da [etapa 2](../responses-api/README.md).
- **A primeira lista de tokens do `stub` era uma chamada de função.** Decodificada, ela é `to=functions.get_weather <|constrain|>json<|message|>{"location":"San Francisco"}<|call|>`, uma função definida pelo usuário (`functions.`), e não uma ferramenta embutida. A segunda lista a sobrescreve, então ela nunca roda.
- **Os testes de ferramenta não usam Docker nem rede.** Os 12 testes de [`tests/gpt_oss/tools`](../../tests/gpt_oss/tools) cobrem só os backends do `browser` com respostas simuladas e funções auxiliares da página. Passaram todos.

## Observações do Guilherme

- 
