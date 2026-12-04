"""Apoio ao workflow verificar-conexoes.yml: avisa sobre novidades nas conexões dos agentes.

Faz duas verificações, só com a biblioteca padrão:
  1. Versões: compara as versões anotadas em .github/conexoes.json (Claude Code, Codex CLI,
     Gemini CLI e servidor MCP do GitHub) com a mais nova publicada no npm ou no GitHub.
  2. Servidores MCP: manda um "initialize" a cada URL do .mcp.json. 2xx, 401 ou 403
     quer dizer que o servidor está no ar (401/403 só pede login); erro de rede ou 5xx não.

Uso:
  python verificar_conexoes.py [conexoes.json] [.mcp.json]

Sai com 1 (e ::error:: para o GitHub) se houver versão nova, versão que não deu para ler
ou servidor fora do ar;
o workflow falha e o GitHub manda o e-mail de aviso. Sai com 0 se nada mudou.
Nenhum token é enviado aos servidores MCP: só se testa se respondem.
"""

import json
import os
import sys
import urllib.error
import urllib.request

TEMPO = 20
INITIALIZE = json.dumps(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "verificar-conexoes", "version": "1"},
        },
    }
).encode()


def _get_json(url: str, cabecalhos: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "verificar-conexoes", **(cabecalhos or {})})
    with urllib.request.urlopen(req, timeout=TEMPO) as resp:
        return json.load(resp)


def versao_publicada(fonte: str, pacote: str) -> str:
    if fonte == "npm":
        return _get_json(f"https://registry.npmjs.org/{pacote}/latest")["version"]
    if fonte == "github":
        cabecalhos = {"Accept": "application/vnd.github+json"}
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            cabecalhos["Authorization"] = f"Bearer {token}"
        return _get_json(f"https://api.github.com/repos/{pacote}/releases/latest", cabecalhos)["tag_name"]
    raise ValueError(f"fonte desconhecida: {fonte}")


def comparar(anotada: str, publicada: str) -> bool:
    """True se a publicada é diferente da anotada (ignora um 'v' no começo)."""
    return anotada.lstrip("v") != publicada.lstrip("v")


def status_mcp(url: str) -> int | None:
    req = urllib.request.Request(
        url,
        data=INITIALIZE,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "verificar-conexoes",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TEMPO) as resp:
            return resp.status
    except urllib.error.HTTPError as erro:
        return erro.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def no_ar(status: int | None) -> bool:
    return status is not None and (200 <= status < 300 or status in (401, 403))


def main(caminho_versoes: str = ".github/conexoes.json", caminho_mcp: str = ".mcp.json") -> int:
    problemas = 0
    linhas = ["## Conexões dos agentes", "", "| Item | Anotada | Publicada | Situação |", "|---|---|---|---|"]

    with open(caminho_versoes, encoding="utf-8") as arquivo:
        versoes = json.load(arquivo)["versoes"]
    for nome, item in versoes.items():
        anotada = item.get("versao", "")
        try:
            publicada = versao_publicada(item["fonte"], item["pacote"])
        except Exception as erro:  # rede ou formato: conta como problema, mas segue com as outras
            problemas += 1
            print(f"::error::{nome}: não consegui ler a versão publicada ({erro}); versão não verificada.")
            linhas.append(f"| {nome} | {anotada or '—'} | ? | não verificado |")
            continue
        if comparar(anotada, publicada):
            problemas += 1
            print(
                f"::error::{nome}: versão nova {publicada} (anotada: {anotada or 'nenhuma'}). "
                f"Leia {item['notas']} e atualize .github/conexoes.json."
            )
            linhas.append(f"| {nome} | {anotada or '—'} | {publicada} | **versão nova** |")
        else:
            linhas.append(f"| {nome} | {anotada} | {publicada} | em dia |")

    linhas += ["", "| Servidor MCP | HTTP | Situação |", "|---|---|---|"]
    with open(caminho_mcp, encoding="utf-8") as arquivo:
        servidores = json.load(arquivo)["mcpServers"]
    for nome, config in servidores.items():
        status = status_mcp(config["url"])
        if no_ar(status):
            linhas.append(f"| {nome} | {status} | no ar |")
        else:
            problemas += 1
            print(f"::error::Servidor MCP {nome} ({config['url']}) não respondeu como esperado: {status or 'sem resposta'}.")
            linhas.append(f"| {nome} | {status or '—'} | **fora do ar** |")

    resumo = "\n".join(linhas) + "\n"
    print(resumo)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as arquivo:
            arquivo.write(resumo)
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
