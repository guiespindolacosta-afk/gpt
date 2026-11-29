# Roteiro de estudo

Ordem sugerida para entender o gpt-oss pelo código, do mais leve ao mais pesado. Cada etapa diz o que ler, o que rodar e onde anotar.

## Antes de começar

```bash
uv sync --extra test
```

```bash
uv run pytest -q
```

Os testes rodam sem GPU e sem baixar o modelo, mas a primeira execução precisa de internet. A biblioteca `openai_harmony` baixa o vocabulário do tokenizador (`o200k_base.tiktoken`) e o guarda na pasta temporária do sistema, em `tiktoken-rs-cache`. Sem internet e sem esse arquivo, os testes param com `HarmonyError: error downloading or loading vocab file`.

Para rodar offline depois, guarde o vocabulário numa pasta fixa, que não some quando o computador reinicia. Defina a pasta antes da primeira execução, ainda com internet:

```bash
export TIKTOKEN_RS_CACHE_DIR="$HOME/.cache/tiktoken-rs"
```

Outra opção é baixar o `o200k_base.tiktoken` manualmente e apontar `TIKTOKEN_ENCODINGS_BASE` para a pasta onde ele está. Com essa variável, a biblioteca lê o arquivo local e não tenta baixar.

## 1. Formato Harmony

O modelo só entende conversas no formato Harmony: mensagens com papel e canal (`analysis`, `commentary`, `final`).

- **Ler:** o [guia do Harmony](https://cookbook.openai.com/articles/openai-harmony) e a seção "Harmony format & tools" do [README](../README.md#harmony-format--tools).
- **Rodar:** o servidor com o backend `stub`, que devolve uma resposta fixa sem carregar modelo:

  ```bash
  uv run python -m gpt_oss.responses_api.serve --inference-backend stub --port 8000
  ```

  Em outro terminal:

  ```bash
  curl -s -X POST localhost:8000/v1/responses -H 'content-type: application/json' -d '{"input":"oi"}'
  ```

  Pelo celular, rode o workflow **Experimento Harmony** em Actions > Run workflow, que faz os dois passos e mostra o resultado no log.

  O terminal do servidor mostra o prompt Harmony montado a partir da sua mensagem. A resposta é sempre a mesma ("2 + 2 = 4"), porque o `stub` usa tokens fixos.
- **Anotar:** como a sua mensagem virou tokens com `<|start|>`, `<|channel|>` e `<|end|>`.

## 2. Servidor da Responses API

- **Ler:** [`gpt_oss/responses_api/api_server.py`](../gpt_oss/responses_api/api_server.py) e [`serve.py`](../gpt_oss/responses_api/serve.py). Depois um backend simples, como [`inference/stub.py`](../gpt_oss/responses_api/inference/stub.py) ou [`inference/ollama.py`](../gpt_oss/responses_api/inference/ollama.py).
- **Rodar:** [`tests/test_api_endpoints.py`](../tests/test_api_endpoints.py) com `uv run pytest tests/test_api_endpoints.py -q`.

  Pelo celular, rode o workflow **Experimento Responses API** em Actions > Run workflow, que mostra os eventos de saída com streaming e roda esses testes.
- **Anotar:** o caminho de uma requisição, da entrada HTTP até os eventos de saída.

## 3. Ferramentas `browser` e `python`

- **Ler:** [`gpt_oss/tools/tool.py`](../gpt_oss/tools/tool.py), depois [`simple_browser/`](../gpt_oss/tools/simple_browser) e [`python_docker/`](../gpt_oss/tools/python_docker).

  Nesta cópia, o `simple_browser` tem uma otimização de tokenização que não está no original (commit `fac845b`, veja [Mudanças no código original](./README.md#mudanças-no-código-original)).
- **Rodar:** `uv run pytest tests/gpt_oss/tools -q`. Uma busca real exige chave do You.com ou do Exa. A ferramenta `python` exige Docker.

  Pelo celular, rode o workflow **Experimento Ferramentas** em Actions > Run workflow, que mostra uma chamada a cada ferramenta e o resultado voltando para os tokens, sem chave de API.
- **Anotar:** como o modelo chama uma ferramenta e como o resultado volta para a conversa.

## 4. Modelo real em escala pequena

O `gpt-oss-20b` roda em computador pessoal com Ollama ou LM Studio. Confira a memória exigida antes de baixar.

- **Ler:** as seções [Ollama](../README.md#ollama) e [LM Studio](../README.md#lm-studio) do README.
- **Rodar:** a Responses API com `--inference-backend ollama`, depois de baixar o modelo no Ollama.
- **Anotar:** diferenças entre a resposta do `stub` e a do modelo real.

## 5. Arquitetura do modelo

- **Ler:** [`gpt_oss/torch/model.py`](https://github.com/openai/gpt-oss/blob/main/gpt_oss/torch/model.py), a implementação de referência, escrita para ser legível. Depois compare com [`gpt_oss/triton/model.py`](https://github.com/openai/gpt-oss/blob/main/gpt_oss/triton/model.py) e [`moe.py`](https://github.com/openai/gpt-oss/blob/main/gpt_oss/triton/moe.py).

  Os links vão para o projeto original. Nesta cópia, `torch/model.py` ganhou um KV cache e `triton/model.py` mudou a carga dos pesos (commit `fac845b`); leia primeiro o original e depois veja a diferença no commit.
- **Rodar:** nada localmente. A versão `torch` pede pelo menos 4× H100. Leia o código sem executar.
- **Anotar:** atenção, mixture of experts (MoE, em que cada token usa só parte dos pesos) e formato de precisão MXFP4 (seção "Precision format" do README).

## O que roda sem GPU

| Item | Roda sem GPU? | Observação |
| --- | --- | --- |
| Testes (`pytest`) | Sim | Usados no CI; a primeira execução baixa o vocabulário do Harmony |
| Responses API com `stub` | Sim | Resposta fixa, sem modelo |
| Responses API com `ollama` | Depende | Precisa do `gpt-oss-20b` no Ollama e de memória suficiente |
| Ferramenta `browser` | Sim | Precisa de chave da API de busca |
| Ferramenta `python` | Sim | Precisa de Docker |
| Implementações `torch` e `triton` | Não | GPU NVIDIA; `torch` pede 4× H100 |
| Implementação `metal` | Não | Só Apple Silicon |
