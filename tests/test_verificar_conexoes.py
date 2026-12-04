import importlib.util
from pathlib import Path

_caminho = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "verificar_conexoes.py"
_spec = importlib.util.spec_from_file_location("verificar_conexoes", _caminho)
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)


def test_mesma_versao_nao_e_nova():
    assert vc.comparar("0.72.0", "0.72.0") is False


def test_prefixo_v_e_ignorado():
    assert vc.comparar("v1.2.0", "1.2.0") is False


def test_versao_diferente_e_nova():
    assert vc.comparar("0.72.0", "0.73.0") is True


def test_sem_versao_anotada_conta_como_nova():
    assert vc.comparar("", "v1.0.0") is True


OK = b'{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{}}}'


def test_servidor_que_pede_login_esta_no_ar_sem_initialize_verificado():
    for status in (401, 403):
        assert "initialize não verificado" in vc.situacao_mcp(status, False)


def test_2xx_so_esta_no_ar_com_initialize_valido():
    assert vc.situacao_mcp(200, True) == "no ar (initialize ok)"
    assert vc.situacao_mcp(200, False) is None


def test_erro_de_servidor_ou_rede_esta_fora_do_ar():
    assert vc.situacao_mcp(500, False) is None
    assert vc.situacao_mcp(404, False) is None
    assert vc.situacao_mcp(None, False) is None


def test_resposta_json_valida():
    assert vc.resposta_valida("application/json", [OK])


def test_resposta_sse_valida():
    linhas = [b"event: message\n", b"data: " + OK + b"\n", b"\n"]
    assert vc.resposta_valida("text/event-stream", linhas)


def test_resposta_sse_sem_linha_final_ainda_vale():
    assert vc.resposta_valida("text/event-stream", [b"data: " + OK])


def test_pagina_html_com_200_e_invalida():
    assert not vc.resposta_valida("text/html; charset=utf-8", [b"<html>ok</html>"])


def test_erro_jsonrpc_e_invalido():
    erro = b'{"jsonrpc":"2.0","id":1,"error":{"code":-32600,"message":"x"}}'
    assert not vc.resposta_valida("application/json", [erro])
    assert not vc.resposta_valida("text/event-stream", [b"data: " + erro + b"\n", b"\n"])


def test_resultado_de_outro_id_e_invalido():
    outro = OK.replace(b'"id":1', b'"id":2')
    assert not vc.resposta_valida("application/json", [outro])


def test_main_avisa_versao_nova_e_servidor_fora(tmp_path, monkeypatch):
    versoes = tmp_path / "conexoes.json"
    versoes.write_text(
        '{"versoes": {"x": {"fonte": "npm", "pacote": "x", "versao": "1.0.0", "notas": "n"}}}',
        encoding="utf-8",
    )
    mcp = tmp_path / "mcp.json"
    mcp.write_text('{"mcpServers": {"a": {"url": "https://a"}}}', encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    monkeypatch.setattr(vc, "versao_publicada", lambda fonte, pacote: "1.0.0")
    monkeypatch.setattr(vc, "status_mcp", lambda url: (401, False))
    assert vc.main(str(versoes), str(mcp)) == 0

    monkeypatch.setattr(vc, "versao_publicada", lambda fonte, pacote: "1.1.0")
    assert vc.main(str(versoes), str(mcp)) == 1

    monkeypatch.setattr(vc, "versao_publicada", lambda fonte, pacote: "1.0.0")
    monkeypatch.setattr(vc, "status_mcp", lambda url: (None, False))
    assert vc.main(str(versoes), str(mcp)) == 1


def test_main_falha_quando_nao_consegue_ler_a_versao(tmp_path, monkeypatch):
    versoes = tmp_path / "conexoes.json"
    versoes.write_text(
        '{"versoes": {"x": {"fonte": "npm", "pacote": "x", "versao": "1.0.0", "notas": "n"}}}',
        encoding="utf-8",
    )
    mcp = tmp_path / "mcp.json"
    mcp.write_text('{"mcpServers": {"a": {"url": "https://a"}}}', encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def falha(fonte, pacote):
        raise TimeoutError("sem resposta")

    monkeypatch.setattr(vc, "versao_publicada", falha)
    monkeypatch.setattr(vc, "status_mcp", lambda url: (200, True))
    assert vc.main(str(versoes), str(mcp)) == 1


def test_main_falha_com_200_e_resposta_invalida(tmp_path, monkeypatch):
    versoes = tmp_path / "conexoes.json"
    versoes.write_text('{"versoes": {}}', encoding="utf-8")
    mcp = tmp_path / "mcp.json"
    mcp.write_text('{"mcpServers": {"a": {"url": "https://a"}}}', encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    monkeypatch.setattr(vc, "status_mcp", lambda url: (200, False))
    assert vc.main(str(versoes), str(mcp)) == 1
    monkeypatch.setattr(vc, "status_mcp", lambda url: (200, True))
    assert vc.main(str(versoes), str(mcp)) == 0
