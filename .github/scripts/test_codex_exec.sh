#!/usr/bin/env bash
# Testa .claude/scripts/codex-exec.sh com um `codex` falso, sem rede e sem credenciais.
set -uo pipefail

raiz="$(cd -- "$(dirname -- "$0")/../.." && pwd -P)"
script="$raiz/.claude/scripts/codex-exec.sh"
falhas=0
base="$(mktemp -d)"
trap 'rm -rf -- "$base"' EXIT

# codex falso: grava os argumentos (um por linha) e a entrada padrão.
mkdir -p "$base/bin"
cat >"$base/bin/codex" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$CODEX_FALSO_SAIDA.args"
cat >"$CODEX_FALSO_SAIDA.stdin"
EOF
chmod +x "$base/bin/codex"
export CODEX_FALSO_SAIDA="$base/saida"
export TMPDIR="$base/tmp"
mkdir -p "$TMPDIR"

# Repositório de teste com a mesma .codex/config.toml do projeto.
repo="$base/repo"
git init -q -b main "$repo"
mkdir -p "$repo/.codex"
cp "$raiz/.codex/config.toml" "$repo/.codex/config.toml"
git -C "$repo" -c user.name=t -c user.email=t@t add -A
git -C "$repo" -c user.name=t -c user.email=t@t commit -qm init

nova_tarefa() {
  local d
  d="$(mktemp -d)"
  printf '%s' "$1" >"$d/tarefa.md"
  echo "$d/tarefa.md"
}

rodar() { (cd "$repo" && PATH="$base/bin:$PATH" "$script" "$@"); }

espera() { # espera <descrição> <código esperado> <comando...>
  local desc="$1" esperado="$2" obtido
  shift 2
  rm -f "$CODEX_FALSO_SAIDA".*
  "$@" >/dev/null 2>"$base/stderr"
  obtido=$?
  if [ "$obtido" -eq "$esperado" ]; then
    echo "ok   - $desc"
  else
    echo "FALHA - $desc (esperado $esperado, obtido $obtido): $(cat "$base/stderr")"
    falhas=$((falhas + 1))
  fi
}

confere() { # confere <descrição> <condição...>
  if "${@:2}"; then echo "ok   - $1"; else echo "FALHA - $1"; falhas=$((falhas + 1)); fi
}

carga=$'Analise isto\nEOF_TAREFA\n$(touch '"$base"$'/injetado) `touch '"$base"$'/injetado2` ; touch '"$base"$'/injetado3\n"aspas" $HOME'

# 1. read-only: texto intacto, nada executado, flags fixas, MCPs desligados, temporário apagado.
t="$(nova_tarefa "$carga")"
espera "read-only roda" 0 rodar read-only "$t"
confere "tarefa chega intacta pela entrada padrão" cmp -s <(printf '%s' "$carga") "$CODEX_FALSO_SAIDA.stdin"
confere "nenhuma injeção executada" test ! -e "$base/injetado" -a ! -e "$base/injetado2" -a ! -e "$base/injetado3"
confere "usa --sandbox read-only" grep -qxF -- read-only "$CODEX_FALSO_SAIDA.args"
confere "usa approval_policy=never" grep -qxF -- 'approval_policy="never"' "$CODEX_FALSO_SAIDA.args"
confere "ignora a configuração do usuário" grep -qxF -- --ignore-user-config "$CODEX_FALSO_SAIDA.args"
for nome in $(sed -n 's/^\[mcp_servers\.\([A-Za-z0-9_-]*\)\].*/\1/p' "$raiz/.codex/config.toml"); do
  confere "desliga o MCP $nome" grep -qxF -- "mcp_servers.$nome.enabled=false" "$CODEX_FALSO_SAIDA.args"
done
confere "apaga o arquivo e o diretório temporários" test ! -e "$(dirname "$t")"

# 2. Modos e argumentos inválidos.
t="$(nova_tarefa x)"
espera "recusa modo danger-full-access" 2 rodar danger-full-access "$t"
espera "recusa argumento extra" 2 rodar read-only "$t" --dangerously-bypass-approvals-and-sandbox
espera "recusa sem argumentos" 2 rodar
confere "não chama o codex quando recusa" test ! -e "$CODEX_FALSO_SAIDA.args"

# 3. Arquivo fora de um diretório do mktemp não é aceito nem apagado.
printf x >"$repo/tarefa.md"
espera "recusa arquivo fora do diretório temporário" 2 rodar read-only "$repo/tarefa.md"
confere "não apaga arquivo fora do diretório temporário" test -e "$repo/tarefa.md"
rm -f "$repo/tarefa.md"
espera "recusa nome diferente de tarefa.md" 2 rodar read-only "$(mktemp -d)/outra.md"

# 4. workspace-write: recusa main e detached HEAD; aceita branch própria.
espera "recusa workspace-write na main" 2 rodar workspace-write "$(nova_tarefa x)"
git -C "$repo" checkout -q --detach
espera "recusa workspace-write em detached HEAD" 2 rodar workspace-write "$(nova_tarefa x)"
git -C "$repo" checkout -q -b teste/branch-propria
espera "aceita workspace-write em branch própria" 0 rodar workspace-write "$(nova_tarefa x)"
confere "workspace-write não ignora a configuração do usuário" bash -c "! grep -qxF -- --ignore-user-config '$CODEX_FALSO_SAIDA.args'"

# 5. Sem o codex instalado.
espera "codex ausente sai com 127" 127 bash -c "cd '$repo' && PATH=/usr/bin:/bin '$script' read-only '$(nova_tarefa x)'"

if [ "$falhas" -gt 0 ]; then
  echo "$falhas teste(s) falharam"
  exit 1
fi
echo "Todos os testes do codex-exec.sh passaram."
