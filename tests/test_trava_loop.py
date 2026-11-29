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
