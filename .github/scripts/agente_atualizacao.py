"""Agente de atualização: confere as fontes oficiais e propõe as mudanças num PR.

O Gemini (SDK google-genai) lê o catálogo de skills e o README, consulta as fontes
no GitHub e na web e edita só os arquivos de documentação, usando as ferramentas
definidas aqui. Todo o resto é feito por este script, e não pelo modelo: criar a
branch, validar, abrir o PR e registrar na Ponte do Notion. Assim as regras do
AGENTS.md (nunca push na main, configurações só com o Guilherme) valem mesmo se o
modelo errar.

Roda toda semana no GitHub Actions (.github/workflows/agente-atualizacao.yml) e também
no computador, a partir da raiz do repositório:

    python .github/scripts/agente_atualizacao.py --teste   # edita, mas não cria PR
    python .github/scripts/agente_atualizacao.py           # edita, cria PR e registra

Precisa de Python 3.10+, `pip install google-genai`, do `gh` autenticado e de
GEMINI_API_KEY (chave do Google AI Studio). NOTION_TOKEN é opcional: sem ele, o
registro na Ponte é pulado.
"""

import argparse
import datetime
import html
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from pydantic import BaseModel, Field

RAIZ = Path(__file__).resolve().parents[2]
PREFIXO_BRANCH = "gemini/atualizacao-"
# Página "Ponte Claude ↔ Codex" no Notion (ver AGENTS.md).
PONTE_ID = "418d0d90dabf81678935e234b8d2961c"
# Únicos caminhos que o agente pode editar. Configurações (.mcp.json, .codex/,
# .github/) ficam só como sugestão no PR, porque mudá-las é decisão do Guilherme.
EDITAVEIS = ("README.md", "estudos/")
LIMITE_LEITURA = 60_000  # Caracteres devolvidos por leitura, para não estourar o contexto.

INSTRUCOES = """Você é o agente de atualização semanal deste repositório e responde em português do Brasil.

Objetivo: manter o catálogo e a documentação das integrações Notion, Claude, OpenAI (ChatGPT/Codex),
GitHub e Google Workspace/Gemini alinhados com o que há de melhor e mais atual nas fontes oficiais.

1. Leia AGENTS.md, estudos/agent-skills/catalog.json e a seção "Outros projetos de estudo" do README.md.
2. Para cada repositório citado no catálogo, use consultar_repositorio_github:
   - o repositório foi arquivado, renomeado ou parou de receber commits?
   - os caminhos dos itens selecionados ainda existem? (use o parâmetro caminho)
   Para páginas de documentação, use ler_pagina_web.
3. Procure skills ou integrações oficiais novas, relevantes para Notion, Claude, OpenAI, Gemini ou
   Google Workspace, lendo os READMEs das fontes oficiais. Confira também o upstream openai/gpt-oss.
4. Aplique só mudanças com evidência, pequenas e com a fonte citada. Prefira fontes oficiais a índices
   comunitários. Não copie código de terceiros. Não invente versões, caminhos nem recursos.
5. Atualize "last_checked" do catálogo para {hoje} somente se você de fato conferiu as fontes.
6. Só README.md e arquivos dentro de estudos/ podem ser editados. Mudanças em .mcp.json,
   .codex/config.toml, .github/ ou outros arquivos de configuração vão apenas como sugestão.
7. Mantenha o idioma de cada arquivo: o README em português do Brasil, o catalog.json em inglês.
   Ao editar, reescreva o arquivo inteiro preservando tudo o que não mudou, inclusive a formatação.
8. Se nada precisar mudar, não edite nenhum arquivo.

No final, descreva cada mudança feita (arquivo, o que mudou e a URL da fonte) e as sugestões de configuração."""


class Mudanca(BaseModel):
    arquivo: str
    descricao: str
    fonte: str = Field(description="URL que comprova a mudança.")


class Resumo(BaseModel):
    titulo_pr: str = Field(description="Título curto do PR, em português.")
    resumo: str = Field(description="Uma ou duas frases sobre o que mudou e por quê.")
    mudancas: list[Mudanca]
    sugestoes_config: list[str] = Field(
        description="Mudanças de configuração que só o Guilherme pode aplicar."
    )


# ---------- Ferramentas do agente ----------
# O Gemini chama estas funções sozinho (function calling automático do SDK).
# As docstrings e os tipos viram a descrição que o modelo recebe.


def _caminho_no_repo(caminho: str) -> Path | None:
    alvo = (RAIZ / caminho).resolve()
    if not alvo.is_relative_to(RAIZ) or ".git" in alvo.relative_to(RAIZ).parts:
        return None
    return alvo


