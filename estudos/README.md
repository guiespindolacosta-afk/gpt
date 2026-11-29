# Estudos

Esta pasta guarda o que é do Guilherme nesta cópia do [openai/gpt-oss](https://github.com/openai/gpt-oss). O restante do repositório segue o projeto original, para facilitar trazer atualizações de lá.

- [Roteiro de estudo](./roteiro.md): ordem sugerida para ler o código e o que dá para rodar sem GPU.
- [Notas dos agentes](./notas-dos-agentes.md): onde rodar os experimentos, comandos úteis e armadilhas, para as próximas sessões do Claude e do Codex.
- [Roteiro do MacBook](./macbook/README.md): instalação do Codex CLI e do Claude Code, credenciais no Keychain, testes dos seis MCPs, delegação e SDKs.
- [Referências e exemplos Codex](./codex/README.md): fontes versionadas, skills de estudo, validação local e SDKs opcionais.
- [Catálogo de skills e integrações](./agent-skills/catalog.json): fontes, itens selecionados, compatibilidade e requisitos de skills para Notion, OpenAI, Claude, Gemini e Google.
- [Patch da API Markdown do Notion](./notion-markdown-api.patch): alteração experimental guardada como referência, preparada sobre a revisão `62481b28ceba2c779eefc6eef34b72a7e46e8258` do [notion-skills-github-sync](https://github.com/makenotion/notion-skills-github-sync). Não ativa sincronização.

Ficam fora desta pasta porque as ferramentas exigem o lugar: `AGENTS.md`, `.claude/`, `.codex/`, `.mcp.json` e `.github/`.

## Mudanças no código original

| Data | Mudança | Commit |
| --- | --- | --- |
| 2026-11-29 | Correções na Responses API e no CI | [`9a4821f`](https://github.com/guiespindolacosta-afk/gpt/commit/9a4821f) |
| 2026-11-29 | Sincronização com o `openai/gpt-oss` (busca do You.com) | [#31](https://github.com/guiespindolacosta-afk/gpt/pull/31) |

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
