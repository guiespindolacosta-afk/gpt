"""Agente de revisão e correção com o Google Antigravity SDK.

Executa um fluxo em duas etapas sobre um repositório/workspace local:
1. Revisão (somente leitura): inspeciona diff Git e arquivos do workspace e gera
   um ``RelatorioRevisao`` estruturado com achados classificados (P0-P3).
2. Correção e validação (opcional, com políticas restritas e sandbox de SO):
   aplica correções mínimas para os achados encontrados, roda comandos seguros de
   validação (como ``pytest`` ou ``py_compile``) e devolve ``RelatorioCorrecao``.

Funciona com Gemini (Google AI Studio via ``GEMINI_API_KEY``), Gemini Enterprise
Agent Platform (Vertex AI) ou um servidor local compatível com OpenAI
(``LocalOpenAIAgentConfig``, ex.: Ollama ou LM Studio).
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
import json
import logging
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from typing import Any, Literal

from google.antigravity import (
    Agent,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
    types,
)
from google.antigravity.hooks import hooks, policy
from pydantic import BaseModel, Field

Severidade = Literal["P0", "P1", "P2", "P3"]
BackendModelo = Literal["gemini", "vertex", "openai_local"]

PASTAS_IGNORADAS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        "_skbuild",
        "build",
    }
)
LIMITE_DIFF_CHARS = 40_000
REF_SEGURA_RE = re.compile(r"^[A-Za-z0-9._/~^@{}]+$")
METACARACTERES_SHELL = (";", "&", "||", "|", "`", "$(", "${", "\n", "\r", ">", "<")
COMANDOS_PERIGOSOS = frozenset(
    {
        "rm",
        "rmdir",
        "sudo",
        "su",
        "doas",
        "dd",
        "mkfs",
        "chmod",
        "chown",
        "curl",
        "wget",
        "nc",
        "ncat",
        "ssh",
        "scp",
        "rsync",
    }
)
SUBCOMANDOS_GIT_PERIGOSOS = frozenset(
    {
        "push",
        "reset",
        "clean",
        "rebase",
        "checkout",
        "switch",
        "merge",
        "cherry-pick",
        "branch",
        "tag",
        "remote",
        "config",
        "fetch",
        "pull",
    }
)
SUBCOMANDOS_GIT_LEITURA = frozenset({"status", "diff", "show", "log", "rev-parse"})
MODULOS_PYTHON_SEGUROS = frozenset(
    {"pytest", "unittest", "py_compile", "compileall", "ruff", "mypy"}
)
EXECUTAVEIS_SEGUROS = frozenset({"pytest", "python", "python3", "uv", "ruff", "mypy", "git"})


class AchadoRevisao(BaseModel):
    """Defeito concreto identificado durante a revisão."""

    severidade: Severidade = Field(
        description="P0 crítico, P1 urgente, P2 normal, P3 baixo impacto."
    )
    arquivo: str = Field(description="Caminho relativo ao workspace.")
    linha: int | None = Field(default=None, description="Linha aproximada do problema.")
    descricao: str = Field(description="O que está errado ou vulnerável.")
    cenario_impacto: str = Field(description="Como o erro se manifesta na prática.")
    sugestao: str = Field(description="Correção mínima recomendada.")


class RelatorioRevisao(BaseModel):
    """Saída estruturada da etapa de revisão em modo somente leitura."""

    resumo: str = Field(description="Síntese objetiva do estado das alterações.")
    aprovado: bool = Field(
        description="True somente se não houver defeitos relevantes a corrigir."
    )
    arquivos_analisados: list[str] = Field(default_factory=list)
    achados: list[AchadoRevisao] = Field(default_factory=list)


class CorrecaoAplicada(BaseModel):
    """Alteração aplicada na etapa de correção."""

    arquivo: str
    descricao: str
    achado_relacionado: str


class RelatorioCorrecao(BaseModel):
    """Saída estruturada da etapa de correção e validação."""

    resumo: str
    correcoes: list[CorrecaoAplicada] = Field(default_factory=list)
    comandos_validacao: list[str] = Field(default_factory=list)
    testes_passaram: bool
    pendencias: list[str] = Field(default_factory=list)


@dataclass
class DestinoModelo:
    """Parâmetros de conexão ao modelo (Gemini, Vertex AI ou OpenAI local)."""

    backend: BackendModelo = "gemini"
    model: str | None = None
    api_key: str | None = None
    project: str | None = None
    location: str | None = None
    base_url: str | None = None


@dataclass
class AuditoriaExecucao:
    """Registro em memória das chamadas de ferramenta e bloqueios de segurança."""

    fase: str
    eventos: list[dict[str, Any]] = field(default_factory=list)
    arquivos_modificados: list[str] = field(default_factory=list)
    comandos_executados: list[str] = field(default_factory=list)
    comandos_validacao_executados: list[str] = field(default_factory=list)
    validacao_pendente: bool = False
    tentativas_bloqueadas: list[str] = field(default_factory=list)
    _comandos_em_curso: dict[str, str] = field(default_factory=dict, repr=False)


@dataclass
class ResultadoPipeline:
    """Resultado completo da execução de revisão (e correção, se habilitada)."""

    revisao: RelatorioRevisao
    correcao: RelatorioCorrecao | None = None
    uso_revisao: dict[str, int] = field(default_factory=dict)
    uso_correcao: dict[str, int] = field(default_factory=dict)
    sandbox_disponivel: bool | None = None
    auditoria_revisao: AuditoriaExecucao | None = None
    auditoria_correcao: AuditoriaExecucao | None = None


def _nome_ferramenta(nome: types.BuiltinTools | str) -> str:
    return nome.value if isinstance(nome, types.BuiltinTools) else str(nome)


def _resolver_no_workspace(workspace: Path, caminho: str) -> Path:
    raiz = workspace.resolve()
    candidato = Path(caminho)
    alvo = (candidato if candidato.is_absolute() else raiz / candidato).resolve()
    if not alvo.is_relative_to(raiz):
        raise ValueError(f"Caminho fora do workspace permitido: {caminho!r}")
    return alvo


def _extrair_comando(args: dict[str, Any]) -> str:
    return str(
        args.get("CommandLine")
        or args.get("command_line")
        or args.get("command")
        or ""
    ).strip()


def _executavel_permitido(token: str) -> str | None:
    """Normaliza o executável quando for comando simples ou o próprio sys.executable."""
    if token == sys.executable:
        return Path(token).name
    if "/" in token or "\\" in token:
        return None
    return token if token in EXECUTAVEIS_SEGUROS else None


def comando_perigoso(args: dict[str, Any]) -> bool:
    """Retorna True para comandos destrutivos, encadeamento shell ou BypassSandbox."""
    if args.get("BypassSandbox"):
        return True
    cmd = _extrair_comando(args)
    if not cmd:
        return True
    if any(meta in cmd for meta in METACARACTERES_SHELL):
        return True
    if cmd.endswith("&"):
        return True
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return True
    if not tokens:
        return True

    base = Path(tokens[0]).name
    if base in COMANDOS_PERIGOSOS:
        return True
    if base == "git":
        opcoes_git_proibidas = (
            "-c",
            "-C",
            "--exec",
            "--exec-path",
            "--upload-pack",
            "--output",
            "--ext-diff",
            "--textconv",
            "--git-dir",
            "--work-tree",
            "--config-env",
        )
        sub_idx = next(
            (i for i, t in enumerate(tokens[1:], start=1) if not t.startswith("-")),
            len(tokens),
        )
        sub = tokens[sub_idx] if sub_idx < len(tokens) else ""
        opcoes_globais = tokens[1:sub_idx]
        if any(t.startswith(("-c", "-C")) for t in opcoes_globais):
            return True
        if sub in SUBCOMANDOS_GIT_PERIGOSOS or any(
            t in opcoes_git_proibidas
            or any(t.startswith(f"{opt}=") for opt in opcoes_git_proibidas if opt.startswith("--"))
            for t in tokens[1:]
        ):
            return True
    return False


def _classificar_comando_correcao(
    cmd: str,
) -> Literal["validacao", "inspecao", "nao_permitido"]:
    """Classifica comando permitido entre validação real ou inspeção somente leitura."""
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return "nao_permitido"
    if not tokens:
        return "nao_permitido"

    executavel = _executavel_permitido(tokens[0])
    if executavel is None:
        return "nao_permitido"

    if executavel in ("pytest", "ruff", "mypy"):
        return "validacao"

    if executavel in ("python", "python3"):
        if len(tokens) >= 3 and tokens[1] == "-m" and tokens[2] in MODULOS_PYTHON_SEGUROS:
            return "validacao"
        return "nao_permitido"

    if executavel == "uv":
        if len(tokens) < 3 or tokens[1] != "run":
            return "nao_permitido"
        flags_uv_seguras = {"--no-sync", "--offline", "--quiet", "-q", "--isolated"}
        idx = 2
        while idx < len(tokens) and tokens[idx].startswith("-"):
            if tokens[idx] not in flags_uv_seguras:
                return "nao_permitido"
            idx += 1
        if idx >= len(tokens):
            return "nao_permitido"
        alvo = tokens[idx]
        if alvo in ("pytest", "ruff", "mypy"):
            return "validacao"
        if alvo in ("python", "python3") and idx + 2 < len(tokens) and tokens[idx + 1] == "-m":
            if tokens[idx + 2] in MODULOS_PYTHON_SEGUROS:
                return "validacao"
        return "nao_permitido"

    if executavel == "git":
        sub = next((t for t in tokens[1:] if not t.startswith("-")), "")
        return "inspecao" if sub in SUBCOMANDOS_GIT_LEITURA else "nao_permitido"

    return "nao_permitido"


def eh_comando_validacao(cmd: str) -> bool:
    """Retorna True apenas para comandos de teste, lint, typecheck ou compilação."""
    if comando_perigoso({"CommandLine": cmd}):
        return False
    return _classificar_comando_correcao(cmd) == "validacao"


def comando_seguro_correcao(
    args: dict[str, Any], workspace: Path | None = None
) -> bool:
    """Allowlist estrita para comandos de teste, lint e inspeção Git na fase de correção."""
    if comando_perigoso(args):
        return False
    if workspace is not None and args.get("Cwd"):
        try:
            _resolver_no_workspace(workspace, str(args["Cwd"]))
        except ValueError:
            return False
    return _classificar_comando_correcao(_extrair_comando(args)) in (
        "validacao",
        "inspecao",
    )


def criar_ferramentas_inspecao(workspace: Path) -> list[Any]:
    """Cria ferramentas customizadas somente leitura presas ao workspace."""
    raiz = workspace.resolve()

    def listar_arquivos_workspace(subpasta: str = ".", limite: int = 200) -> str:
        """Lista arquivos do workspace ignorando pastas temporárias ou de dependências.

        Args:
            subpasta: Caminho relativo dentro do workspace (padrão ".").
            limite: Quantidade máxima de caminhos retornados (entre 1 e 500).
        """
        try:
            alvo = _resolver_no_workspace(raiz, subpasta)
        except ValueError as erro:
            return str(erro)
        if not alvo.is_dir():
            return f"Diretório não encontrado: {subpasta}"

        teto = max(1, min(limite, 500))
        itens: list[str] = []
        for caminho in sorted(alvo.rglob("*")):
            if not caminho.is_file():
                continue
            rel = caminho.relative_to(raiz)
            if any(parte in PASTAS_IGNORADAS for parte in rel.parts):
                continue
            itens.append(rel.as_posix())
            if len(itens) >= teto:
                break
        if not itens:
            return "Nenhum arquivo encontrado."
        return "\n".join(itens)

    def inspecionar_git(modo: str = "working-tree", base: str = "HEAD") -> str:
        """Inspeciona o estado e o diff Git do workspace em modo somente leitura.

        Args:
            modo: Um de "working-tree", "staged", "commit" ou "branch-diff".
            base: Referência Git (ex.: "HEAD", "main") usada em "commit" e "branch-diff".
        """
        modos_validos = {"working-tree", "staged", "commit", "branch-diff"}
        if modo not in modos_validos:
            return f"Modo inválido: {modo!r}. Use um de: {sorted(modos_validos)}"
        if not base or base.startswith("-") or not REF_SEGURA_RE.match(base):
            return f"Referência Git inválida: {base!r}"

        def _git(*cmd_args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["git", "-c", "core.fsmonitor=false", *cmd_args],
                cwd=raiz,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                check=False,
            )

        check_repo = _git("rev-parse", "--is-inside-work-tree")
        if check_repo.returncode != 0:
            return "O workspace atual não é um repositório Git."

        blocos: list[str] = []
        if modo == "working-tree":
            st = _git("status", "--short")
            diff_unstaged = _git("diff", "--no-ext-diff", "--no-textconv")
            diff_staged = _git("diff", "--no-ext-diff", "--no-textconv", "--cached")
            blocos.append(f"## git status --short\n{st.stdout or '(limpo)'}")
            blocos.append(f"## git diff (unstaged)\n{diff_unstaged.stdout or '(vazio)'}")
            blocos.append(f"## git diff --cached (staged)\n{diff_staged.stdout or '(vazio)'}")
        elif modo == "staged":
            diff_staged = _git("diff", "--no-ext-diff", "--no-textconv", "--cached")
            blocos.append(f"## git diff --cached\n{diff_staged.stdout or '(vazio)'}")
        elif modo == "commit":
            show = _git(
                "show", "--no-ext-diff", "--no-textconv", "--stat", "--patch", base
            )
            if show.returncode != 0:
                return f"Erro ao consultar commit {base}: {show.stderr.strip()}"
            blocos.append(show.stdout)
        elif modo == "branch-diff":
            diff = _git("diff", "--no-ext-diff", "--no-textconv", f"{base}...HEAD")
            if diff.returncode != 0:
                return f"Erro ao comparar {base}...HEAD: {diff.stderr.strip()}"
            blocos.append(diff.stdout or "(sem diferenças)")

        saida = "\n\n".join(blocos)
        if len(saida) > LIMITE_DIFF_CHARS:
            return (
                saida[:LIMITE_DIFF_CHARS]
                + f"\n\n[Saída truncada em {LIMITE_DIFF_CHARS} caracteres; use view_file nos arquivos específicos.]"
            )
        return saida

    return [listar_arquivos_workspace, inspecionar_git]


def criar_politicas_revisao() -> list[policy.Policy]:
    """Política estritamente somente leitura para a etapa de revisão."""
    return [
        policy.deny_all(),
        policy.allow(types.BuiltinTools.VIEW_FILE.value),
        policy.allow(types.BuiltinTools.FINISH.value),
        policy.allow("listar_arquivos_workspace"),
        policy.allow("inspecionar_git"),
    ]


def criar_politicas_correcao(workspace: Path) -> list[policy.Policy]:
    """Política de menor privilégio para a etapa de correção e testes."""
    raiz = workspace.resolve()
    return [
        policy.deny_all(),
        policy.allow(types.BuiltinTools.VIEW_FILE.value),
        policy.allow(types.BuiltinTools.EDIT_FILE.value),
        policy.allow(types.BuiltinTools.CREATE_FILE.value),
        policy.allow(types.BuiltinTools.FINISH.value),
        policy.allow("listar_arquivos_workspace"),
        policy.allow("inspecionar_git"),
        policy.deny(
            types.BuiltinTools.RUN_COMMAND.value,
            when=comando_perigoso,
            name="bloquear_comandos_perigosos",
            reason="Comando bloqueado pela política de segurança.",
        ),
        policy.allow(
            types.BuiltinTools.RUN_COMMAND.value,
            when=lambda args: comando_seguro_correcao(args, workspace=raiz),
            name="permitir_apenas_validacao",
        ),
    ]


def criar_hooks_auditoria(
    auditoria: AuditoriaExecucao,
    workspace: Path,
    *,
    exigir_validacao_apos_edicao: bool = False,
) -> list[Any]:
    """Cria hooks de isolamento de caminhos, auditoria e verificação pós-edição."""
    raiz = workspace.resolve()

    @hooks.pre_tool_call_decide
    async def guarda_e_auditoria_pre(tc: types.ToolCall) -> types.HookResult:
        nome = _nome_ferramenta(tc.name)
        for chave in ("AbsolutePath", "TargetFile", "Cwd"):
            valor = tc.args.get(chave)
            if valor:
                try:
                    alvo = _resolver_no_workspace(raiz, str(valor))
                except ValueError as erro:
                    motivo = f"[{auditoria.fase}] {erro}"
                    auditoria.tentativas_bloqueadas.append(f"{nome}: {motivo}")
                    return types.HookResult(allow=False, message=motivo)
                # Escrever em .git/ (config, hooks) faria o git executar comandos
                # nos passos seguintes, inclusive fora do sandbox no workflow.
                if nome in (
                    types.BuiltinTools.EDIT_FILE.value,
                    types.BuiltinTools.CREATE_FILE.value,
                ) and ".git" in alvo.relative_to(raiz).parts:
                    motivo = f"[{auditoria.fase}] Escrita em .git/ não é permitida: {valor!r}"
                    auditoria.tentativas_bloqueadas.append(f"{nome}: {motivo}")
                    return types.HookResult(allow=False, message=motivo)
        if nome == types.BuiltinTools.RUN_COMMAND.value:
            if tc.args.get("BypassSandbox"):
                motivo = "BypassSandbox não é permitido."
                auditoria.tentativas_bloqueadas.append(f"{nome}: {motivo}")
                return types.HookResult(allow=False, message=motivo)
            auditoria._comandos_em_curso[tc.id or "__ultimo__"] = _extrair_comando(tc.args)
        return types.HookResult(allow=True)

    @hooks.post_tool_call
    async def auditoria_pos(res: types.ToolResult) -> None:
        nome = _nome_ferramenta(res.name)
        cmd_executado = (
            auditoria._comandos_em_curso.pop(res.id or "__ultimo__", "")
            if nome == types.BuiltinTools.RUN_COMMAND.value
            else ""
        )
        auditoria.eventos.append(
            {
                "ferramenta": nome,
                "erro": res.error,
            }
        )
        if res.error:
            return
        if nome in (
            types.BuiltinTools.EDIT_FILE.value,
            types.BuiltinTools.CREATE_FILE.value,
        ):
            auditoria.arquivos_modificados.append(nome)
            auditoria.validacao_pendente = True
        elif nome == types.BuiltinTools.RUN_COMMAND.value:
            bruto = getattr(res.result, "output", res.result)
            auditoria.comandos_executados.append(str(bruto or "")[:500])
            if eh_comando_validacao(cmd_executado):
                auditoria.comandos_validacao_executados.append(cmd_executado)
                auditoria.validacao_pendente = False

    @hooks.on_tool_error
    async def orientar_erro_ferramenta(exc: Exception) -> str | None:
        if isinstance(exc, (FileNotFoundError, PermissionError, ValueError)):
            return (
                f"Falha na ferramenta ({type(exc).__name__}): {exc}. "
                "Verifique caminhos relativos ao workspace e os argumentos permitidos."
            )
        return None

    lista_hooks: list[Any] = [
        guarda_e_auditoria_pre,
        auditoria_pos,
        orientar_erro_ferramenta,
    ]

    if exigir_validacao_apos_edicao:

        @hooks.stop
        async def exigir_testes_apos_correcao(
            data: types.StopArgs,
        ) -> types.StopHookResult:
            if (
                data.stop_reason == types.StopReason.UNSPECIFIED
                and not data.error_message
                and data.continuation_count == 0
                and auditoria.validacao_pendente
            ):
                return types.StopHookResult(
                    decision=types.StopDecision.CONTINUE,
                    reason=(
                        "Arquivos foram modificados após a última validação (ou nenhum "
                        "comando de validação foi executado ainda). Rode os testes ou "
                        "verificações pertinentes (ex.: pytest, unittest ou py_compile) "
                        "via run_command antes de finalizar."
                    ),
                )
            return types.StopHookResult(decision=types.StopDecision.ALLOW_STOP)

        lista_hooks.append(exigir_testes_apos_correcao)

    return lista_hooks


def _construir_config(
    *,
    destino: DestinoModelo,
    workspace: Path,
    instrucoes: str,
    capacidades: types.CapabilitiesConfig,
    ferramentas: list[Any],
    politicas: list[policy.Policy],
    lista_hooks: list[Any],
    schema_resposta: type[BaseModel],
    budget: types.BudgetConfig,
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    comuns: dict[str, Any] = {
        "system_instructions": types.TemplatedSystemInstructions(identity=instrucoes),
        "capabilities": capacidades,
        "tools": ferramentas,
        "policies": politicas,
        "hooks": lista_hooks,
        "workspaces": [str(workspace.resolve())],
        "response_schema": schema_resposta,
        "budget_config": budget,
        "compaction_config": types.CompactionConfig(token_threshold=60_000),
        "retry_config": types.RetryConfig(
            api_retry=types.ModelAPIRetryConfig(max_retries=3),
            model_output_retry=types.ModelOutputRetryConfig(max_retries=3),
        ),
    }

    if destino.backend == "openai_local":
        return LocalOpenAIAgentConfig(
            model=destino.model or "gemma4:26b",
            base_url=destino.base_url or "http://localhost:11434/v1",
            **comuns,
        )

    extras: dict[str, Any] = {}
    if destino.model is not None:
        extras["model"] = destino.model
    if destino.api_key is not None:
        extras["api_key"] = destino.api_key
    if destino.backend == "vertex":
        extras["vertex"] = True
        if destino.project is not None:
            extras["project"] = destino.project
        if destino.location is not None:
            extras["location"] = destino.location
    return LocalAgentConfig(**comuns, **extras)


def criar_config_revisao(
    *,
    workspace: Path,
    destino: DestinoModelo,
    auditoria: AuditoriaExecucao,
    max_model_calls: int = 20,
    max_tool_calls: int = 40,
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    """Configuração do agente revisor (somente leitura)."""
    instrucoes = (
        "Você é um engenheiro revisor sênior operando em modo ESTRITAMENTE SOMENTE LEITURA.\n"
        "Objetivo: inspecionar o código e as mudanças do workspace, identificar bugs reais, "
        "regressões, problemas de segurança ou testes ausentes, e devolver um RelatorioRevisao "
        "preciso com arquivo, linha, cenário de impacto e correção sugerida.\n"
        "Regras:\n"
        "- Comece listando os arquivos ou inspecionando o diff Git com inspecionar_git.\n"
        "- Leia o contexto completo dos arquivos suspeitos com view_file antes de concluir.\n"
        "- Aponte apenas problemas concretos e verificáveis (P0-P3); não invente arquivos ou linhas.\n"
        "- Não tente editar arquivos nem executar comandos shell.\n"
        "- Responda em português do Brasil usando o schema estruturado final."
    )
    capacidades = types.CapabilitiesConfig(
        enable_subagents=False,
        enabled_tools=[
            types.BuiltinTools.VIEW_FILE,
            types.BuiltinTools.FINISH,
        ],
    )
    return _construir_config(
        destino=destino,
        workspace=workspace,
        instrucoes=instrucoes,
        capacidades=capacidades,
        ferramentas=criar_ferramentas_inspecao(workspace),
        politicas=criar_politicas_revisao(),
        lista_hooks=criar_hooks_auditoria(
            auditoria, workspace, exigir_validacao_apos_edicao=False
        ),
        schema_resposta=RelatorioRevisao,
        budget=types.BudgetConfig(
            max_model_calls=max_model_calls,
            max_tool_calls=max_tool_calls,
            max_total_tokens=200_000,
        ),
    )


def sandbox_so_suportado(proc_root: Path = Path("/proc/sys/kernel")) -> bool:
    """Verifica se o kernel atual permite o sandbox de SO do localharness."""
    if sys.platform.startswith("linux"):
        apparmor = proc_root / "apparmor_restrict_unprivileged_userns"
        try:
            if apparmor.is_file() and apparmor.read_text(encoding="utf-8").strip() == "1":
                return False
        except OSError:
            pass
        userns_clone = proc_root / "unprivileged_userns_clone"
        try:
            if userns_clone.is_file() and userns_clone.read_text(encoding="utf-8").strip() == "0":
                return False
        except OSError:
            pass
    return True


def criar_config_correcao(
    *,
    workspace: Path,
    destino: DestinoModelo,
    auditoria: AuditoriaExecucao,
    max_model_calls: int = 25,
    max_tool_calls: int = 60,
    enable_sandbox: bool | None = None,
) -> LocalAgentConfig | LocalOpenAIAgentConfig:
    """Configuração do agente corretor (edição confinada ao workspace + testes em sandbox)."""
    usar_sandbox = sandbox_so_suportado() if enable_sandbox is None else enable_sandbox
    instrucoes = (
        "Você é um engenheiro responsável por corrigir os defeitos encontrados na revisão.\n"
        "Regras:\n"
        "- Faça apenas alterações mínimas e cirúrgicas nos arquivos do workspace.\n"
        "- Leia cada arquivo alvo com view_file antes de editar.\n"
        "- Após corrigir, execute comandos de validação permitidos (ex.: pytest, python3 -m py_compile) "
        "via run_command para confirmar que as correções funcionam.\n"
        "- Nunca tente contornar o sandbox nem executar comandos destrutivos ou de rede.\n"
        "- Responda em português do Brasil usando o schema estruturado final."
    )
    capacidades = types.CapabilitiesConfig(
        enable_subagents=False,
        enabled_tools=[
            types.BuiltinTools.VIEW_FILE,
            types.BuiltinTools.EDIT_FILE,
            types.BuiltinTools.CREATE_FILE,
            types.BuiltinTools.RUN_COMMAND,
            types.BuiltinTools.FINISH,
        ],
        run_command_config=types.RunCommandConfig(
            enable_sandbox=usar_sandbox,
            timeout_seconds=120.0,
        ),
    )
    return _construir_config(
        destino=destino,
        workspace=workspace,
        instrucoes=instrucoes,
        capacidades=capacidades,
        ferramentas=criar_ferramentas_inspecao(workspace),
        politicas=criar_politicas_correcao(workspace),
        lista_hooks=criar_hooks_auditoria(
            auditoria, workspace, exigir_validacao_apos_edicao=True
        ),
        schema_resposta=RelatorioCorrecao,
        budget=types.BudgetConfig(
            max_model_calls=max_model_calls,
            max_tool_calls=max_tool_calls,
            max_total_tokens=250_000,
        ),
    )


def _resumir_uso(usage: types.UsageMetadata | None) -> dict[str, int]:
    if usage is None:
        return {}
    return {
        "prompt_tokens": int(usage.prompt_token_count or 0),
        "output_tokens": int(usage.candidates_token_count or 0),
        "thoughts_tokens": int(usage.thoughts_token_count or 0),
        "total_tokens": int(usage.total_token_count or 0),
    }


async def executar_revisao_e_correcao(
    *,
    workspace: Path,
    alvo_revisao: str = "Revise as alterações pendentes no workspace (working-tree).",
    destino: DestinoModelo | None = None,
    aplicar_correcoes: bool = True,
    max_model_calls: int = 25,
    max_tool_calls: int = 60,
    enable_sandbox: bool | None = None,
) -> ResultadoPipeline:
    """Executa a etapa de revisão e, se houver achados e permitido, a etapa de correção."""
    destino_efetivo = destino or DestinoModelo()
    raiz = workspace.resolve()

    auditoria_rev = AuditoriaExecucao(fase="revisao")
    cfg_rev = criar_config_revisao(
        workspace=raiz,
        destino=destino_efetivo,
        auditoria=auditoria_rev,
        max_model_calls=max_model_calls,
        max_tool_calls=max_tool_calls,
    )

    async with Agent(cfg_rev) as agente_rev:
        resp_rev = await agente_rev.chat(alvo_revisao)
        dados_rev = await resp_rev.structured_output()
        if isinstance(dados_rev, dict):
            relatorio_rev = RelatorioRevisao.model_validate(dados_rev)
        else:
            texto_rev = await resp_rev.text()
            relatorio_rev = RelatorioRevisao(
                resumo=texto_rev or "Sem resposta estruturada do revisor.",
                aprovado=False,
            )
        uso_rev = _resumir_uso(agente_rev.conversation.total_usage)

    if not aplicar_correcoes or not relatorio_rev.achados:
        return ResultadoPipeline(
            revisao=relatorio_rev,
            correcao=None,
            uso_revisao=uso_rev,
            auditoria_revisao=auditoria_rev,
        )

    auditoria_cor = AuditoriaExecucao(fase="correcao")
    usar_sandbox = sandbox_so_suportado() if enable_sandbox is None else enable_sandbox
    cfg_cor = criar_config_correcao(
        workspace=raiz,
        destino=destino_efetivo,
        auditoria=auditoria_cor,
        max_model_calls=max_model_calls,
        max_tool_calls=max_tool_calls,
        enable_sandbox=usar_sandbox,
    )
    prompt_correcao = (
        "Corrija os seguintes achados identificados na revisão e valide com testes:\n\n"
        + json.dumps(relatorio_rev.model_dump(), ensure_ascii=False, indent=2)
    )

    async with Agent(cfg_cor) as agente_cor:
        sandbox_ok = (
            bool(agente_cor.sandbox_status and agente_cor.sandbox_status.available)
            if usar_sandbox
            else False
        )
        resp_cor = await agente_cor.chat(prompt_correcao)
        dados_cor = await resp_cor.structured_output()
        if isinstance(dados_cor, dict):
            relatorio_cor = RelatorioCorrecao.model_validate(dados_cor)
        else:
            texto_cor = await resp_cor.text()
            relatorio_cor = RelatorioCorrecao(
                resumo=texto_cor or "Sem resposta estruturada do corretor.",
                testes_passaram=False,
                pendencias=["O agente não retornou o schema estruturado final."],
            )
        uso_cor = _resumir_uso(agente_cor.conversation.total_usage)

    return ResultadoPipeline(
        revisao=relatorio_rev,
        correcao=relatorio_cor,
        uso_revisao=uso_rev,
        uso_correcao=uso_cor,
        sandbox_disponivel=sandbox_ok,
        auditoria_revisao=auditoria_rev,
        auditoria_correcao=auditoria_cor,
    )


def _validar_credenciais(destino: DestinoModelo) -> str | None:
    if destino.backend == "gemini":
        if not (destino.api_key or os.environ.get("GEMINI_API_KEY")):
            return (
                "GEMINI_API_KEY não encontrada. Gere uma chave no Google AI Studio "
                "(https://aistudio.google.com/app/api-keys) e defina GEMINI_API_KEY "
                "no ambiente (ou passe --api-key), ou use --backend openai_local."
            )
    elif destino.backend == "vertex":
        if not (destino.api_key or (destino.project and destino.location)):
            return (
                "Para Vertex AI, informe --api-key (Express Mode) ou "
                "--project e --location com ADC (gcloud auth application-default login)."
            )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Agente de revisão e correção com o Google Antigravity SDK."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Diretório raiz do projeto a revisar (padrão: diretório atual).",
    )
    parser.add_argument(
        "--prompt",
        default="Revise as alterações pendentes no workspace (working-tree) e aponte bugs ou riscos concretos.",
        help="Escopo ou instrução específica de revisão.",
    )
    parser.add_argument(
        "--somente-revisao",
        action="store_true",
        help="Executa apenas a etapa de revisão em modo somente leitura.",
    )
    parser.add_argument(
        "--backend",
        choices=("gemini", "vertex", "openai_local"),
        default="gemini",
        help="Provedor de modelo (padrão: gemini).",
    )
    parser.add_argument("--model", default=None, help="Identificador explícito do modelo.")
    parser.add_argument("--api-key", default=None, help="Chave de API (opcional se usar env).")
    parser.add_argument("--project", default=None, help="Projeto GCP (Vertex AI Standard Mode).")
    parser.add_argument("--location", default=None, help="Região GCP (Vertex AI Standard Mode).")
    parser.add_argument(
        "--base-url",
        default=None,
        help="URL base OpenAI-compatível para --backend openai_local (padrão: http://localhost:11434/v1).",
    )
    parser.add_argument("--max-model-calls", type=int, default=25)
    parser.add_argument("--max-tool-calls", type=int, default=60)
    parser.add_argument("--verbose", action="store_true", help="Ativa logs INFO do SDK.")
    args = parser.parse_args(argv)

    if args.verbose:
        logging.basicConfig(level=logging.INFO)
        logging.getLogger("google.antigravity").setLevel(logging.INFO)

    destino = DestinoModelo(
        backend=args.backend,
        model=args.model,
        api_key=args.api_key,
        project=args.project,
        location=args.location,
        base_url=args.base_url,
    )
    erro_credencial = _validar_credenciais(destino)
    if erro_credencial:
        print(f"Erro de configuração: {erro_credencial}", file=sys.stderr)
        return 2

    resultado = asyncio.run(
        executar_revisao_e_correcao(
            workspace=args.workspace,
            alvo_revisao=args.prompt,
            destino=destino,
            aplicar_correcoes=not args.somente_revisao,
            max_model_calls=args.max_model_calls,
            max_tool_calls=args.max_tool_calls,
        )
    )

    saida = {
        "revisao": resultado.revisao.model_dump(),
        "correcao": resultado.correcao.model_dump() if resultado.correcao else None,
        "uso_revisao": resultado.uso_revisao,
        "uso_correcao": resultado.uso_correcao,
        "sandbox_disponivel": resultado.sandbox_disponivel,
    }
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
