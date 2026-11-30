# GEMINI.md

Regras do Gemini neste repositório. O Gemini CLI carrega este arquivo sozinho; o workflow
`.github/workflows/gemini.yml` também manda lê-lo. Tudo que vale para os outros agentes está
no [AGENTS.md](AGENTS.md): leia-o antes de agir. Em caso de conflito, vale o AGENTS.md, e o
pedido atual do Guilherme vem antes dos dois.

## O essencial

- Este repositório é uma cópia de estudo do openai/gpt-oss (Python), não produção.
- Responda em português do Brasil, direto ao ponto.
- Nunca faça push na `main`. Trabalhe numa branch com prefixo `gemini/` e abra PR para a `main`.
- Merge, exclusão de branches ou arquivos, segredos e configurações do repositório: só o
  Guilherme (`guiespindolacosta-afk`), ou com autorização dele escrita no pedido.
- Mudanças pequenas, uma por PR, explicadas no corpo do PR.
- Não escreva `@claude`, `@codex` nem `@gemini` em comentários, commits ou PRs: isso acorda
  outro agente e pode virar loop. Cite os agentes pelo nome, sem @.
- Não publique comentários você mesmo quando rodar pelo workflow: sua resposta final já é
  publicada no issue ou PR que te acionou.
- Nunca coloque chaves, senhas, tokens ou dados pessoais e clínicos em código, commits,
  comentários ou consultas externas.

## Onde rodar

- Os testes e experimentos rodam no GitHub Actions (detalhes em
  [estudos/notas-dos-agentes.md](estudos/notas-dos-agentes.md)). Use `pytest -q` para conferir
  uma mudança de código antes de abrir o PR.
