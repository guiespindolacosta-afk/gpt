import importlib.util
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

_caminho = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "agente_atualizacao.py"
_spec = importlib.util.spec_from_file_location("agente_atualizacao", _caminho)
assert _spec is not None and _spec.loader is not None
agente_atualizacao = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agente_atualizacao)


def test_corpo_e_titulo_escapam_mencoes_de_agentes():
    resumo = agente_atualizacao.Resumo(
        titulo_pr="Atualiza @claude e @codex no catálogo",
        resumo="Nova integração citada por @claude, @CODEX e @gemini.",
        mudancas=[
            agente_atualizacao.Mudanca(
                arquivo="estudos/`teste`.md",
                descricao="Ajuste sugerido para @codex e @claude.",
                fonte="https://example.com/doc",
            )
        ],
        sugestoes_config=["Revisar permissão com @claude e @gemini."],
    )
    corpo = agente_atualizacao.corpo_do_pr(resumo)
    assert "`@claude`" in corpo
    assert "`@CODEX`" in corpo
    assert "`@gemini`" in corpo
    assert "`estudos/'teste'.md`" in corpo
    assert " @claude" not in corpo
    assert " @codex" not in corpo
    assert " @gemini" not in corpo

    titulo = agente_atualizacao._limpar_titulo_pr(resumo.titulo_pr)
    assert "@claude" not in titulo
    assert "@codex" not in titulo
    assert "claude" in titulo and "codex" in titulo


def test_consultar_repositorio_github_bloqueia_traversal_e_codifica_caminho(monkeypatch):
    chamadas = []

    def fake_baixar(url, aceitar="*/*", autenticar_github=False):
        chamadas.append((url, aceitar, autenticar_github))
        if url.endswith("/repos/owner/repo"):
            return json.dumps({"full_name": "owner/repo", "archived": False})
        if aceitar == "application/vnd.github.raw+json":
            return "conteudo do arquivo"
        return json.dumps({"type": "file", "path": "docs/guia v1.md"})

    monkeypatch.setattr(agente_atualizacao, "_baixar", fake_baixar)

    erro = agente_atualizacao.consultar_repositorio_github("owner/repo", "../../users/octocat")
    assert "Caminho inválido" in erro
    assert chamadas == []

    ok = json.loads(
        agente_atualizacao.consultar_repositorio_github("owner/repo", "docs/guia v1.md?ref=x")
    )
    assert ok["arquivo"] == "conteudo do arquivo"
    assert chamadas[1][0] == "https://api.github.com/repos/owner/repo/contents/docs/guia%20v1.md%3Fref%3Dx"
    assert all(auth is True for _, _, auth in chamadas)


def test_consultar_repositorio_trata_arquivo_removido_durante_consulta(monkeypatch):
    def fake_baixar(url, aceitar="*/*", autenticar_github=False):
        if aceitar == "application/vnd.github.raw+json":
            raise HTTPError(url, 404, "Not Found", {}, None)
        return "{}"

    monkeypatch.setattr(agente_atualizacao, "_baixar", fake_baixar)

    assert agente_atualizacao.consultar_repositorio_github("owner/repo", "guia.md") == (
        "Não encontrado (404): owner/repo/guia.md"
    )


def test_ler_pagina_web_nao_envia_token_github(monkeypatch):
    headers_vistos = []

    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=30):
        headers_vistos.append(dict(req.header_items()))
        return FakeResp(b"<html><body>ok</body></html>")

    monkeypatch.setenv("GH_TOKEN", "segredo-falso")
    monkeypatch.setattr(agente_atualizacao.urllib.request, "urlopen", fake_urlopen)

    texto = agente_atualizacao.ler_pagina_web("https://api.github.com/repos/owner/repo")
    assert texto.strip() == "ok"
    assert headers_vistos
    assert "Authorization" not in headers_vistos[0]


def test_ler_e_escrever_arquivo_tratam_binario_e_diretorio(tmp_path, monkeypatch):
    monkeypatch.setattr(agente_atualizacao, "RAIZ", tmp_path.resolve())
    estudos = tmp_path / "estudos"
    estudos.mkdir()
    subpasta = estudos / "pasta"
    subpasta.mkdir()
    binario = estudos / "dados.bin"
    binario.write_bytes(b"abc\xff\xfe123" + b"x" * agente_atualizacao.LIMITE_LEITURA)

    lido = agente_atualizacao.ler_arquivo("estudos/dados.bin")
    assert lido.startswith("abc\ufffd\ufffd123")
    assert len(lido) == agente_atualizacao.LIMITE_LEITURA

    res_dir = agente_atualizacao.escrever_arquivo("estudos/pasta", "conteudo")
    assert "diretório" in res_dir


def test_ferramenta_nao_le_metadados_do_git(tmp_path, monkeypatch):
    monkeypatch.setattr(agente_atualizacao, "RAIZ", tmp_path.resolve())
    metadados = tmp_path / ".git"
    metadados.mkdir()
    (metadados / "config").write_text("configuração de teste", encoding="utf-8")

    assert agente_atualizacao.ler_arquivo(".git/config") == "Arquivo não encontrado no repositório."
    assert agente_atualizacao.listar_arquivos(".git") == "Pasta não encontrada no repositório."


def test_limite_mensal_do_gemini_tem_mensagem_especifica(monkeypatch):
    class ClientError(Exception):
        code = 429
        message = "Your project has exceeded its monthly spending cap."

    def executar(hoje):
        raise ClientError()

    monkeypatch.setitem(sys.modules, "google.genai.errors", SimpleNamespace(ClientError=ClientError))
    monkeypatch.setattr(sys, "argv", ["agente_atualizacao.py", "--teste"])
    monkeypatch.setenv("GEMINI_API_KEY", "chave-de-teste")
    monkeypatch.setattr(agente_atualizacao, "arquivos_alterados", lambda: [])
    monkeypatch.setattr(agente_atualizacao, "executar_agente", executar)

    with pytest.raises(SystemExit, match="limite mensal de gastos"):
        agente_atualizacao.main()
