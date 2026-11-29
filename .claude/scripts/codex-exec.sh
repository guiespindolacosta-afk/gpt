#!/usr/bin/env bash
# Roda o Codex CLI em modo não interativo com flags fixas.
# Uso: .claude/scripts/codex-exec.sh <read-only|workspace-write> <arquivo-da-tarefa>
# A tarefa vai do arquivo para a entrada padrão: o texto nunca passa pelo shell.
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "uso: $0 <read-only|workspace-write> <arquivo-da-tarefa>" >&2
  exit 2
fi

modo="$1"
arquivo="$2"

case "$modo" in
  read-only | workspace-write) ;;
  *)
    echo "modo não permitido: $modo (use read-only ou workspace-write)" >&2
    exit 2
    ;;
esac

if [ ! -f "$arquivo" ] || [ ! -s "$arquivo" ]; then
  echo "arquivo da tarefa ausente ou vazio: $arquivo" >&2
  exit 2
fi

if ! command -v codex >/dev/null 2>&1; then
  echo "codex não encontrado. Instale (npm i -g @openai/codex ou brew install --cask codex) e rode codex login." >&2
  exit 127
fi

# approval_policy=never: o Codex não pede nem recebe permissão extra durante a execução.
exec codex exec --sandbox "$modo" -c 'approval_policy="never"' - <"$arquivo"
