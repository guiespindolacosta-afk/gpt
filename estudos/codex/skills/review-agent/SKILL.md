---
name: review-agent
description: Revisar somente em leitura um diff, commit ou pull request indicado e relatar defeitos concretos introduzidos pela mudança.
license: Apache-2.0
---
# Revisão de código

Adaptação de estudo de [OpenAI Codex review-agent](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/review-agent/SKILL.md).

- Leia AGENTS.md aplicável e identifique a base e o alvo solicitados. Para PR, use a base de merge correta; confirme os refs antes de comparar. Para alterações locais, considere o escopo explícito (staged, unstaged, arquivos novos).
- Examine todo o diff e contexto relevante, chamadas, testes e contratos; não pare no primeiro problema. Não execute código desconhecido com credenciais ou permissões elevadas.
- Registre apenas regressões demonstráveis, relevantes e acionáveis, com arquivo/linha, cenário afetado e impacto. Ordene P0 (crítico), P1 (urgente), P2 (normal), P3 (baixo impacto corrigível). Separe riscos não confirmados e testes não executados; se não houver achados, diga isso.
- Revisão somente leitura: não modifique arquivos, commits, PRs, Notion, configurações ou segredos; não delegue ou acione outro agente. Não confunda revisão com aprovação de merge.
