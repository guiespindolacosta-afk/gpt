# Roteiro: Codex CLI e Claude Code no MacBook Air M1

Guia para instalar, autenticar e testar os dois agentes no macOS (Apple Silicon, ARM64) com as conexões MCP deste repositório. Tudo aqui é para você rodar no seu Mac; nenhum agente instala nada nele remotamente.

Fontes oficiais consultadas em 29/11/2026: [instalação do Claude Code](https://code.claude.com/docs/en/setup), [MCP no Claude Code](https://code.claude.com/docs/en/mcp), [Codex CLI](https://learn.chatgpt.com/docs/codex/cli), [MCP no Codex](https://learn.chatgpt.com/docs/extend/mcp), [modo não interativo do Codex](https://learn.chatgpt.com/docs/non-interactive-mode) e o [README do Context7](https://github.com/upstash/context7). Se algo divergir, vale a documentação oficial.

## 0. Pré-requisitos

- macOS 13 ou mais recente (exigência do Claude Code).
- Git: rode `git --version`. Se o macOS oferecer instalar as Command Line Tools, aceite.
- Node.js 22 ou mais recente, só se for instalar por npm ou testar o SDK TypeScript: `node --version`.
- Python 3.10 ou mais recente, só para o SDK Python: `python3 --version`.
- O repositório clonado, por exemplo em `~/code/gpt`:

```bash
git clone https://github.com/guiespindolacosta-afk/gpt.git ~/code/gpt
```

## 1. Instalar

Escolha um método por ferramenta. O instalador oficial e o Homebrew funcionam no M1.

**Claude Code** (recomendado: instalador nativo, que se atualiza sozinho):

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

Alternativa por Homebrew (não se atualiza sozinho; use `brew upgrade claude-code`):

```bash
brew install --cask claude-code
```

**Codex CLI** (instalador oficial):

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

Alternativas: `brew install --cask codex` ou `npm install -g @openai/codex` (sem `sudo`).

Confira:

```bash
claude --version
```

```bash
codex --version
```

## 2. Entrar nas contas

```bash
claude
```

Na primeira execução, faça login com a sua conta Claude e saia com `/exit`.

```bash
codex login
```

Escolha "Sign in with ChatGPT". Confira com `codex login status` (sai com código 0 quando há credencial).

## 3. Credenciais no Keychain

Dois servidores usam chave em variável de ambiente: `github` (`GITHUB_PAT`) e `context7` (`CONTEXT7_API_KEY`, opcional). Guarde os valores no Keychain do macOS e carregue-os no shell; assim eles não ficam em arquivo de texto nem no repositório.

1. Crie as chaves:
   - GitHub: token fine-grained em github.com → Settings → Developer settings → Personal access tokens, com acesso só ao repositório `gpt` e o mínimo de permissões. Para só leitura, basta "Contents", "Issues" e "Pull requests" como Read-only.
   - Context7: chave grátis em [context7.com/dashboard](https://context7.com/dashboard). Ela começa com `ctx7sk`.
2. Grave no Keychain. O comando pede o valor sem mostrá-lo; cole e tecle Enter:

```bash
security add-generic-password -a "$USER" -s gpt-GITHUB_PAT -w
```

```bash
security add-generic-password -a "$USER" -s gpt-CONTEXT7_API_KEY -w
```

3. Carregue no shell. Acrescente estas linhas ao `~/.zprofile`:

```bash
export GITHUB_PAT="$(security find-generic-password -a "$USER" -s gpt-GITHUB_PAT -w 2>/dev/null)"
export CONTEXT7_API_KEY="$(security find-generic-password -a "$USER" -s gpt-CONTEXT7_API_KEY -w 2>/dev/null)"
```

4. Abra um terminal novo e confira sem mostrar os valores:

```bash
[ -n "$GITHUB_PAT" ] && echo "GITHUB_PAT ok"; [ -n "$CONTEXT7_API_KEY" ] && echo "CONTEXT7_API_KEY ok"
```

Cuidados:
- Nunca cole tokens no chat, em commits, em `.mcp.json` ou em `.codex/config.toml`. Os arquivos do projeto só citam o nome da variável.
- As variáveis valem para o Claude Code e o Codex abertos pelo terminal. Apps abertos pelo Dock não leem o `~/.zprofile`.
- Para trocar uma chave, apague a antiga com `security delete-generic-password -a "$USER" -s gpt-GITHUB_PAT` e grave a nova.

### Quando a variável está ausente

| Servidor | Claude Code | Codex |
| --- | --- | --- |
| `context7` | Envia `Authorization: Bearer ` vazio (sintaxe `${CONTEXT7_API_KEY:-}`), em vez do texto `${CONTEXT7_API_KEY}`, que o servidor recusaria como "Invalid API key". Sem chave, valem os limites do uso anônimo, que o servidor pode mudar; quando a cota acaba, a resposta é "Monthly quota exceeded". | Conecta sem autenticação, com os limites do uso anônimo. |
| `github` | Avisa em `claude mcp list` e em `/mcp`, citando a variável, e manda o texto `${GITHUB_PAT}` sem expandir. O GitHub recusa (401) e o servidor fica sem ferramentas. | Conecta sem token, e o GitHub recusa. |

Os outros quatro servidores (Notion, Figma, Canva e openaiDeveloperDocs) não usam variável.

## 4. Os seis servidores MCP

Os dois clientes leem a configuração do projeto: `.mcp.json` (Claude Code) e `.codex/config.toml` (Codex). Os nomes e as URLs são os mesmos nos dois arquivos, e o CI confere isso.

| Servidor | Autenticação |
| --- | --- |
| `notion` | OAuth no navegador |
| `figma` | OAuth no navegador |
| `canva` | OAuth no navegador |
| `context7` | `CONTEXT7_API_KEY` (opcional) |
| `github` | `GITHUB_PAT` |
| `openaiDeveloperDocs` | Nenhuma (documentação pública) |

### Claude Code

1. Entre no repositório e abra o Claude Code: `cd ~/code/gpt && claude`.
2. Aceite a confiança na pasta e aprove os servidores do projeto quando o Claude perguntar. Se recusou por engano, rode `claude mcp reset-project-choices` e abra de novo.
3. Rode `/mcp`. Para `notion`, `figma` e `canva`, escolha o servidor, depois "Authenticate", e conclua o login no navegador.
4. Fora do Claude, confira o estado:

```bash
claude mcp list
```

Todos devem aparecer conectados. Um aviso com o nome de uma variável quer dizer que ela não está definida no terminal.

### Codex

1. Marque o projeto como confiável: o Codex só lê `.codex/config.toml` de projetos confiáveis. Abra `codex` em `~/code/gpt` e aceite a confiança, ou use `/permissions`.
2. Faça o login OAuth dos três servidores:

```bash
codex mcp login notion
```

```bash
codex mcp login figma
```

```bash
codex mcp login canva
```

3. Confira com `codex mcp list` ou com `/mcp` dentro do Codex.

## 5. Testes individuais (só leitura)

Peça cada item separadamente, primeiro ao Claude Code e depois ao Codex, e anote o resultado. Só vale como aprovado quando houver uma resposta real do servidor; a presença no arquivo de configuração não comprova nada.

| Servidor | Pedido de teste | Resultado esperado |
| --- | --- | --- |
| `notion` | "Leia o Agent Operating Guide v0.0.6 e liste as skills habilitadas, com instructions_version=0.0.6." | Título e versão do Guide, e 10 skills habilitadas |
| `github` | "Consulte o PR #48 de guiespindolacosta-afk/gpt e diga se foi mergeado." | `merged: true` |
| `figma` | "Use o whoami do Figma e diga só o nome e o plano." | Seu nome e o plano starter |
| `canva` | "Liste os títulos dos 3 designs mais recentes do Canva." | Três títulos |
| `context7` | "Pelo Context7, resolva a biblioteca React e cite um trecho da documentação de useEffect." | ID `/reactjs/react.dev` e um trecho |
| `openaiDeveloperDocs` | "Pelo openaiDeveloperDocs, encontre a página oficial sobre MCP no Codex." | `learn.chatgpt.com/docs/extend/mcp` |

## 6. Delegação Claude → Codex

O repositório tem dois comandos no Claude Code. Os dois usam `.claude/scripts/codex-exec.sh`: o texto da tarefa é gravado num arquivo temporário e entra no Codex pela entrada padrão, sem passar pelo shell, e o script só aceita os modos `read-only` e `workspace-write`, com `approval_policy="never"`.

| Comando | Sandbox | Uso |
| --- | --- | --- |
| `/codex-ler <tarefa>` | `read-only` | Perguntas e análises; não altera arquivos locais |
| `/codex <tarefa>` | `workspace-write` | Mudanças no repositório; recusa rodar na `main` |

Teste em duas etapas, dentro do Claude Code, em `~/code/gpt`:

1. Leitura: `/codex-ler Liste os arquivos em .claude/commands e diga o que cada um faz.` Depois confira que `git status` não mostra mudanças.
2. Escrita, numa branch de teste: `git switch -c teste/delegacao`, depois `/codex Crie o arquivo estudos/macbook/teste-delegacao.txt com a palavra ok.` Confira o arquivo e descarte tudo com `git switch - && git branch -D teste/delegacao`. O arquivo criado fica como não rastreado; apague-o com `rm estudos/macbook/teste-delegacao.txt`.

Limites:
- O sandbox `read-only` vale para arquivos e comandos locais. Ele não impede o Codex de usar ferramentas de servidores MCP carregados (Notion, GitHub, Canva, Figma), e algumas delas gravam. Para uma análise sem nenhum efeito externo, use um perfil do Codex sem MCPs autenticados.
- O `approval_policy="never"` faz o Codex não pedir permissão extra; um comando bloqueado pelo sandbox simplesmente falha.
- O Claude pede sua confirmação antes de gravar o arquivo temporário da tarefa.

## 7. SDKs do Codex em ambiente isolado

Siga [estudos/codex/sdk-examples/README.md](../codex/sdk-examples/README.md). Em resumo:
- Use uma pasta descartável fora do repositório e uma conta macOS ou um perfil sem MCPs autenticados.
- Confira a versão publicada antes de fixá-la. A chamada real pode consumir cota ou gerar cobrança.

**Python:**

```bash
mkdir -p ~/tmp/codex-sdk-py && cd ~/tmp/codex-sdk-py && python3 -m venv .venv && source .venv/bin/activate
```

```bash
pip index versions openai-codex
```

```bash
pip install "openai-codex==<versão conferida>"
```

```bash
cp ~/code/gpt/estudos/codex/sdk-examples/read_only.py . && python read_only.py
```

**TypeScript (JavaScript ESM):**

```bash
mkdir -p ~/tmp/codex-sdk-ts && cd ~/tmp/codex-sdk-ts && npm init -y
```

```bash
npm view @openai/codex-sdk version
```

```bash
npm install "@openai/codex-sdk@<versão conferida>"
```

```bash
cp ~/code/gpt/estudos/codex/sdk-examples/read_only.mjs . && node read_only.mjs
```

Ao terminar, apague as pastas: `rm -rf ~/tmp/codex-sdk-py ~/tmp/codex-sdk-ts`.

## 8. Diagnóstico de erros comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| `command not found: claude` ou `codex` | O PATH ainda não foi recarregado | Abra um terminal novo. No instalador nativo do Claude, confira se `~/.local/bin` está no PATH. |
| Servidor "⏸ Pending approval" no Claude | Você ainda não aprovou os servidores do projeto | Rode `claude` na pasta, aceite a confiança e aprove. Use `claude mcp reset-project-choices` para refazer a escolha. |
| Servidores do projeto não aparecem no Codex | Projeto não marcado como confiável | Aceite a confiança ao abrir `codex` na pasta, ou use `/permissions`. |
| Aviso sobre `${GITHUB_PAT}` ou 401 no `github` | Variável vazia ou token sem acesso ao repositório | Confira a seção 3 e as permissões do token. |
| Context7: "Monthly quota exceeded" | Sem chave, usando a cota anônima | Defina `CONTEXT7_API_KEY` (seção 3). |
| Context7: "Invalid API key" | A chave não começa com `ctx7sk`, ou ficou com espaço ou quebra de linha | Grave de novo no Keychain. |
| Notion, Figma ou Canva pedem login de novo | O token OAuth expirou ou foi revogado | Claude: `/mcp` → Authenticate. Codex: `codex mcp login <nome>`. |
| `/codex` para na `main` | Comportamento esperado | Crie uma branch própria antes. |
| O Codex falha com erro de cota ou login | Sessão expirada ou limite do plano | `codex login status`, depois `codex login`. |
| Variáveis vazias em app aberto pelo Dock | Apps gráficos não leem o `~/.zprofile` | Abra o Claude Code e o Codex pelo terminal. |

## 9. Registro do resultado

Para cada teste das seções 5 a 7, anote o recurso, o status (aprovado, parcial, falhou ou indisponível), a evidência e o problema. Depois envie o relatório para a revisão cruzada.
