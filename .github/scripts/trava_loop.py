"""Trava contra loop entre agentes no workflow Claude (claude.yml).

Quando o bot do Codex aciona o Claude, este script confere a conversa (issue ou PR)
antes de o Claude rodar e só deixa seguir se:
  1. o dono do repositório já escreveu algo nessa conversa; e
  2. o Claude ainda não respondeu desde a última mensagem do dono.

Assim vale a "revisão de um salto" do AGENTS.md: depois de uma mensagem do dono,
o Codex aciona o Claude no máximo uma vez. Acionamentos feitos por pessoas passam
direto (o workflow já exige que a pessoa tenha acesso ao repositório).

Escreve `permitido=true|false` em $GITHUB_OUTPUT. Usa só a biblioteca padrão.
"""

import json
import os
import sys
import urllib.request

BOT_CODEX = "chatgpt-codex-connector[bot]"
# Contas que publicam as respostas do Claude (app do Claude ou token do Actions).
BOTS_CLAUDE = {"claude[bot]", "github-actions[bot]"}


def decidir(ator, dono, itens):
    """Decide se o Claude pode rodar.

    ator: quem disparou o evento. dono: login do dono do repositório.
    itens: lista de (login, created_at ISO 8601) com a abertura da issue/PR,
    os comentários e as revisões da conversa.
    Devolve (permitido, motivo).
    """
    if ator != BOT_CODEX:
        return True, f"acionado por {ator}, não pelo bot do Codex"

    do_dono = [quando for login, quando in itens if login == dono]
    if not do_dono:
        return False, "o dono do repositório não escreveu nesta conversa; o Codex não pode acionar o Claude sozinho"
    ultima_do_dono = max(do_dono)

    respostas = [quando for login, quando in itens if login in BOTS_CLAUDE and quando > ultima_do_dono]
    if respostas:
        return False, (
            f"o Claude já respondeu {len(respostas)} vez(es) desde a última mensagem do dono "
            f"({ultima_do_dono}); um novo acionamento pelo Codex fica bloqueado"
        )
    return True, "primeiro acionamento pelo Codex desde a última mensagem do dono"


def _get_paginado(url, token):
    itens = []
    while url:
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            itens.extend(json.load(resp))
            url = None
            for parte in resp.headers.get("Link", "").split(","):
                if 'rel="next"' in parte:
                    inicio = parte.find("<")
                    fim = parte.find(">", inicio + 1)
                    if inicio != -1 and fim != -1:
                        url = parte[inicio + 1:fim]
                    break
    return itens


def coletar_itens(evento, repo, token):
    alvo = evento.get("issue") or evento.get("pull_request")
    numero = alvo["number"]
    eh_pr = "pull_request" in evento or "pull_request" in evento.get("issue", {})
    base = f"https://api.github.com/repos/{repo}"

    itens = []
    if alvo.get("user") and alvo.get("created_at"):
        itens.append((alvo["user"]["login"], alvo["created_at"]))
    for c in _get_paginado(f"{base}/issues/{numero}/comments?per_page=100", token):
        if c.get("user") and c.get("created_at"):
            itens.append((c["user"]["login"], c["created_at"]))
    if eh_pr:
        for c in _get_paginado(f"{base}/pulls/{numero}/comments?per_page=100", token):
            if c.get("user") and c.get("created_at"):
                itens.append((c["user"]["login"], c["created_at"]))
        for r in _get_paginado(f"{base}/pulls/{numero}/reviews?per_page=100", token):
            if r.get("submitted_at") and r.get("user"):
                itens.append((r["user"]["login"], r["submitted_at"]))
    return itens


def main():
    ator = os.environ["GITHUB_ACTOR"]
    if ator == BOT_CODEX:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
            evento = json.load(f)
        itens = coletar_itens(evento, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    else:
        itens = []
    permitido, motivo = decidir(ator, os.environ["DONO"], itens)

    print(("Permitido: " if permitido else "Bloqueado: ") + motivo)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"permitido={'true' if permitido else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
