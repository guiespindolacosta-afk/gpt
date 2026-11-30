import importlib.util
from pathlib import Path

_caminho = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "trava_loop.py"
_spec = importlib.util.spec_from_file_location("trava_loop", _caminho)
trava_loop = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trava_loop)

DONO = "guiespindolacosta-afk"
CODEX = trava_loop.BOT_CODEX


def test_pessoa_passa_direto():
    assert trava_loop.decidir(DONO, DONO, [])[0] is True


def test_codex_sem_mensagem_do_dono_bloqueia():
    itens = [(CODEX, "2026-11-29T10:00:00Z")]
    assert trava_loop.decidir(CODEX, DONO, itens)[0] is False


def test_primeiro_salto_do_codex_permitido():
    itens = [
        (DONO, "2026-11-29T10:00:00Z"),
        (CODEX, "2026-11-29T10:05:00Z"),
    ]
    assert trava_loop.decidir(CODEX, DONO, itens)[0] is True


def test_segundo_salto_do_codex_bloqueia():
    itens = [
        (DONO, "2026-11-29T10:00:00Z"),
        (CODEX, "2026-11-29T10:05:00Z"),
        ("claude[bot]", "2026-11-29T10:06:00Z"),
        (CODEX, "2026-11-29T10:10:00Z"),
    ]
    assert trava_loop.decidir(CODEX, DONO, itens)[0] is False


def test_nova_mensagem_do_dono_libera_de_novo():
    itens = [
        (DONO, "2026-11-29T10:00:00Z"),
        ("claude[bot]", "2026-11-29T10:06:00Z"),
        (DONO, "2026-11-29T11:00:00Z"),
        (CODEX, "2026-11-29T11:05:00Z"),
    ]
    assert trava_loop.decidir(CODEX, DONO, itens)[0] is True


def test_coletar_itens_ignora_usuario_nulo(monkeypatch):
    def fake_get(url, token):
        if "/issues/7/comments" in url:
            return [
                {"user": None, "created_at": "2026-11-29T10:01:00Z"},
                {"user": {"login": DONO}, "created_at": "2026-11-29T10:02:00Z"},
            ]
        if "/pulls/7/comments" in url:
            return [{"user": None, "created_at": "2026-11-29T10:03:00Z"}]
        if "/pulls/7/reviews" in url:
            return [{"user": {"login": "claude[bot]"}, "submitted_at": "2026-11-29T10:04:00Z"}]
        return []

    monkeypatch.setattr(trava_loop, "_get_paginado", fake_get)
    evento = {
        "pull_request": {
            "number": 7,
            "user": None,
            "created_at": "2026-11-29T10:00:00Z",
        }
    }
    itens = trava_loop.coletar_itens(evento, "owner/repo", "tok")
    assert itens == [
        (DONO, "2026-11-29T10:02:00Z"),
        ("claude[bot]", "2026-11-29T10:04:00Z"),
    ]


def test_get_paginado_ignora_link_malformado(monkeypatch):
    import io

    class FakeResp(io.BytesIO):
        def __init__(self, body: bytes, link: str):
            super().__init__(body)
            self.headers = {"Link": link}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    chamadas = []

    def fake_urlopen(req, timeout=30):
        chamadas.append(req.full_url)
        if len(chamadas) == 1:
            return FakeResp(b'[{"id": 1}]', '<https://api.github.com/page2>; rel="next"')
        return FakeResp(b'[{"id": 2}]', 'rel="next" sem delimitadores')

    monkeypatch.setattr(trava_loop.urllib.request, "urlopen", fake_urlopen)
    resultado = trava_loop._get_paginado("https://api.github.com/page1", "tok")
    assert resultado == [{"id": 1}, {"id": 2}]
    assert chamadas == ["https://api.github.com/page1", "https://api.github.com/page2"]
