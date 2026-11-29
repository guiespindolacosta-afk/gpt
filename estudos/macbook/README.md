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

Dois servidores usam chave em variável de ambiente: `github` (`GITHUB_PAT`) e `context7` (`CONTEXT7_API_KEY`, opcional). Guarde os valores no Keychain do macOS e entregue-os só ao processo que precisa deles; assim eles não ficam em arquivo de texto, no repositório nem no ambiente de todo terminal.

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

3. Crie atalhos que leem o Keychain só na hora de abrir o agente. Acrescente ao `~/.zshrc` (são funções; nenhuma chave fica exportada no terminal):

```bash
gpt_chave() { security find-generic-password -a "$USER" -s "gpt-$1" -w 2>/dev/null; }
claude-gpt() { GITHUB_PAT="$(gpt_chave GITHUB_PAT)" CONTEXT7_API_KEY="$(gpt_chave CONTEXT7_API_KEY)" claude "$@"; }
codex-gpt() { GITHUB_PAT="$(gpt_chave GITHUB_PAT)" CONTEXT7_API_KEY="$(gpt_chave CONTEXT7_API_KEY)" codex "$@"; }
```

Daqui em diante, use `claude-gpt` e `codex-gpt` no lugar de `claude` e `codex` quando precisar do GitHub ou do Context7. As chaves existem só nesse processo e nos que ele abre (servidores MCP, comandos do agente e um Codex chamado pelo `/codex`). No terminal comum, elas continuam vazias.

4. Abra um terminal novo e confira, sem mostrar os valores:

```bash
[ -n "$(gpt_chave GITHUB_PAT)" ] && echo "GITHUB_PAT no Keychain"; [ -n "$(gpt_chave CONTEXT7_API_KEY)" ] && echo "CONTEXT7_API_KEY no Keychain"; [ -z "$GITHUB_PAT" ] && echo "terminal comum sem a chave"
```

Na primeira leitura, o macOS pode perguntar se o `security` pode acessar o item. Escolha "Permitir", não "Sempre permitir", se quiser confirmar a cada uso.

Cuidados:
- Nunca cole tokens no chat, em commits, em `.mcp.json` ou em `.codex/config.toml`. Os arquivos do projeto só citam o nome da variável.
- Os atalhos valem para o Claude Code e o Codex abertos pelo terminal. Apps abertos pelo Dock não recebem as chaves.
- Não acrescente `export GITHUB_PAT=...` ao `~/.zprofile` ou ao `~/.zshrc`: isso entregaria a chave a todo processo aberto pelo terminal.
- Para trocar uma chave, apague a antiga com `security delete-generic-password -a "$USER" -s gpt-GITHUB_PAT` e grave a nova.

### Quando a variável está ausente

| Servidor | Claude Code | Codex |
| --- | --- | --- |
| `context7` | Envia `Authorization: Bearer ` vazio (sintaxe `${CONTEXT7_API_KEY:-}`), em vez do texto `${CONTEXT7_API_KEY}`, que o servidor recusaria como "Invalid API key". Sem chave, valem os limites do uso anônimo, que o servidor pode mudar; quando a cota acaba, a resposta é "Monthly quota exceeded". | A documentação do Codex diz que, sem credencial, ele pode conectar sem autenticação, mas isso não é garantido: conforme a versão do Codex ou do servidor, o `context7` pode falhar ao iniciar. Se falhar, defina a chave ou desligue o servidor nessa execução com `-c mcp_servers.context7.enabled=false`. |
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

1. Entre no repositório e abra o Claude Code com as chaves: `cd ~/code/gpt && claude-gpt`.
2. Aceite a confiança na pasta e aprove os servidores do projeto quando o Claude perguntar. Se recusou por engano, rode `claude mcp reset-project-choices` e abra de novo.
3. Rode `/mcp`. Para `notion`, `figma` e `canva`, escolha o servidor, depois "Authenticate", e conclua o login no navegador.
4. Fora do Claude, confira o estado:

```bash
claude-gpt mcp list
```

Todos devem aparecer conectados. Um aviso com o nome de uma variável quer dizer que a chave não chegou ao processo: confira se usou `claude-gpt` e se o item existe no Keychain.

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

3. Confira com `codex-gpt mcp list` ou com `/mcp` dentro do Codex aberto por `codex-gpt`.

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

O repositório tem dois comandos no Claude Code. Os dois usam `.claude/scripts/codex-exec.sh`, que:
- recebe a tarefa num arquivo `tarefa.md` dentro de um diretório criado por `mktemp -d` e a passa ao Codex pela entrada padrão, sem passar pelo shell;
- só aceita os modos `read-only` e `workspace-write`, com `approval_policy="never"`;
- recusa `workspace-write` na `main` e em detached HEAD;
- no `read-only`, ignora `~/.codex/config.toml` (`--ignore-user-config`) e desliga cada servidor MCP de `.codex/config.toml` (`-c mcp_servers.<nome>.enabled=false`);
- apaga o arquivo e o diretório temporários ao terminar, com sucesso ou erro.

