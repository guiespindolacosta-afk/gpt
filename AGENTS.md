# AGENTS.md

Este repositório é uma cópia de estudo do openai/gpt-oss (modelos open-weight da OpenAI, Python). Serve para explorar e testar; não é produção.

## Contexto compartilhado entre agentes

- Claude Code e Codex usam as mesmas conexões MCP: `.mcp.json` (Claude Code) e `.codex/config.toml` (Codex).
- A memória compartilhada fica no Notion (servidor MCP `notion`). Antes de salvar algo lá, leia o Guia de Operação dos Agentes:
  https://app.notion.com/p/416d0d90dabf816bada6f2be53338083
- Não salve no Notion senhas, chaves, código copiado nem o que já está neste repositório.

## Trabalho

- Mantenha as mudanças pequenas e em branches próprias; não faça push direto na `main`.
- Para documentação atualizada de bibliotecas, use o servidor MCP `context7`.
