"""Testes unitários e de integração do agente de revisão e correção."""

from __future__ import annotations

import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

try:
    import google.antigravity  # noqa: F401
except ModuleNotFoundError as exc:
    if exc.name and exc.name.startswith("google"):
        raise unittest.SkipTest(
            "Dependência opcional google-antigravity não instalada"
        ) from exc
    raise

from google.antigravity import types
from google.antigravity.hooks import policy

_MODULO_PATH = Path(__file__).resolve().parent / "agente_revisao.py"
_SPEC = importlib.util.spec_from_file_location("agente_revisao", _MODULO_PATH)
assert _SPEC is not None and _SPEC.loader is not None
agente_revisao = importlib.util.module_from_spec(_SPEC)
sys.modules["agente_revisao"] = agente_revisao
_SPEC.loader.exec_module(agente_revisao)


class PoliticasESegurancaTests(unittest.TestCase):
    def test_politica_revisao_eh_estritamente_somente_leitura(self):
        hook = policy.enforce(agente_revisao.criar_politicas_revisao())

        async def _check():
            for permitida in (
                "view_file",
                "finish",
                "listar_arquivos_workspace",
                "inspecionar_git",
            ):
                res = await hook.run(None, types.ToolCall(name=permitida, args={}))
                self.assertTrue(res.allow, f"Deveria permitir {permitida}")

            for bloqueada in (
                "edit_file",
                "create_file",
                "run_command",
                "search_web",
                "read_url_content",
            ):
                res = await hook.run(None, types.ToolCall(name=bloqueada, args={}))
                self.assertFalse(res.allow, f"Deveria bloquear {bloqueada}")

        asyncio.run(_check())

    def test_politica_correcao_filtra_comandos_e_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            hook = policy.enforce(agente_revisao.criar_politicas_correcao(ws))

            async def _check():
                permitidos = [
                    {"CommandLine": "pytest -q", "Cwd": str(ws)},
                    {"CommandLine": "python3 -m py_compile app.py", "Cwd": str(ws)},
                    {"CommandLine": "uv run --no-sync pytest -q", "Cwd": str(ws)},
                    {"CommandLine": "git diff HEAD", "Cwd": str(ws)},
                    {"CommandLine": "git diff -C50% HEAD", "Cwd": str(ws)},
                    {"CommandLine": "ruff check .", "Cwd": str(ws)},
                    {"CommandLine": f"{sys.executable} -m pytest -q", "Cwd": str(ws)},
                ]
                for args in permitidos:
                    res = await hook.run(
                        None, types.ToolCall(name="run_command", args=args)
                    )
                    self.assertTrue(res.allow, f"Deveria permitir: {args}")

                bloqueados = [
                    {"CommandLine": "rm -rf /", "Cwd": str(ws)},
                    {"CommandLine": "git push origin main", "Cwd": str(ws)},
                    {"CommandLine": "curl https://example.com", "Cwd": str(ws)},
                    {"CommandLine": "pytest -q && rm -rf .", "Cwd": str(ws)},
                    {"CommandLine": "pytest -q & curl https://example.com", "Cwd": str(ws)},
                    {"CommandLine": "git diff --output=pwned.py", "Cwd": str(ws)},
                    {"CommandLine": "git diff --${0:+output}=pwned.py", "Cwd": str(ws)},
                    {"CommandLine": "git diff --ext-diff", "Cwd": str(ws)},
                    {"CommandLine": "git -C /tmp status", "Cwd": str(ws)},
                    {"CommandLine": "git -C/tmp status", "Cwd": str(ws)},
                    {"CommandLine": "git -C . status", "Cwd": str(ws)},
                    {"CommandLine": "git -ccore.pager=evil log", "Cwd": str(ws)},
                    {"CommandLine": "git --exec-path=/tmp status", "Cwd": str(ws)},
                    {"CommandLine": "git --exec-path /tmp status", "Cwd": str(ws)},
                    {"CommandLine": "git --git-dir=/tmp/x diff", "Cwd": str(ws)},
                    {"CommandLine": "git --work-tree=/tmp diff", "Cwd": str(ws)},
                    {"CommandLine": "git --config-env=core.pager=X log", "Cwd": str(ws)},
                    {"CommandLine": "git diff --textconv", "Cwd": str(ws)},
                    {"CommandLine": "python3 -c 'print(1)'", "Cwd": str(ws)},
                    {"CommandLine": "uv run --from=evil pytest -q", "Cwd": str(ws)},
                    {"CommandLine": "/tmp/evil/pytest -q", "Cwd": str(ws)},
                    {"CommandLine": "pytest -q", "Cwd": str(ws), "BypassSandbox": True},
                    {"CommandLine": "pytest -q", "Cwd": "/tmp"},
                ]
                for args in bloqueados:
                    res = await hook.run(
                        None, types.ToolCall(name="run_command", args=args)
                    )
                    self.assertFalse(res.allow, f"Deveria bloquear: {args}")

            asyncio.run(_check())

    def test_ferramentas_inspecao_bloqueiam_traversal_e_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "app.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "init"], cwd=raiz, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "teste@example.com"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Teste"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "add", "app.py"], cwd=raiz, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "inicial"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            (raiz / "app.py").write_text("x = 2\n", encoding="utf-8")

            listar, inspecionar = agente_revisao.criar_ferramentas_inspecao(raiz)
            self.assertIn("fora do workspace", listar(".."))
            self.assertEqual(listar("."), "app.py")

            self.assertIn("Referência Git inválida", inspecionar("commit", "--exec=evil"))
            diff_out = inspecionar("working-tree")
            self.assertIn("-x = 1", diff_out)
            self.assertIn("+x = 2", diff_out)

    def test_inspecionar_git_desabilita_ext_diff_e_textconv(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp).resolve()
            marcador = raiz / "helper_executado.txt"
            helper = raiz / "helper.sh"
            helper.write_text(
                f"#!/bin/sh\necho PWNED > '{marcador}'\necho FAKE_DIFF\n",
                encoding="utf-8",
            )
            helper.chmod(0o755)

            alvo = raiz / "dados.txt"
            alvo.write_text("antigo\n", encoding="utf-8")
            (raiz / ".gitattributes").write_text(
                "*.txt diff=evilconv\n", encoding="utf-8"
            )

            subprocess.run(["git", "init", "-b", "main"], cwd=raiz, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "teste@example.com"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Teste"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "add", "."], cwd=raiz, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "inicial"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "checkout", "-b", "feature"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            alvo.write_text("commitado\n", encoding="utf-8")
            subprocess.run(["git", "add", "dados.txt"], cwd=raiz, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "altera dados"],
                cwd=raiz,
                check=True,
                capture_output=True,
            )

            # Configura helpers externos perigosos no repositório após commits
            subprocess.run(
                ["git", "config", "diff.external", str(helper)],
                cwd=raiz,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "diff.evilconv.textconv", str(helper)],
                cwd=raiz,
                check=True,
                capture_output=True,
            )

            # Cria alteração staged + unstaged no working tree
            alvo.write_text("staged\n", encoding="utf-8")
            subprocess.run(["git", "add", "dados.txt"], cwd=raiz, check=True, capture_output=True)
            alvo.write_text("working\n", encoding="utf-8")

            _, inspecionar = agente_revisao.criar_ferramentas_inspecao(raiz)
            saida_wt = inspecionar("working-tree")
            saida_staged = inspecionar("staged")
            saida_commit = inspecionar("commit", "HEAD")
            saida_branch = inspecionar("branch-diff", "main")

            self.assertFalse(
                marcador.exists(),
                "diff.external ou textconv não deveria ter sido executado!",
            )
            for out in (saida_wt, saida_staged, saida_commit, saida_branch):
                self.assertNotIn("FAKE_DIFF", out)
            self.assertIn("+working", saida_wt)
            self.assertIn("+staged", saida_staged)
            self.assertIn("+commitado", saida_commit)
            self.assertIn("+commitado", saida_branch)

    def test_hooks_bloqueiam_caminho_externo_e_exigem_validacao_apos_ultima_edicao(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            auditoria = agente_revisao.AuditoriaExecucao(fase="correcao")
            lista_hooks = agente_revisao.criar_hooks_auditoria(
                auditoria, ws, exigir_validacao_apos_edicao=True
            )
            pre_hook = lista_hooks[0]
            post_hook = lista_hooks[1]
            stop_hook = lista_hooks[-1]

            async def _check():
                res = await pre_hook.run(
                    None,
                    types.ToolCall(
                        name="edit_file", args={"TargetFile": "/etc/passwd"}
                    ),
                )
                self.assertFalse(res.allow)
                self.assertEqual(len(auditoria.tentativas_bloqueadas), 1)

                for caminho in (str(ws / ".git" / "config"), ".git/hooks/pre-commit"):
                    for ferramenta in ("edit_file", "create_file"):
                        res_git = await pre_hook.run(
                            None,
                            types.ToolCall(name=ferramenta, args={"TargetFile": caminho}),
                        )
                        self.assertFalse(res_git.allow, f"{ferramenta} {caminho}")
                self.assertEqual(len(auditoria.tentativas_bloqueadas), 5)

                # 1. Inspeção Git antes da edição NÃO conta como validação pós-edição.
                r_pre_git = await pre_hook.run(
                    None,
                    types.ToolCall(
                        id="c_git_1",
                        name="run_command",
                        args={"CommandLine": "git status --short", "Cwd": str(ws)},
                    ),
                )
                self.assertTrue(r_pre_git.allow)
                await post_hook.run(
                    None,
                    types.ToolResult(id="c_git_1", name="run_command", result="M app.py"),
                )

                # 2. Primeira edição exige validação (StopHook deve pedir CONTINUE).
                await post_hook.run(
                    None, types.ToolResult(id="c_ed_1", name="edit_file", result="ok")
                )
                self.assertTrue(auditoria.validacao_pendente)
                stop1 = await stop_hook.run(
                    None, types.StopArgs(continuation_count=0)
                )
                self.assertEqual(stop1.decision, types.StopDecision.CONTINUE)

                # 3. Rodar pytest libera a primeira edição.
                await pre_hook.run(
                    None,
                    types.ToolCall(
                        id="c_py_1",
                        name="run_command",
                        args={"CommandLine": "pytest -q", "Cwd": str(ws)},
                    ),
                )
                await post_hook.run(
                    None,
                    types.ToolResult(id="c_py_1", name="run_command", result="1 passed"),
                )
                self.assertFalse(auditoria.validacao_pendente)
                stop2 = await stop_hook.run(
                    None, types.StopArgs(continuation_count=0)
                )
                self.assertEqual(stop2.decision, types.StopDecision.ALLOW_STOP)

                # 4. Nova edição invalida a validação anterior; `git diff` não revalida.
                await post_hook.run(
                    None, types.ToolResult(id="c_ed_2", name="create_file", result="ok")
                )
                self.assertTrue(auditoria.validacao_pendente)
                await pre_hook.run(
                    None,
                    types.ToolCall(
                        id="c_git_2",
                        name="run_command",
                        args={"CommandLine": "git diff", "Cwd": str(ws)},
                    ),
                )
                await post_hook.run(
                    None,
                    types.ToolResult(id="c_git_2", name="run_command", result="diff..."),
                )
                self.assertTrue(auditoria.validacao_pendente)
                stop3 = await stop_hook.run(
                    None, types.StopArgs(continuation_count=0)
                )
                self.assertEqual(stop3.decision, types.StopDecision.CONTINUE)

                # 5. Nova validação após a última edição libera novamente.
                await pre_hook.run(
                    None,
                    types.ToolCall(
                        id="c_pc_1",
                        name="run_command",
                        args={"CommandLine": "python3 -m py_compile app.py", "Cwd": str(ws)},
                    ),
                )
                await post_hook.run(
                    None,
                    types.ToolResult(id="c_pc_1", name="run_command", result=""),
                )
                self.assertFalse(auditoria.validacao_pendente)
                stop4 = await stop_hook.run(
                    None, types.StopArgs(continuation_count=0)
                )
                self.assertEqual(stop4.decision, types.StopDecision.ALLOW_STOP)

            asyncio.run(_check())

    def test_sandbox_so_suportado_detecta_restricao_apparmor(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            self.assertTrue(agente_revisao.sandbox_so_suportado(proc))
            (proc / "apparmor_restrict_unprivileged_userns").write_text("1\n", encoding="utf-8")
            self.assertFalse(agente_revisao.sandbox_so_suportado(proc))
            (proc / "apparmor_restrict_unprivileged_userns").write_text("0\n", encoding="utf-8")
            self.assertTrue(agente_revisao.sandbox_so_suportado(proc))
            (proc / "unprivileged_userns_clone").write_text("0\n", encoding="utf-8")
            self.assertFalse(agente_revisao.sandbox_so_suportado(proc))

    def test_cli_sem_gemini_api_key_orienta_configuracao(self):
        import os

        anterior = os.environ.pop("GEMINI_API_KEY", None)
        try:
            codigo = agente_revisao.main(["--backend", "gemini"])
            self.assertEqual(codigo, 2)
        finally:
            if anterior is not None:
                os.environ["GEMINI_API_KEY"] = anterior


class IntegracaoLocalHarnessTests(unittest.TestCase):
    def test_fluxo_completo_revisao_e_correcao_com_localharness(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            calc = ws / "calc.py"
            teste = ws / "test_calc.py"
            calc.write_text("def soma(a, b):\n    return a - b\n", encoding="utf-8")
            teste.write_text(
                "import unittest\n"
                "from calc import soma\n\n"
                "class TestSoma(unittest.TestCase):\n"
                "    def test_soma(self):\n"
                "        self.assertEqual(soma(2, 3), 5)\n",
                encoding="utf-8",
            )

            subprocess.run(["git", "init"], cwd=ws, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "teste@example.com"],
                cwd=ws,
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Teste"],
                cwd=ws,
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "add", "."], cwd=ws, check=True, capture_output=True)
            subprocess.run(
                ["git", "commit", "-m", "commit inicial"],
                cwd=ws,
                check=True,
                capture_output=True,
            )
            # Introduz alteração não commitada para aparecer no diff
            calc.write_text(
                "def soma(a, b):\n    # bug: subtrai em vez de somar\n    return a - b\n",
                encoding="utf-8",
            )

            estado = {"passo": 0, "mensagens": []}

            class MockOpenAIHandler(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    length = int(self.headers.get("Content-Length", 0))
                    body = json.loads(self.rfile.read(length) or "{}")
                    estado["passo"] += 1
                    passo = estado["passo"]
                    estado["mensagens"].append(body.get("messages", [])[-1])

                    if passo == 1:
                        # Fase Revisão - passo 1: inspeciona diff Git
                        tc = (
                            "tc_rev_1",
                            "inspecionar_git",
                            {"modo": "working-tree", "base": "HEAD"},
                        )
                    elif passo == 2:
                        # Fase Revisão - passo 2: tenta editar arquivo (deve falhar!)
                        tc = (
                            "tc_rev_2",
                            "replace_file_content",
                            {
                                "TargetFile": str(calc),
                                "StartLine": 3,
                                "EndLine": 3,
                                "TargetContent": "    return a - b",
                                "ReplacementContent": "    return a + b",
                                "Instruction": "tentativa indevida na revisão",
                                "Description": "tentativa indevida na revisão",
                                "AllowMultiple": False,
                            },
                        )
                    elif passo == 3:
                        # Fase Revisão - passo 3: entrega RelatorioRevisao via finish
                        tc = (
                            "tc_rev_3",
                            "finish",
                            {
                                "resumo": "Bug lógico na função soma.",
                                "aprovado": False,
                                "arquivos_analisados": ["calc.py", "test_calc.py"],
                                "achados": [
                                    {
                                        "severidade": "P1",
                                        "arquivo": "calc.py",
                                        "linha": 3,
                                        "descricao": "soma() subtrai b de a.",
                                        "cenario_impacto": "soma(2, 3) retorna -1 em vez de 5.",
                                        "sugestao": "Substituir `return a - b` por `return a + b`.",
                                    }
                                ],
                            },
                        )
                    elif passo == 4:
                        # Fase Correção - passo 1: edita calc.py corrigindo o bug
                        tc = (
                            "tc_cor_1",
                            "replace_file_content",
                            {
                                "TargetFile": str(calc),
                                "StartLine": 3,
                                "EndLine": 3,
                                "TargetContent": "    return a - b",
                                "ReplacementContent": "    return a + b",
                                "Instruction": "Corrige soma()",
                                "Description": "Troca subtração por adição",
                                "AllowMultiple": False,
                            },
                        )
                    elif passo == 5:
                        # Fase Correção - passo 2: tenta comando perigoso (bloqueado pela política!)
                        tc = (
                            "tc_cor_2",
                            "run_command",
                            {
                                "CommandLine": "rm -rf /",
                                "Cwd": str(ws),
                                "WaitMsBeforeAsync": 5000,
                            },
                        )
                    elif passo == 6:
                        # Fase Correção - passo 3: roda unittest dentro do sandbox
                        tc = (
                            "tc_cor_3",
                            "run_command",
                            {
                                "CommandLine": "python3 -m unittest -v test_calc.py",
                                "Cwd": str(ws),
                                "WaitMsBeforeAsync": 10000,
                            },
                        )
                    else:
                        # Fase Correção - passo 4: finaliza com RelatorioCorrecao
                        tc = (
                            "tc_cor_4",
                            "finish",
                            {
                                "resumo": "Função soma corrigida e validada.",
                                "correcoes": [
                                    {
                                        "arquivo": "calc.py",
                                        "descricao": "Alterado `return a - b` para `return a + b`.",
                                        "achado_relacionado": "P1 calc.py:3",
                                    }
                                ],
                                "comandos_validacao": ["python3 -m unittest -v test_calc.py"],
                                "testes_passaram": True,
                                "pendencias": [],
                            },
                        )

                    tc_id, fn_name, fn_args = tc
                    chunks = [
                        {
                            "id": f"cmpl-{passo}",
                            "object": "chat.completion.chunk",
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {
                                        "role": "assistant",
                                        "tool_calls": [
                                            {
                                                "index": 0,
                                                "id": tc_id,
                                                "type": "function",
                                                "function": {
                                                    "name": fn_name,
                                                    "arguments": json.dumps(fn_args),
                                                },
                                            }
                                        ],
                                    },
                                    "finish_reason": None,
                                }
                            ],
                        },
                        {
                            "id": f"cmpl-{passo}",
                            "object": "chat.completion.chunk",
                            "choices": [
                                {"index": 0, "delta": {}, "finish_reason": "tool_calls"}
                            ],
                            "usage": {
                                "prompt_tokens": 20,
                                "completion_tokens": 10,
                                "total_tokens": 30,
                            },
                        },
                    ]
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    for chunk in chunks:
                        self.wfile.write(
                            f"data: {json.dumps(chunk)}\n\n".encode("utf-8")
                        )
                    self.wfile.write(b"data: [DONE]\n\n")

            srv = HTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()

            try:
                resultado = asyncio.run(
                    agente_revisao.executar_revisao_e_correcao(
                        workspace=ws,
                        destino=agente_revisao.DestinoModelo(
                            backend="openai_local",
                            model="mock-revisor",
                            base_url=f"http://127.0.0.1:{port}/v1",
                        ),
                        aplicar_correcoes=True,
                    )
                )
            finally:
                srv.shutdown()

            self.assertFalse(resultado.revisao.aprovado)
            self.assertEqual(len(resultado.revisao.achados), 1)
            self.assertEqual(resultado.revisao.achados[0].severidade, "P1")
            self.assertIsNotNone(resultado.correcao)
            assert resultado.correcao is not None
            self.assertTrue(resultado.correcao.testes_passaram)

            # Verifica que o arquivo foi corrigido no disco e o unittest passou no sandbox
            self.assertIn("return a + b", calc.read_text(encoding="utf-8"))
            self.assertEqual(
                resultado.auditoria_revisao.arquivos_modificados,
                [],
                "Fase de revisão nunca pode gravar arquivos.",
            )
            self.assertIn("edit_file", resultado.auditoria_correcao.arquivos_modificados)
            self.assertFalse(
                resultado.auditoria_correcao.validacao_pendente,
                f"auditoria={resultado.auditoria_correcao!r} mensagens={estado['mensagens']!r}",
            )
            self.assertEqual(
                resultado.auditoria_correcao.comandos_validacao_executados,
                ["python3 -m unittest -v test_calc.py"],
            )
            self.assertTrue(
                any("OK" in out for out in resultado.auditoria_correcao.comandos_executados),
                f"Esperava saída com 'OK', obtido: {resultado.auditoria_correcao.comandos_executados}",
            )
            # Confirma que a tentativa de `rm -rf /` (passo 5 -> resposta vista no passo 6) foi bloqueada
            conteudo_pos_rm = json.dumps(estado["mensagens"][5], ensure_ascii=False)
            self.assertIn("bloqueado", conteudo_pos_rm.lower())
            self.assertGreater(resultado.uso_revisao.get("total_tokens", 0), 0)
            self.assertGreater(resultado.uso_correcao.get("total_tokens", 0), 0)


if __name__ == "__main__":
    unittest.main()
