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


def test_servidor_que_pede_login_esta_no_ar():
    assert vc.no_ar(200) and vc.no_ar(401) and vc.no_ar(403)


def test_erro_de_servidor_ou_rede_esta_fora_do_ar():
    assert not vc.no_ar(500) and not vc.no_ar(404) and not vc.no_ar(None)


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
    monkeypatch.setattr(vc, "status_mcp", lambda url: 401)
    assert vc.main(str(versoes), str(mcp)) == 0

    monkeypatch.setattr(vc, "versao_publicada", lambda fonte, pacote: "1.1.0")
    assert vc.main(str(versoes), str(mcp)) == 1

    monkeypatch.setattr(vc, "versao_publicada", lambda fonte, pacote: "1.0.0")
    monkeypatch.setattr(vc, "status_mcp", lambda url: None)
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
    monkeypatch.setattr(vc, "status_mcp", lambda url: 200)
    assert vc.main(str(versoes), str(mcp)) == 1
