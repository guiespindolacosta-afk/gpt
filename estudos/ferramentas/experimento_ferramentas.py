"""Etapa 3 do estudos/roteiro.md: como o modelo chama uma ferramenta e como o
resultado volta para a conversa.

Sobe a Responses API dentro do próprio processo, com um "modelo roteirizado"
no lugar do stub: ele devolve tokens prontos que pedem uma ferramenta e, depois
que o servidor devolve o resultado, uma resposta final. A cada rodada o script
imprime o que o servidor pôs nos tokens.

- browser: usa um backend local com uma página fixa, sem chave de API.
- python: usa o backend docker (padrão do PythonTool), que exige Docker.

Para rodar: uv run --no-sync python estudos/ferramentas/experimento_ferramentas.py
Pelo celular: Actions > Experimento Ferramentas > Run workflow.
"""

import ast
import json
import sys
from pathlib import Path

import chz
from fastapi.testclient import TestClient
from openai_harmony import HarmonyEncodingName, load_harmony_encoding

import gpt_oss.responses_api.api_server as api_server
from gpt_oss.tools.simple_browser.backend import Backend
from gpt_oss.tools.simple_browser.page_contents import process_html

RAIZ = Path(__file__).resolve().parents[2]
encoding = load_harmony_encoding(HarmonyEncodingName.HARMONY_GPT_OSS)


def titulo(texto: str) -> None:
    print()
    print("=" * 10, texto, "=" * 10)


def tokens(texto: str) -> list[int]:
    return encoding.encode(texto, allowed_special="all")


# ---------------------------------------------------------------- browser


PAGINA_BUSCA = """
<html><body><h1>Search Results</h1><ul>
<li><a href='https://exemplo.org/harmony'>O formato Harmony</a> Canais e papéis.</li>
<li><a href='https://exemplo.org/moe'>Mixture of experts</a> Só parte dos pesos.</li>
</ul></body></html>
"""

PAGINA_HARMONY = """
<html><head><title>O formato Harmony</title></head><body>
<p>O Harmony separa o raciocínio (canal analysis) da resposta (canal final).</p>
<p>As chamadas de ferramenta vão no canal commentary ou analysis, com to= no cabeçalho.</p>
<p>O resultado da ferramenta volta como uma mensagem com o nome dela no papel.</p>
</body></html>
"""


@chz.chz(typecheck=True)
class BackendLocal(Backend):
    """Backend sem rede: a busca e as páginas são fixas."""

    source: str = chz.field(doc="Descrição da fonte")

    async def search(self, query, topn, session):
        print(f"[backend local] search(query={query!r}, topn={topn})")
        return process_html(
            html=PAGINA_BUSCA, url="", title=query, display_urls=True, session=session
        )

    async def fetch(self, url, session):
        print(f"[backend local] fetch(url={url!r})")
        return process_html(
            html=PAGINA_HARMONY, url=url, title=None, display_urls=True, session=session
        )


# O servidor cria o YouComBackend sozinho; aqui ele recebe o backend local.
api_server.YouComBackend = lambda source: BackendLocal(source=source)


# ---------------------------------------------------------- modelo roteirizado


class ModeloRoteirizado:
    """Faz o papel do modelo: cada rodada é uma lista de tokens prontos.

    O servidor avisa com new_request=True quando começa uma rodada nova, no
    início e depois de cada ferramenta. Nessa hora o script mostra o que o
    servidor acrescentou aos tokens desde o último token do modelo.
    """

    def __init__(self, rodadas: list[str]):
        self.rodadas = [tokens(r) for r in rodadas]
        self.fila: list[int] = []
        self.rodada = -1
        self.fim_anterior = 0

    def __call__(self, ids: list[int], temperature: float = 0.0, new_request: bool = False) -> int:
        if new_request:
            self.rodada += 1
            if self.rodada == 0:
                titulo("Prompt inteiro que o modelo recebe na rodada 1")
                print(encoding.decode_utf8(ids))
            else:
                novos = ids[self.fim_anterior - 1 :]
                titulo(f"Rodada {self.rodada + 1}: tokens desde o último token do modelo")
                print("ids:", novos)
                print(encoding.decode_utf8(novos))
            if self.rodada < len(self.rodadas):
                self.fila = list(self.rodadas[self.rodada])
                titulo(f"Rodada {self.rodada + 1}: o que o modelo responde")
                print(encoding.decode_utf8(self.fila))
        if not self.fila:
            self.fila = tokens("<|return|>")
        proximo = self.fila.pop(0)
        self.fim_anterior = len(ids) + 1
        return proximo


def rodar(nome: str, ferramenta: dict, mensagem: str, rodadas: list[str]) -> None:
    titulo(f"EXPERIMENTO: {nome}")
    modelo = ModeloRoteirizado(rodadas)
    app = api_server.create_api_server(infer_next_token=modelo, encoding=encoding)
    with TestClient(app) as cliente:
        resposta = cliente.post(
            "/v1/responses",
            json={"input": mensagem, "tools": [ferramenta], "stream": True},
        )
    eventos = [
        json.loads(linha[len("data: ") :])
        for linha in resposta.text.splitlines()
        if linha.startswith("data: ")
    ]
    titulo(f"{nome}: eventos de saída (número, tipo, output_index, item)")
    for e in eventos:
        item = (e.get("item") or {}).get("type") or (e.get("part") or {}).get("type") or ""
        if e["type"].endswith(".delta"):
            continue
        print(e.get("sequence_number"), e["type"], e.get("output_index", ""), item, sep="\t")
    final = eventos[-1]["response"]
    titulo(f"{nome}: lista output da resposta final")
    for item in final["output"]:
        resumo = {k: v for k, v in item.items() if k not in ("id",)}
        print(json.dumps(resumo, ensure_ascii=False))
    print("usage:", json.dumps(final.get("usage"), ensure_ascii=False))


# ---------------------------------------------------- tokens antigos do stub


def tokens_esquecidos_do_stub() -> None:
    """O stub.py tem uma primeira lista fake_tokens que é sobrescrita."""
    fonte = (RAIZ / "gpt_oss/responses_api/inference/stub.py").read_text()
    listas = [
        ast.literal_eval(no.value)
        for no in ast.parse(fonte).body
        if isinstance(no, ast.Assign) and getattr(no.targets[0], "id", "") == "fake_tokens"
    ]
    titulo("Primeira lista fake_tokens do stub.py, decodificada")
    print(encoding.decode_utf8(listas[0]))


if __name__ == "__main__":
    tokens_esquecidos_do_stub()

    rodar(
        "browser",
        {"type": "browser_search"},
        "O que é o formato Harmony?",
        [
            "<|channel|>analysis<|message|>Vou buscar.<|end|>"
            "<|start|>assistant<|channel|>analysis to=browser.search<|message|>"
            '{"query":"formato harmony"}<|call|>',
            '<|channel|>analysis to=browser.open<|message|>{"id":0}<|call|>',
            "<|channel|>final<|message|>Ele separa raciocínio e resposta em canais "
            "【1†L0-L1】.<|return|>",
        ],
    )

    rodar(
        "python",
        {"type": "code_interpreter"},
        "Quanto é a soma de 1 a 10?",
        [
            "<|channel|>analysis to=python code<|message|>"
            "print(sum(range(1, 11)))<|call|>",
            "<|channel|>final<|message|>A soma de 1 a 10 é 55.<|return|>",
        ],
    )
    sys.stdout.flush()
