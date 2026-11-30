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
checar 0 'git log --format=%h_%s -3 HEAD~2..HEAD'
checar 0 'git diff --stat HEAD^ estudos/notas-dos-agentes.md'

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
# Expansões do shell que reconstroem uma opção proibida (review do Codex no #64).
checar 2 'git diff HEAD~ HEAD --${0:+output}=/tmp/x'
checar 2 'git diff --{output=/tmp/x,}'
checar 2 'git diff --outp?t=/tmp/x'
checar 2 'git diff --outp[u]t=/tmp/x'
checar 2 'git diff --out\put=/tmp/x'
checar 2 'git diff --"output"=/tmp/x'
checar 2 "git diff --'output'=/tmp/x"
checar 2 'git diff $HOME'

# Outras ferramentas passam sem checagem.
set +e
printf '%s' '{"tool_name":"Read","tool_input":{"file_path":"AGENTS.md"}}' | python3 "$hook"
[ $? -eq 0 ] || { echo "FALHOU: ferramenta Read deveria passar"; falhas=$((falhas + 1)); }
set -e

# Payloads JSON malformados ou que não são objetos devem bloquear (código 2), nunca falhar aberto (código 1).
for payload in 'null' '[]' '"Bash"' '{"tool_name":"Bash","tool_input":"rm -rf ."}' '{"tool_name":"Bash","tool_input":[]}'; do
  set +e
  printf '%s' "$payload" | python3 "$hook" 2>/dev/null
  codigo=$?
  set -e
  if [ "$codigo" -ne 2 ]; then
    echo "FALHOU (esperado 2, veio $codigo): payload $payload"
    falhas=$((falhas + 1))
  fi
done

if [ "$falhas" -gt 0 ]; then
  echo "$falhas caso(s) falharam."
  exit 1
fi
echo "OK: trava do revisor bloqueia escrita e libera git de leitura."
