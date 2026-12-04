"""Apoio ao workflow verificar-travas.yml para a trava do opentelemetry-api.

Uso:
  python verificar_trava_otel.py presente [pyproject.toml]
      Sai com 0 se a trava opentelemetry-api existe em [tool.uv] constraint-dependencies
      e com 1 se ela já foi removida (não há o que verificar).
  python verificar_trava_otel.py classificar <junit.xml> <descrição das versões>
      Lê o resultado do pytest rodado SEM a trava e decide:
      - nenhuma falha: a trava pode sair (sai com 1 e ::error::);
      - todas as falhas são a incompatibilidade conhecida do get_logger: a trava
        ainda é necessária (sai com 0);
      - alguma falha diferente: sai com 1 e lista os testes, para não esconder o problema.
"""

import sys
import tomllib
import xml.etree.ElementTree as ET

ERRO_CONHECIDO = "get_logger() takes"


def trava_presente(caminho: str = "pyproject.toml") -> int:
    with open(caminho, "rb") as arquivo:
        dados = tomllib.load(arquivo)
    restricoes = dados.get("tool", {}).get("uv", {}).get("constraint-dependencies", [])
    if any(r.replace(" ", "").startswith("opentelemetry-api") for r in restricoes):
        return 0
    print("Sem trava do opentelemetry-api em pyproject.toml; nada a verificar.")
    return 1


def classificar(junit: str, versoes: str) -> int:
    casos = ET.parse(junit).getroot().iter("testcase")
    conhecidas, outras = [], []
    for caso in casos:
        problemas = [f for f in caso if f.tag in ("failure", "error")]
        if not problemas:
            continue
        nome = f"{caso.get('classname')}::{caso.get('name')}"
        texto = " ".join((f.get("message") or "") + (f.text or "") for f in problemas)
        (conhecidas if ERRO_CONHECIDO in texto else outras).append(nome)

    if outras:
        for nome in outras:
            print(f"Falha diferente da conhecida: {nome}")
        print(
            "::error title=Testes falharam por outro motivo::Sem a trava "
            f"({versoes}), {len(outras)} teste(s) falham por um motivo diferente do get_logger. Veja o log."
        )
        return 1
    if not conhecidas:
        print(
            "::error title=Trava do opentelemetry-api pode sair::Os testes da API passam com "
            f"{versoes}. Remova constraint-dependencies de [tool.uv] em pyproject.toml."
        )
        return 1
    print(
        f"Trava ainda necessária: {len(conhecidas)} teste(s) falham com {versoes}, "
        "todos pela incompatibilidade do get_logger."
    )
    return 0


if __name__ == "__main__":
    comando, *args = sys.argv[1:] or ["?"]
    if comando == "presente":
        sys.exit(trava_presente(*args))
    if comando == "classificar" and len(args) == 2:
        sys.exit(classificar(*args))
    sys.exit(__doc__)