def caminho_editavel(caminho: str) -> bool:
    alvo = _caminho_no_repo(caminho)
    if alvo is None:
        return False
    relativo = alvo.relative_to(RAIZ).as_posix()
    return relativo == "README.md" or relativo.startswith("estudos/")


def listar_arquivos(pasta: str) -> str:
    """Lista os arquivos de uma pasta do repositório (recursivo, até 300 itens).

    Args:
        pasta: caminho relativo à raiz do repositório, por exemplo "estudos".
    """
    print(f"  [listar] {pasta}")
    alvo = _caminho_no_repo(pasta)
    if alvo is None or not alvo.is_dir():
        return "Pasta não encontrada no repositório."
    itens = sorted(
        p.relative_to(RAIZ).as_posix()
        for p in alvo.rglob("*")
        if ".git" not in p.relative_to(RAIZ).parts and p.is_file()
    )
    return "\n".join(itens[:300])


def ler_arquivo(caminho: str) -> str:
    """Lê um arquivo de texto do repositório.

    Args:
        caminho: caminho relativo à raiz do repositório, por exemplo "README.md".
    """
    print(f"  [ler] {caminho}")
    alvo = _caminho_no_repo(caminho)
    if alvo is None or not alvo.is_file():
        return "Arquivo não encontrado no repositório."
    try:
        with alvo.open(encoding="utf-8", errors="replace") as arquivo:
            return arquivo.read(LIMITE_LEITURA)
    except OSError as erro:
        return f"Erro ao ler {caminho}: {erro}"


def escrever_arquivo(caminho: str, conteudo: str) -> str:
    """Substitui o conteúdo inteiro de um arquivo. Só README.md e estudos/ são permitidos.

    Args:
        caminho: caminho relativo à raiz do repositório.
        conteudo: o novo conteúdo completo do arquivo.
    """
    if not caminho_editavel(caminho):
        print(f"  [escrever NEGADO] {caminho}")
        return (
            "Negado: só README.md e estudos/ podem ser editados. "
            "Registre mudanças de configuração como sugestão."
        )
    print(f"  [escrever] {caminho}")
    alvo = _caminho_no_repo(caminho)
    assert alvo is not None
    if alvo.is_dir():
        return f"Negado: {caminho} é um diretório, não um arquivo."
    try:
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(conteudo, encoding="utf-8")
    except OSError as erro:
        return f"Erro ao gravar {caminho}: {erro}"
    return "Arquivo gravado."


def _baixar(url: str, aceitar: str = "*/*", autenticar_github: bool = False) -> str:
    cabecalhos = {"User-Agent": "agente-atualizacao", "Accept": aceitar}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    requisicao = urllib.request.Request(url, headers=cabecalhos)
    if autenticar_github and token and url.startswith("https://api.github.com/"):
        requisicao.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(requisicao, timeout=30) as resposta:
        return resposta.read().decode("utf-8", errors="replace")


def consultar_repositorio_github(repositorio: str, caminho: str = "") -> str:
    """Consulta um repositório público no GitHub: situação (arquivado, último commit) e
    conteúdo de uma pasta ou arquivo.

    Args:
        repositorio: no formato "dono/nome", por exemplo "anthropics/skills".
        caminho: opcional; pasta ou arquivo dentro do repositório. Vazio lista a raiz e
            devolve o README.
    """
    print(f"  [github] {repositorio}/{caminho}")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repositorio):
        return f"Formato inválido de repositório: {repositorio!r} (use dono/nome)."
    segmentos = [s for s in caminho.strip("/").split("/") if s]
    if any(s in (".", "..") for s in segmentos):
        return f"Caminho inválido no repositório: {caminho!r}."
    caminho_url = "/".join(urllib.parse.quote(s, safe="") for s in segmentos)
    base = f"https://api.github.com/repos/{repositorio}"
    url_conteudo = f"{base}/contents"
    if caminho_url:
        url_conteudo += f"/{caminho_url}"
    try:
        info = json.loads(_baixar(base, autenticar_github=True))
        situacao = {
            "nome_atual": info.get("full_name"),
            "descricao": info.get("description"),
            "arquivado": info.get("archived"),
            "ultimo_push": info.get("pushed_at"),
            "branch_padrao": info.get("default_branch"),
        }
        conteudo = json.loads(_baixar(url_conteudo, autenticar_github=True))
        if not isinstance(conteudo, list):
            situacao["arquivo"] = _baixar(
                url_conteudo, "application/vnd.github.raw+json", autenticar_github=True
            )[:LIMITE_LEITURA]
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            return f"Não encontrado (404): {repositorio}/{caminho}"
        return f"Erro {erro.code} ao consultar o GitHub."
    except Exception as erro:
        return f"Erro ao consultar o GitHub: {erro}"

    if isinstance(conteudo, list):
        situacao["itens"] = [f"{item['type']}: {item['path']}" for item in conteudo][:200]
        if not segmentos:
            try:
                situacao["readme"] = _baixar(
                    f"{base}/readme", "application/vnd.github.raw+json", autenticar_github=True
                )[:LIMITE_LEITURA]
            except Exception:
                situacao["readme"] = None
    return json.dumps(situacao, ensure_ascii=False)


