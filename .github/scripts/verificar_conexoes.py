"""Apoio ao workflow verificar-conexoes.yml: avisa sobre novidades nas conexões dos agentes.

Faz duas verificações, só com a biblioteca padrão:
  1. Versões: compara as versões anotadas em .github/conexoes.json (Claude Code, Codex CLI,
     Gemini CLI e servidor MCP do GitHub) com a mais nova publicada no npm ou no GitHub.
  2. Servidores MCP: manda um "initialize" a cada URL do .mcp.json.
     - 2xx: a resposta (JSON ou SSE) precisa trazer um resultado JSON-RPC válido para esse
       initialize (id 1, com protocolVersion); página HTML ou erro JSON-RPC conta como falha;
     - 401/403: o servidor respondeu, mas pede login; fica "no ar", com o initialize não verificado;
     - erro de rede, 404, 5xx etc.: fora do ar.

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


LIMITE_RESPOSTA = 1_000_000


def initialize_valido(mensagem: object) -> bool:
    """True se a mensagem JSON-RPC é o resultado do initialize enviado (id 1)."""
    return (
        isinstance(mensagem, dict)
        and mensagem.get("jsonrpc") == "2.0"
        and mensagem.get("id") == 1
        and "error" not in mensagem
        and isinstance(mensagem.get("result"), dict)
        and isinstance(mensagem["result"].get("protocolVersion"), str)
    )


def resposta_valida(tipo: str, linhas) -> bool:
    """Confere o corpo de uma resposta 2xx ao initialize, em JSON ou em SSE (text/event-stream)."""
    if "text/event-stream" in tipo:
        dados: list[str] = []
        lidos = 0
        for linha in linhas:
            lidos += len(linha)
            if lidos > LIMITE_RESPOSTA:
                return False
            texto = linha.decode("utf-8", "replace").rstrip("\r\n")
            if texto.startswith("data:"):
                dados.append(texto[5:].lstrip())
            elif texto == "" and dados:  # fim de um evento SSE
                try:
                    if initialize_valido(json.loads("\n".join(dados))):
                        return True
                except json.JSONDecodeError:
                    pass
                dados = []
        if dados:
            try:
                return initialize_valido(json.loads("\n".join(dados)))
            except json.JSONDecodeError:
                return False
        return False
    if "application/json" in tipo:
        corpo = b"".join(linhas)[:LIMITE_RESPOSTA]
        try:
            mensagem = json.loads(corpo)
        except json.JSONDecodeError:
            return False
        if isinstance(mensagem, list):  # lote JSON-RPC
            return any(initialize_valido(m) for m in mensagem)
        return initialize_valido(mensagem)
    return False


def status_mcp(url: str) -> tuple[int | None, bool]:
    """Devolve (status HTTP ou None, initialize válido). Só um 2xx pode ter initialize válido."""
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
            return resp.status, resposta_valida(resp.headers.get("Content-Type", ""), resp)
    except urllib.error.HTTPError as erro:
        return erro.code, False
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, False


def situacao_mcp(status: int | None, valido: bool) -> str | None:
    """Texto da situação para o resumo, ou None se o servidor deve ser tratado como fora do ar."""
    if status is not None and 200 <= status < 300:
        return "no ar (initialize ok)" if valido else None
    if status in (401, 403):
        return "no ar (pede login; initialize não verificado)"
    return None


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
        status, valido = status_mcp(config["url"])
        situacao = situacao_mcp(status, valido)
        if situacao:
            linhas.append(f"| {nome} | {status} | {situacao} |")
        else:
            problemas += 1
            motivo = "resposta ao initialize inválida" if status and 200 <= status < 300 else (status or "sem resposta")
            print(f"::error::Servidor MCP {nome} ({config['url']}) não respondeu como esperado: {motivo}.")
            linhas.append(f"| {nome} | {status or '—'} | **fora do ar** ({motivo}) |")

    resumo = "\n".join(linhas) + "\n"
    print(resumo)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as arquivo:
            arquivo.write(resumo)
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
