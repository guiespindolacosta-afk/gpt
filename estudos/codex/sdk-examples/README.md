# Exemplos de SDK Codex

Exemplos manuais, de leitura, com instrução sintética fixa. APIs conferidas no commit upstream 0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2; releases publicadas podem divergir. Não confunda Codex SDK com OpenAI Agents SDK. Nenhum pacote instalado no projeto principal.

## Antes de executar

Use um usuário/contêiner descartável sem MCPs autenticados nem arquivos privados, com apenas a autenticação Codex necessária. O exemplo usa um repositório Git temporário sem dados. Não rode com configurações de produção. Sandbox de leitura e negação de escalonamento não revogam permissões MCP. A chamada real pode consumir cota ou gerar cobrança. Não coloque tokens em código ou logs.

Python >=3.10: crie um venv isolado, confira a versão publicada e instale explicitamente openai-codex com uma versão revisada. TypeScript SDK (exemplo JavaScript ESM): Node >=18, instale @openai/codex-sdk com versão revisada num diretório isolado, copie read_only.mjs para esse diretório. Os pacotes upstream declaram Apache-2.0; confira dependências transitivas e lockfiles antes de uso real. Não fixamos versões publicadas não verificadas. A instalação e autenticação não foram executadas.

```sh
python read_only.py
node read_only.mjs
```

Consulte as referências [Python](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/sdk/python/README.md), [TypeScript](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/sdk/typescript/README.md). Não há automação, acesso ao Notion, criação de PR ou envio de dados reais. A execução requer Git local. Não use em ambiente que tenha hooks, plugins ou ferramentas remotas autenticadas.
