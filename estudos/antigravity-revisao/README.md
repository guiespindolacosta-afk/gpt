# Agente de revisão e correção (Google Antigravity SDK)

Protótipo de estudo com o pacote `google-antigravity` (`0.1.24` conferida em ambiente isolado) para revisar alterações de código em modo somente leitura e, quando houver achados, aplicar correções mínimas e validar com testes dentro do sandbox.

> O pacote `google-antigravity` é opcional e **não** é adicionado ao `pyproject.toml` principal do repositório.

## Arquitetura em duas etapas

1. **Revisão (somente leitura)** — `criar_config_revisao()`
   - Ferramentas habilitadas: `view_file`, `finish`, `listar_arquivos_workspace` e `inspecionar_git` (com `--no-ext-diff`, `--no-textconv` e `core.fsmonitor=false`, bloqueando `edit_file`, `create_file`, `run_command` e rede via `policy.deny_all()` + `allow` explícito).
   - Produz saída estruturada (`RelatorioRevisao`) com severidade (`P0` a `P3`), arquivo, linha, cenário de impacto e correção sugerida.
2. **Correção e validação (menor privilégio)** — `criar_config_correcao()`
   - Executa somente quando `--somente-revisao` não está ativo e a etapa 1 encontrou achados.
   - Confinamento ao workspace (`workspaces=[...]`), bloqueio de `BypassSandbox`, denylist de comandos perigosos (`rm`, `git push`, `curl`, encadeamentos shell) + allowlist para validação (`pytest`, `python3 -m unittest|py_compile`, `uv run`, `ruff`, `mypy`, `git status|diff|show`), além de `RunCommandConfig(enable_sandbox=True)`.
   - Hook `@hooks.stop` exige que, após a edição de arquivo mais recente (`edit_file`/`create_file`), pelo menos um comando real de validação (não apenas `git status`/`diff`) seja executado antes do término.
   - Limites operacionais e de tokens via `BudgetConfig`, compactação via `CompactionConfig`, retentativas via `RetryConfig` e rastreamento de tokens via `agent.conversation.total_usage`.

## Instalação isolada

```bash
python3 -m venv ~/.venvs/google-antigravity
source ~/.venvs/google-antigravity/bin/activate
pip install -r estudos/antigravity-revisao/requirements.txt
```

## Autenticação

- **Gemini (Google AI Studio — padrão):** gere sua chave em https://aistudio.google.com/app/api-keys e exporte `GEMINI_API_KEY` no ambiente (ou passe `--api-key`).
- **Vertex AI (Gemini Enterprise Agent Platform):** use `--backend vertex --project <projeto> --location <região>` após `gcloud auth application-default login` (ou `--backend vertex --api-key <express-key>`).
- **Modelo local (sem chave de nuvem):** use `--backend openai_local --model <modelo> --base-url http://localhost:11434/v1` (ex.: Ollama ou LM Studio).

## Uso

Somente revisão (não altera arquivos):

```bash
python estudos/antigravity-revisao/agente_revisao.py \
  --workspace . \
  --somente-revisao
```

Revisão + correção + testes:

```bash
python estudos/antigravity-revisao/agente_revisao.py \
  --workspace /caminho/do/projeto \
  --prompt "Revise as alterações pendentes no working-tree e corrija bugs encontrados."
```

## Execução manual no GitHub Actions

1. Cadastre o segredo `GEMINI_API_KEY` em **Settings → Secrets and variables → Actions** (necessário apenas nos modos com Gemini; o modo `testes` roda sem chave).
2. Abra a aba **Actions → Agente de revisão e correção → Run workflow** (também funciona pelo app do GitHub no celular).
3. Escolha o `modo`:
   - `somente-revisao` (padrão): executa revisão somente leitura e exibe o relatório no Summary da execução.
   - `revisar-e-corrigir`: aplica correções e abre um PR em `gemini/revisao-<run_id>` para a `main`.
   - `testes`: executa a suíte de testes isolada sem usar API externa.

## Testes

No ambiente isolado com `google-antigravity` instalado:

```bash
pytest -v estudos/antigravity-revisao/test_agente_revisao.py
```

Sem o pacote opcional instalado, o arquivo pula a coleta automaticamente (`unittest.SkipTest`), mantendo o `pytest -q` principal do CI funcional.
