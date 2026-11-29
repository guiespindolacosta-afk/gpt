"""Valida os arquivos de configuração dos agentes.

- JSON: .mcp.json e estudos/agent-skills/catalog.json
- TOML: .codex/config.toml e pyproject.toml
- .mcp.json e .codex/config.toml precisam listar os mesmos servidores MCP com as mesmas URLs.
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
ler_json("estudos/agent-skills/catalog.json")
codex = ler_toml(".codex/config.toml")
ler_toml("pyproject.toml")

if mcp is not None and codex is not None:
    claude_srv = {n: c.get("url") for n, c in mcp.get("mcpServers", {}).items()}
    codex_srv = {n: c.get("url") for n, c in codex.get("mcp_servers", {}).items()}
    if claude_srv != codex_srv:
        erros.append(
            "Servidores MCP divergentes entre .mcp.json e .codex/config.toml:\n"
            f"  .mcp.json:          {claude_srv}\n"
            f"  .codex/config.toml: {codex_srv}"
        )

if erros:
    print("\n".join(erros))
    sys.exit(1)
print(f"OK: configuração válida; {len(claude_srv)} servidores MCP iguais nos dois arquivos.")