O CI testa esse script com um `codex` falso (`.github/scripts/test_codex_exec.sh`).

| Comando | Sandbox | Uso |
| --- | --- | --- |
| `/codex-ler <tarefa>` | `read-only` | Perguntas e análises; não altera arquivos locais |
| `/codex <tarefa>` | `workspace-write` | Mudanças no repositório; recusa rodar na `main` e em detached HEAD |

Teste em duas etapas, dentro do Claude Code, em `~/code/gpt`:

1. Antes, confira que os MCPs ficam desligados no modo de leitura. A combinação de opções abaixo é a mesma que o script usa; o resultado esperado é nenhum servidor habilitado:

```bash
codex --ignore-user-config -c mcp_servers.notion.enabled=false -c mcp_servers.figma.enabled=false -c mcp_servers.canva.enabled=false -c mcp_servers.context7.enabled=false -c mcp_servers.github.enabled=false -c mcp_servers.openaiDeveloperDocs.enabled=false mcp list
```

   Se o `mcp list` não aceitar essas opções na sua versão, anote e siga; o teste 2 também mostra o efeito.
2. Leitura: `/codex-ler Liste os arquivos em .claude/commands e diga o que cada um faz. Depois diga quais ferramentas MCP você tem disponíveis.` A resposta não deve citar ferramentas do Notion, GitHub, Canva ou Figma. Confira que `git status` não mostra mudanças.
3. Escrita, numa branch de teste: `git switch -c teste/delegacao`, depois `/codex Crie o arquivo estudos/macbook/teste-delegacao.txt com a palavra ok.` Confira o arquivo e descarte tudo com `git switch - && git branch -D teste/delegacao`. O arquivo criado fica como não rastreado; apague-o com `rm estudos/macbook/teste-delegacao.txt`.

Limites:
- O sandbox `read-only` vale para arquivos e comandos locais; ele sozinho não impede ferramentas MCP remotas que gravam. Por isso o `/codex-ler` também ignora a configuração do usuário e desliga os MCPs do projeto. As duas opções são documentadas pelo Codex, mas a combinação não foi testada com o Codex de verdade.
- Limite que continua: outras fontes de ferramentas que não estejam em `~/.codex/config.toml` nem em `.codex/config.toml` (por exemplo, conectores ligados à conta ChatGPT, se a sua versão do Codex os oferecer) não são desligadas pelo script. Se o teste 2 mostrar alguma ferramenta externa, não use `/codex-ler` para tarefas sensíveis até resolver.
- O `/codex-ler` ignora `~/.codex/config.toml`, então também não usa o modelo ou outras preferências gravadas lá; o login continua valendo.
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
| Context7: "Monthly quota exceeded" | Sem chave, usando a cota anônima | Grave `CONTEXT7_API_KEY` no Keychain e abra com `claude-gpt` ou `codex-gpt` (seção 3). |
| Codex: `context7` não inicia sem a chave | A versão não aceita conexão sem credencial | Use `codex-gpt` com a chave, ou desligue o servidor na execução: `-c mcp_servers.context7.enabled=false`. |
| Context7: "Invalid API key" | A chave não começa com `ctx7sk`, ou ficou com espaço ou quebra de linha | Grave de novo no Keychain. |
| Notion, Figma ou Canva pedem login de novo | O token OAuth expirou ou foi revogado | Claude: `/mcp` → Authenticate. Codex: `codex mcp login <nome>`. |
| O Codex falha com erro de cota ou login | Sessão expirada ou limite do plano | `codex login status`, depois `codex login`. |
| Chaves vazias no agente | Abriu com `claude` ou `codex` em vez dos atalhos, ou pelo Dock | Abra pelo terminal com `claude-gpt` ou `codex-gpt`. |
| `workspace-write recusado` no `/codex` | Está na `main` ou em detached HEAD | Crie uma branch: `git switch -c <nome>`. |
| `o arquivo da tarefa precisa estar em um diretório criado por mktemp -d` | O Claude gravou a tarefa em outro lugar | Peça para repetir os passos do comando: `mktemp -d` e depois `tarefa.md` dentro dele. |

## 9. Registro do resultado

Para cada teste das seções 5 a 7, anote o recurso, o status (aprovado, parcial, falhou ou indisponível), a evidência e o problema. Depois envie o relatório para a revisão cruzada.