def ler_pagina_web(url: str) -> str:
    """Baixa uma página web e devolve o texto sem as tags HTML.

    Args:
        url: endereço completo começando com https://.
    """
    print(f"  [web] {url}")
    if not url.startswith("https://"):
        return "Só endereços https:// são aceitos."
    try:
        pagina = _baixar(url)
    except urllib.error.HTTPError as erro:
        return f"Erro {erro.code} ao abrir {url}."
    except Exception as erro:
        return f"Erro ao abrir {url}: {erro}"
    pagina = re.sub(r"(?is)<(script|style).*?</\1>", " ", pagina)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", pagina))
    return re.sub(r"\s+", " ", texto)[:LIMITE_LEITURA]


FERRAMENTAS = [listar_arquivos, ler_arquivo, escrever_arquivo, consultar_repositorio_github, ler_pagina_web]


def executar_agente(hoje: str) -> Resumo:
    from google import genai
    from google.genai import types

    cliente = genai.Client()  # Lê GEMINI_API_KEY do ambiente.
    modelo = os.environ.get("AGENTE_MODELO", "gemini-3.5-flash")

    # 1ª etapa: o modelo trabalha com as ferramentas até terminar.
    trabalho = cliente.models.generate_content(
        model=modelo,
        contents="Faça a atualização semanal agora.",
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCOES.format(hoje=hoje),
            tools=FERRAMENTAS,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=int(os.environ.get("AGENTE_MAX_CHAMADAS", "80"))
            ),
        ),
    )
    relato = trabalho.text or ""
    print("\n" + relato)

    # 2ª etapa: transforma o relato em resumo estruturado para o PR.
    estruturado = cliente.models.generate_content(
        model=modelo,
        contents=f"Converta este relato de trabalho no resumo pedido, sem inventar nada:\n\n{relato}",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Resumo,
        ),
    )
    if isinstance(estruturado.parsed, Resumo):
        return estruturado.parsed
    return Resumo(
        titulo_pr=f"Atualização semanal das fontes ({hoje})",
        resumo=relato[:1000],
        mudancas=[],
        sugestoes_config=[],
    )


# ---------- Git, PR e Notion (feitos pelo script, não pelo modelo) ----------


def rodar(*comando: str, capturar: bool = False, strip: bool = True) -> str:
    resultado = subprocess.run(
        comando, cwd=RAIZ, check=True, text=True, capture_output=capturar
    )
    if not capturar:
        return ""
    return resultado.stdout.strip() if strip else resultado.stdout


def arquivos_alterados() -> list[str]:
    # -z: nomes sem aspas nem escapes (acentos, espaços) e separados por NUL.
    # Numa renomeação, o destino vem na entrada e a origem no campo seguinte.
    saida = rodar(
        "git", "status", "--porcelain", "-z", "--untracked-files=all",
        capturar=True, strip=False,
    )
    campos = saida.split("\0")
    alterados: list[str] = []
    i = 0
    while i < len(campos):
        entrada = campos[i]
        i += 1
        if len(entrada) < 4:
            continue
        alterados.append(entrada[3:])
        if (entrada[0] in "RC" or entrada[1] in "RC") and i < len(campos):
            alterados.append(campos[i])  # origem também precisa ser permitida
            i += 1
    return alterados


def _escapar_mencoes(texto: str) -> str:
    return re.sub(r"(?i)@(claude|codex|gemini)\b", r"`@\1`", texto)


def _limpar_titulo_pr(texto: str) -> str:
    return re.sub(r"(?i)@(claude|codex|gemini)\b", r"\1", texto)


def _em_codigo(texto: str) -> str:
    return texto.replace("`", "'")


def corpo_do_pr(resumo: Resumo) -> str:
    linhas = [_escapar_mencoes(resumo.resumo), "", "## Mudanças", ""]
    for mudanca in resumo.mudancas:
        linhas.append(
            f"- `{_em_codigo(mudanca.arquivo)}`: {_escapar_mencoes(mudanca.descricao)} "
            f"([fonte]({mudanca.fonte}))"
        )
    if resumo.sugestoes_config:
        linhas += ["", "## Sugestões de configuração (não aplicadas)", ""]
        linhas += [f"- {_escapar_mencoes(sugestao)}" for sugestao in resumo.sugestoes_config]
    linhas += [
        "",
        "---",
        "Aberto pelo agente de atualização semanal com Gemini "
        "(`.github/scripts/agente_atualizacao.py`). Revisão e merge são do Guilherme.",
    ]
    return "\n".join(linhas)


