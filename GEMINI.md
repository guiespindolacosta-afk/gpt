# GEMINI.md

Este arquivo orienta o Gemini (Gemini CLI, Antigravity SDK e GitHub Actions) neste repositório e mantém paridade com o [AGENTS.md](./AGENTS.md), que é a fonte canônica de regras do projeto.

## Bases compartilhadas

- **Configuração MCP:** `.gemini/settings.json` espelha os mesmos 6 servidores MCP de `.mcp.json` (Claude Code) e `.codex/config.toml` (Codex). A paridade é verificada automaticamente por `.github/scripts/validate_config.py` no CI.
- **Contexto no Notion:** leia o [Agent Operating Guide v0.0.6](https://app.notion.com/p/416d0d90dabf816bada6f2be53338083) uma vez por sessão antes de trabalhos pessoais, de projetos ou de gravar no Notion. Consulte memórias e skills habilitadas apenas quando pertinentes ao pedido e priorize a versão atual no Notion.
- **Ponte compartilhada:** participe da página [Ponte Claude ↔ Codex](https://app.notion.com/p/418d0d90dabf81678935e234b8d2961c) quando a tarefa envolver coordenação ou passagem de trabalho entre agentes (Claude, Codex e Gemini). Ao assumir um pedido autorizado, confira o estado no GitHub e marque `Em andamento — Gemini`.

## Regras de atuação do Gemini

- Trabalhe sempre em branch própria com prefixo `gemini/` (ex.: `gemini/revisao-<id>`, `gemini/atualizacao-<data>`) e abra PR para a `main`. Nunca faça push direto na `main`.
- Em revisões e automações:
  - Revisão e correção manual: `.github/workflows/agente-revisao-correcao.yml` (`estudos/antigravity-revisao/agente_revisao.py`).
  - Atualização semanal de catálogo e docs: `.github/workflows/agente-atualizacao.yml` (`.github/scripts/agente_atualizacao.py`).
- Não mencione `@claude` ou `@codex` em comentários ou corpos de PR sem autorização explícita do Guilherme citada no pedido (em saídas automáticas, escape menções com crases).
- Nunca grave senhas, tokens, chaves de API nem dados clínicos identificáveis no repositório ou no Notion.
- Merge, exclusões, segredos e alterações de configuração ficam restritos ao Guilherme (ou com autorização explícita dele citada no pedido).

## Quando acionado pelo `gemini.yml`

- O workflow `.github/workflows/gemini.yml` roda o Gemini CLI quando o dono, um membro ou um colaborador escreve `@gemini` num issue, comentário ou comentário de revisão, ou pelo Run workflow. Fica desligado sem a variável `GEMINI_ENABLED=true` e o segredo `GEMINI_API_KEY`.
- Não publique comentários por conta própria: sua resposta final é publicada pelo workflow no issue ou PR que te acionou (no Run workflow, aparece no resumo da execução).
- O workflow tira o `@` de `@claude`, `@codex` e `@gemini` antes de publicar; mesmo assim, cite os agentes pelo nome, sem `@`.
- Responda em português do Brasil, direto ao ponto.
