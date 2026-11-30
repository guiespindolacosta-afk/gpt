# Estudos

Esta pasta guarda o que é do Guilherme nesta cópia do [openai/gpt-oss](https://github.com/openai/gpt-oss). O restante do repositório segue o projeto original, para facilitar trazer atualizações de lá.

- [Roteiro de estudo](./roteiro.md): ordem sugerida para ler o código e o que dá para rodar sem GPU.
- [Notas dos agentes](./notas-dos-agentes.md): onde rodar os experimentos, comandos úteis e armadilhas, para as próximas sessões do Claude, Codex e Gemini.
- [Roteiro do MacBook](./macbook/README.md): instalação do Codex CLI e do Claude Code, credenciais no Keychain, testes dos seis MCPs, delegação e SDKs.
- [Referências e exemplos Codex](./codex/README.md): fontes versionadas, skills de estudo, validação local e SDKs opcionais.
- [Catálogo de skills e integrações](./agent-skills/catalog.json): fontes, itens selecionados, compatibilidade e requisitos de skills para Notion, OpenAI, Claude, Gemini e Google.
- [Agente de revisão e correção (Google Antigravity SDK)](./antigravity-revisao/README.md): fluxo em duas etapas (revisão somente leitura e correção com sandbox e políticas), em pacote opcional isolado.
- [Conversa com o AI Studio](./conversa-ai-studio/README.md): registro da proposta de agente de revisão integrado ao GitHub, comparação com o que já existe aqui e revisão do código proposto.
- [Patch da API Markdown do Notion](./notion-markdown-api.patch): alteração experimental guardada como referência, preparada sobre a revisão `62481b28ceba2c779eefc6eef34b72a7e46e8258` do [notion-skills-github-sync](https://github.com/makenotion/notion-skills-github-sync). Não ativa sincronização.

Ficam fora desta pasta porque as ferramentas exigem o lugar: `AGENTS.md`, `GEMINI.md`, `.claude/`, `.codex/`, `.gemini/`, `.mcp.json` e `.github/`.

## Mudanças no código original

| Data | Mudança | Commit |
| --- | --- | --- |
| 2026-11-29 | Correções na Responses API e no CI | [`9a4821f`](https://github.com/guiespindolacosta-afk/gpt/commit/9a4821f) |
| 2026-11-29 | Sincronização com o `openai/gpt-oss` (busca do You.com) | [#31](https://github.com/guiespindolacosta-afk/gpt/pull/31) |
| 2026-11-29 | Compatibilidade do servidor MCP com o SDK `mcp` 1.x (limite `<2`) e testes documentados no README | [`ee03a9d`](https://github.com/guiespindolacosta-afk/gpt/commit/ee03a9d) |
| 2026-11-29 | Cache do tokenizador em `gpt_oss/tokenizer.py` | [`df78948`](https://github.com/guiespindolacosta-afk/gpt/commit/df78948) |
| 2026-11-29 | Otimizações de desempenho: KV cache em `gpt_oss/torch/model.py`, carga de pesos em `torch/weights.py` e `triton/model.py`, tokenização do `simple_browser` | [`fac845b`](https://github.com/guiespindolacosta-afk/gpt/commit/fac845b) |

Para ler o código como está no projeto original, abra o mesmo arquivo no [openai/gpt-oss](https://github.com/openai/gpt-oss/tree/main/gpt_oss).

## Registro de experimentos

Acrescente uma linha por experimento. Se ele tiver arquivos, crie uma subpasta com o nome do experimento.

| Data | Objetivo | Resultado | Onde |
| --- | --- | --- | --- |
| 2026-11-29 | Etapa 1 do roteiro: ver o prompt Harmony montado com o servidor `stub` | Prompt e resposta capturados no GitHub Actions; registro feito pelo Claude, a revisar | [formato-harmony](./formato-harmony/README.md) |
| 2026-11-29 | Etapa 2 do roteiro: caminho de uma requisição na Responses API, da entrada HTTP aos eventos | 41 eventos capturados com streaming no GitHub Actions e 22 testes passando; registro feito pelo Claude, a revisar | [responses-api](./responses-api/README.md) |
| 2026-11-29 | Etapa 3 do roteiro: como o modelo chama o `browser` e o `python` e como o resultado volta para a conversa | Chamadas e resultados capturados no GitHub Actions com modelo roteirizado, `python` no Docker e 12 testes passando; registro feito pelo Claude, a revisar | [ferramentas](./ferramentas/README.md) |

## Trazer atualizações do projeto original

O GitHub não mostra "Sync fork" porque este repositório não é um fork oficial. Para atualizar:

```bash
git fetch https://github.com/openai/gpt-oss main
```

```bash
git merge FETCH_HEAD
```

Faça isso numa branch própria, rode `uv run pytest -q` e abra um PR para a `main`.