def registrar_na_ponte(texto: str, url_pr: str) -> None:
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        print("NOTION_TOKEN não definido: registro na Ponte pulado.")
        return
    bloco = {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
            "rich_text": [
                {"type": "text", "text": {"content": texto[:1800] + " PR: "}},
                {"type": "text", "text": {"content": url_pr, "link": {"url": url_pr}}},
            ]
        },
    }
    requisicao = urllib.request.Request(
        f"https://api.notion.com/v1/blocks/{PONTE_ID}/children",
        data=json.dumps({"children": [bloco]}).encode(),
        method="PATCH",
        headers={
            "Authorization": f"Bearer {token}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        },
    )
    # O PR já está aberto; uma falha no Notion só gera aviso.
    try:
        with urllib.request.urlopen(requisicao, timeout=30) as resp:
            resp.read()
        print("Registro feito na Ponte do Notion.")
    except Exception as erro:
        print(f"Aviso: não consegui registrar na Ponte ({erro}).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--teste", action="store_true", help="edita os arquivos, mas não cria branch, PR nem registro")
    args = parser.parse_args()
    hoje = datetime.date.today().isoformat()

    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("Defina GEMINI_API_KEY com a sua chave do Google AI Studio.")
    if arquivos_alterados():
        raise SystemExit("Há mudanças não salvas no repositório. Faça commit ou descarte antes de rodar.")

    if not args.teste:
        abertos = json.loads(rodar("gh", "pr", "list", "--state", "open", "--json", "headRefName,url", capturar=True))
        pendentes = [pr["url"] for pr in abertos if pr["headRefName"].startswith(PREFIXO_BRANCH)]
        if pendentes:
            print(f"Já existe PR de atualização aguardando revisão: {pendentes[0]}. Nada a fazer.")
            return
        # Começa sempre da main mais recente.
        rodar("git", "fetch", "origin", "main")
        rodar("git", "switch", "--detach", "origin/main")

    from google.genai.errors import ClientError

    try:
        resumo = executar_agente(hoje)
    except ClientError as erro:
        if erro.code != 429:
            raise
        if "monthly spending cap" in (erro.message or "").lower():
            raise SystemExit(
                "Gemini atingiu o limite mensal de gastos do projeto. "
                "Consulte https://ai.studio/spend."
            ) from None
        raise SystemExit(
            "Gemini atingiu um limite de uso (HTTP 429). "
            "Consulte as cotas do projeto no Google AI Studio."
        ) from None

    alterados = arquivos_alterados()
    if not alterados:
        print("Nenhuma atualização necessária nesta semana.")
        return
    proibidos = [arquivo for arquivo in alterados if not caminho_editavel(arquivo)]
    if proibidos:
        raise SystemExit(f"Arquivos fora do permitido foram alterados: {proibidos}. Nada foi enviado.")

    rodar(sys.executable, ".github/scripts/validate_config.py")
    print("\n" + corpo_do_pr(resumo))

    if args.teste:
        print("\nModo teste: mudanças deixadas no disco para você revisar (git diff).")
        return

    # Sufixo único por execução: evita colidir com uma branch do mesmo dia
    # que já exista no remoto (de um PR fechado ou integrado antes).
    execucao = os.environ.get("GITHUB_RUN_ID") or datetime.datetime.now().strftime("%H%M%S")
    branch = f"{PREFIXO_BRANCH}{hoje}-{execucao}"
    titulo_pr = _limpar_titulo_pr(resumo.titulo_pr)
    rodar("git", "switch", "-c", branch)
    rodar("git", "add", "--", *EDITAVEIS)
    rodar("git", "commit", "-m", titulo_pr, "-m", _escapar_mencoes(resumo.resumo))
    rodar("git", "push", "-u", "origin", branch)
    url_pr = rodar(
        "gh", "pr", "create", "--base", "main", "--head", branch,
        "--title", titulo_pr, "--body", corpo_do_pr(resumo),
        capturar=True,
    ).splitlines()[-1]
    print(f"PR aberto: {url_pr}")

    data = datetime.date.today().strftime("%d/%m/%Y")
    registrar_na_ponte(
        f"{data} — Agente de atualização semanal (Gemini): {resumo.resumo} "
        "Status: aguardando revisão do Guilherme.",
        url_pr,
    )


if __name__ == "__main__":
    main()
