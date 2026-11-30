"""Valida os arquivos de configuração dos agentes.

- JSON: .mcp.json, .gemini/settings.json e estudos/agent-skills/catalog.json
- TOML: .codex/config.toml e pyproject.toml
- .mcp.json, .codex/config.toml e .gemini/settings.json precisam listar os mesmos
  servidores MCP com as mesmas URLs.
- --gemini-opcional: aceita a ausência de .gemini/settings.json (branches antigas,
  usado pelo workflow de revisão). Sem a opção, o arquivo é obrigatório.
"""

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
erros = []


def ler_json(caminho):
    try:
        return json.loads((ROOT / caminho).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        erros.append(f"{caminho}: JSON inválido ({e})")


def ler_toml(caminho):
    try:
        return tomllib.loads((ROOT / caminho).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        erros.append(f"{caminho}: TOML inválido ({e})")


mcp = ler_json(".mcp.json")
gemini_opcional = "--gemini-opcional" in sys.argv[1:]
if gemini_opcional and not (ROOT / ".gemini/settings.json").exists():
    print("Aviso: .gemini/settings.json ausente; paridade com o Gemini não verificada.")
    gemini = None
else:
    gemini = ler_json(".gemini/settings.json")
ler_json("estudos/agent-skills/catalog.json")
codex = ler_toml(".codex/config.toml")
ler_toml("pyproject.toml")

if mcp is not None and codex is not None:
    claude_srv = {n: c.get("url") for n, c in mcp.get("mcpServers", {}).items()}
    codex_srv = {n: c.get("url") for n, c in codex.get("mcp_servers", {}).items()}
    gemini_srv = (
        {n: (c.get("httpUrl") or c.get("url")) for n, c in gemini.get("mcpServers", {}).items()}
        if gemini is not None
        else codex_srv
    )
    if not (claude_srv == codex_srv == gemini_srv):
        erros.append(
            "Servidores MCP divergentes entre .mcp.json, .codex/config.toml e .gemini/settings.json:\n"
            f"  .mcp.json:             {claude_srv}\n"
            f"  .codex/config.toml:    {codex_srv}\n"
            f"  .gemini/settings.json: {gemini_srv}"
        )

if erros:
    print("\n".join(erros))
    sys.exit(1)
arquivos = ".mcp.json, .codex/config.toml" + ("" if gemini is None else " e .gemini/settings.json")
print(f"OK: configuração válida; {len(claude_srv)} servidores MCP iguais em {arquivos}.")
