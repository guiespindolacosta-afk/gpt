#!/usr/bin/env bash
# Roda o Codex CLI em modo não interativo com flags fixas.
# Uso: .claude/scripts/codex-exec.sh <read-only|workspace-write> <arquivo-da-tarefa>
#
# - A tarefa vai do arquivo para a entrada padrão: o texto nunca passa pelo shell.
# - O arquivo precisa ser <dir>/tarefa.md, com <dir> criado por `mktemp -d`; o script
#   apaga o arquivo e o diretório ao terminar, com sucesso ou erro.
# - workspace-write é recusado na main e em detached HEAD.
# - read-only ignora a configuração do usuário (~/.codex/config.toml) e desliga os
#   servidores MCP do projeto, para que ferramentas remotas que gravam fiquem fora.
set -euo pipefail

erro() {
  echo "$*" >&2
  exit 2
}

[ "$#" -eq 2 ] || erro "uso: $0 <read-only|workspace-write> <arquivo-da-tarefa>"

modo="$1"
arquivo="$2"

case "$modo" in
  read-only | workspace-write) ;;
  *) erro "modo não permitido: $modo (use read-only ou workspace-write)" ;;
esac

# O arquivo precisa estar em um diretório criado por `mktemp -d` dentro de $TMPDIR (ou /tmp).
[ -f "$arquivo" ] && [ ! -L "$arquivo" ] || erro "arquivo da tarefa ausente: $arquivo"
[ "$(basename -- "$arquivo")" = "tarefa.md" ] || erro "o arquivo da tarefa precisa se chamar tarefa.md"
dir_tarefa="$(cd -- "$(dirname -- "$arquivo")" && pwd -P)"
dir_tmp="$(cd -- "${TMPDIR:-/tmp}" && pwd -P)"
case "$(basename -- "$dir_tarefa")" in
  tmp.*) ;;
  *) erro "o arquivo da tarefa precisa estar em um diretório criado por mktemp -d" ;;
esac
[ "$(dirname -- "$dir_tarefa")" = "$dir_tmp" ] || erro "o diretório da tarefa precisa estar em $dir_tmp"

limpar() {
  rm -f -- "$dir_tarefa/tarefa.md"
  rmdir -- "$dir_tarefa" 2>/dev/null || true
}
trap limpar EXIT

[ -s "$arquivo" ] || erro "arquivo da tarefa vazio: $arquivo"

if [ "$modo" = "workspace-write" ]; then
  branch="$(git symbolic-ref --quiet --short HEAD 2>/dev/null)" || erro "workspace-write recusado: repositório em detached HEAD ou fora de um repositório Git"
  case "$branch" in
    main | master) erro "workspace-write recusado na branch $branch; crie uma branch própria" ;;
  esac
fi

if ! command -v codex >/dev/null 2>&1; then
  echo "codex não encontrado. Instale (npm i -g @openai/codex ou brew install --cask codex) e rode codex login." >&2
  exit 127
fi

# approval_policy=never: o Codex não pede nem recebe permissão extra durante a execução.
args=(exec --sandbox "$modo" -c 'approval_policy="never"')

if [ "$modo" = "read-only" ]; then
  args+=(--ignore-user-config)
  config_projeto="$(git rev-parse --show-toplevel 2>/dev/null || pwd)/.codex/config.toml"
  if [ -f "$config_projeto" ]; then
    # Desliga cada servidor de [mcp_servers.<nome>]; repete a url para que a entrada
    # continue válida mesmo se o Codex não carregar a configuração do projeto.
    while IFS=$'\t' read -r nome url; do
      args+=(-c "mcp_servers.$nome.url=\"$url\"" -c "mcp_servers.$nome.enabled=false")
    done < <(awk '
      /^\[mcp_servers\.[A-Za-z0-9_-]+\][[:space:]]*$/ { nome = $0; sub(/^\[mcp_servers\./, "", nome); sub(/\].*$/, "", nome); next }
      /^\[/ { nome = "" }
      nome != "" && /^url[[:space:]]*=[[:space:]]*"[^"]*"/ { url = $0; sub(/^url[[:space:]]*=[[:space:]]*"/, "", url); sub(/".*$/, "", url); print nome "\t" url; nome = "" }
    ' "$config_projeto")
  fi
fi

args+=(-)

status=0
codex "${args[@]}" <"$arquivo" || status=$?
exit "$status"
