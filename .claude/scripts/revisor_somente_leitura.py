#!/usr/bin/env python3
"""Hook PreToolUse do subagente revisor: só deixa passar comandos git de leitura.

Recebe o JSON do Claude Code na entrada padrão. Sai com 0 para liberar e com 2 para
bloquear (a mensagem em stderr volta para o subagente). O campo `tools` do subagente
escolhe as ferramentas, mas não valida argumentos; esta trava é que garante "só lê".
"""
import json
import re
import shlex
import sys

PERMITIDOS = {"diff", "log", "status", "show", "merge-base"}

# Encadeamento, redirecionamento e substituição de comando no shell.
METACARACTERES = re.compile(r"[;&|<>`\n\r]|\$\(")

# Opções que gravam em disco ou executam programas externos.
OPCOES_PROIBIDAS = ("--output", "--ext-diff", "--textconv", "--exec")


def bloquear(motivo: str) -> None:
    print(f"Bloqueado pela trava do revisor (somente leitura): {motivo}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        dados = json.load(sys.stdin)
    except json.JSONDecodeError:
        bloquear("entrada do hook ilegível.")

    if dados.get("tool_name") != "Bash":
        sys.exit(0)

    comando = str((dados.get("tool_input") or {}).get("command", "")).strip()
    if METACARACTERES.search(comando):
        bloquear("não use ; & | < > ` $( nem quebra de linha; rode um comando git por vez.")

    try:
        partes = shlex.split(comando)
    except ValueError:
        bloquear("comando com aspas malformadas.")

    if len(partes) < 2 or partes[0] != "git" or partes[1] not in PERMITIDOS:
        bloquear("só são permitidos git diff, log, status, show e merge-base.")

    for parte in partes[2:]:
        if parte.startswith(OPCOES_PROIBIDAS):
            bloquear(f"a opção {parte} grava arquivo ou executa programa externo.")

    sys.exit(0)


if __name__ == "__main__":
    main()
