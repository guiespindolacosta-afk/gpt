# Formato Harmony com o servidor stub

> Registro feito pelo Claude em 2026-11-29, a partir da execução do workflow "Experimento Harmony" no GitHub Actions ([execução](https://github.com/guiespindolacosta-afk/gpt/actions/runs/46282603754)). Revise e acrescente suas observações na seção do fim.

Etapa 1 do [roteiro](../roteiro.md): mandar a mensagem `oi` para a Responses API com o backend `stub` e ver o prompt Harmony que o servidor monta.

## Como repetir

- **Pelo celular:** no app ou no site do GitHub, abra **Actions > Experimento Harmony > Run workflow**, escreva a mensagem e rode. O prompt aparece no passo "Show the Harmony prompt and the response".
- **No computador:** os dois comandos da etapa 1 do roteiro.

A nuvem do Claude não conseguiu rodar direto: a rede dela bloqueia o download do vocabulário do Harmony. As máquinas do GitHub baixam sem problema.

## O que o servidor mostrou

Prompt montado a partir de `oi` (68 tokens):

```text
<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.
Knowledge cutoff: 2024-06
Current date: 2026-11-29

Reasoning: low

# Valid channels: analysis, commentary, final. Channel must be included for every message.<|end|><|start|>user<|message|>oi<|end|><|start|>assistant
```

Tokens que o `stub` devolveu (38 tokens, sempre os mesmos):

```text
<|channel|>analysis<|message|>User asks: "What is 2 + 2?" Simple arithmetic. Provide answer.<|end|><|start|>assistant<|channel|>final<|message|>2 + 2 = 4.<|return|>
```

Texto final na resposta JSON: `2 + 2 = 4. 🐔`.

## Como a mensagem virou tokens

1. **Cada mensagem é um bloco** `<|start|>papel<|message|>conteúdo<|end|>`. O `oi` virou `<|start|>user<|message|>oi<|end|>`.
2. **O servidor põe uma mensagem `system` antes**, que você não escreveu: identidade, data de corte, data atual, nível de raciocínio (`Reasoning: low`, o padrão do servidor) e a lista de canais válidos.
3. **O prompt termina aberto** em `<|start|>assistant`, sem `<|message|>`. É a vez do modelo continuar.
4. **O modelo escolhe o canal** logo depois: primeiro `<|channel|>analysis` (o raciocínio), depois uma nova mensagem `assistant` em `<|channel|>final` (a resposta).
5. **A última mensagem fecha com `<|return|>`**, não com `<|end|>`. É o sinal de que o modelo terminou de responder.
6. **A API separa os canais:** o `analysis` volta como item `reasoning` no JSON, e o `final` como item `message`, que é o texto que o usuário vê.

## O que chamou atenção

- O raciocínio fala de "2 + 2" mesmo com a mensagem `oi`. O `stub` não lê a entrada: devolve uma lista fixa de tokens em [`inference/stub.py`](../../gpt_oss/responses_api/inference/stub.py).
- Os tokens especiais têm números próprios no fim do vocabulário. Comparando a lista do `stub` com o texto impresso: `<|return|>` = 200002, `<|channel|>` = 200005, `<|start|>` = 200006, `<|end|>` = 200007 e `<|message|>` = 200008.
- O 🐔 está na resposta JSON, mas não no terminal. Ele veio, com o espaço antes, nos três últimos tokens antes do `<|return|>` (9552, 238, 242). O terminal decodifica um token por vez, e um pedaço de emoji sozinho não forma caractere: a decodificação falha e o servidor pula a impressão (em `api_server.py`, no `try` que imprime cada token). A resposta final decodifica tudo junto.

## Observações do Guilherme

- 
