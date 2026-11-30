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

# Lista de caracteres permitidos, e não de proibidos: o shell expande $, chaves, glob,
# aspas e barra invertida antes do git rodar (ex.: --${0:+output}=x vira --output=x),
# e a checagem dos tokens abaixo não enxerga essa expansão.
# \w cobre letras (inclusive acentuadas), dígitos e _; o resto cobre refs, caminhos e
# opções comuns (HEAD~1, main...HEAD, HEAD^, HEAD@1, --stat, --format=%h, -5).
CARACTERES_PERMITIDOS = re.compile(r"[\w ./:@^~=+,%-]+")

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

    if not isinstance(dados, dict):
        bloquear("entrada do hook deve ser um objeto JSON.")

    if dados.get("tool_name") != "Bash":
        sys.exit(0)

    tool_input = dados.get("tool_input")
    if not isinstance(tool_input, dict):
        bloquear("tool_input deve ser um objeto JSON.")

    comando = str(tool_input.get("command", "")).strip()
    if not CARACTERES_PERMITIDOS.fullmatch(comando):
        bloquear(
            "use só letras, números, espaço e . / : @ ^ ~ = + , % - _ "
            "(sem $, chaves, colchetes, *, ?, aspas, barra invertida, ; & | < > ou quebra de linha)."
        )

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
