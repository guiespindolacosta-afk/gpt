---
description: Delegar uma tarefa ao OpenAI Codex (codex exec) e trazer o resultado
argument-hint: <tarefa para o Codex>
allowed-tools: Bash(codex exec:*), Bash(git diff:*), Bash(git status:*)
---

Execute a tarefa abaixo com o Codex CLI, no modo não interativo, neste repositório:

```
codex exec -s workspace-write "$ARGUMENTS"
```

Se o comando `codex` não existir, diga para instalar com `npm i -g @openai/codex` e entrar com `codex login`; não tente outra via.
Se der erro de cota ou de login, mostre a mensagem e pare.

Depois que o Codex terminar:
1. Mostre o resumo final que ele imprimiu.
2. Rode `git status` e `git diff --stat` e diga quais arquivos ele mudou.
3. Revise as mudanças e aponte qualquer problema antes de eu decidir manter ou descartar. Não faça commit.
