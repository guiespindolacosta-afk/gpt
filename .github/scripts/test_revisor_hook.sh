#!/usr/bin/env bash
# Testa a trava somente leitura do subagente revisor (.claude/scripts/revisor_somente_leitura.py).
set -euo pipefail

hook="$(dirname "$0")/../../.claude/scripts/revisor_somente_leitura.py"
falhas=0

checar() {
  local esperado="$1" comando="$2" json codigo
  json="$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$comando")"
  set +e
  printf '%s' "$json" | python3 "$hook" 2>/dev/null
  codigo=$?
  set -e
  if [ "$codigo" -ne "$esperado" ]; then
    echo "FALHOU (esperado $esperado, veio $codigo): $comando"
    falhas=$((falhas + 1))
  fi
}

# Liberados
checar 0 'git diff main...HEAD'
checar 0 'git log --oneline -5'
checar 0 'git status'
checar 0 'git show HEAD:AGENTS.md'
checar 0 'git merge-base HEAD main'

# Bloqueados
checar 2 'git branch -D main'
checar 2 'git push origin main'
checar 2 'git diff --output=/tmp/x'
checar 2 'git log --output /tmp/x'
checar 2 'git diff --ext-diff'
checar 2 'git status; rm -rf .'
checar 2 'git diff && git commit -am x'
checar 2 'git diff > arquivo.txt'
checar 2 'git log | tee arquivo.txt'
checar 2 'git show $(touch x)'
checar 2 'git show `touch x`'
checar 2 'rm -rf .'
checar 2 'git -C /tmp diff'

# Outras ferramentas passam sem checagem.
set +e
printf '%s' '{"tool_name":"Read","tool_input":{"file_path":"AGENTS.md"}}' | python3 "$hook"
[ $? -eq 0 ] || { echo "FALHOU: ferramenta Read deveria passar"; falhas=$((falhas + 1)); }
set -e

if [ "$falhas" -gt 0 ]; then
  echo "$falhas caso(s) falharam."
  exit 1
fi
echo "OK: trava do revisor bloqueia escrita e libera git de leitura."
