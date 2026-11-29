# Avaliação — OpenAI Developers

Data: 29/11/2026. Fontes: [documentação oficial](https://developers.openai.com/learn/developers-codex-plugin) e [repositório Claude oficial, revisão c001663](https://github.com/openai/openai-developers-for-claude/tree/c001663db17631882ea2850a5b9a7a04d3956b9c). Revisão documental, sem instalação.

## Adequação

- Codex/ChatGPT: o plugin oferece acesso à OpenAI Platform, orientação de chaves, Agents SDK e diagnóstico/migração conforme o cliente e a instalação. O Codex também tem uma skill OpenAI Docs integrada. Recomendado apenas quando houver trabalho real com APIs, não como requisito para consultas à documentação.
- Claude Code: o manifesto oficial declara um MCP público openaiDeveloperDocs em https://developers.openai.com/mcp?source=claude e seis skills para documentação, chaves, troubleshooting, Agents SDK, construção e submissão de ChatGPT Apps. Não inclui o conector Platform específico do Codex. Licença do repositório Claude: Apache-2.0; nenhum código do plugin foi copiado.
- Sobreposição: o projeto já declara o servidor público sem parâmetro source. Se instalar o plugin Claude, verifique os servidores efetivamente registrados e resolva a duplicidade antes de usar. Não remova a configuração de projeto sem revisar a paridade entre clientes. Context7 continua útil para bibliotecas de terceiros, e Notion permanece fonte das skills pessoais.
- Risco: acesso à documentação não exige chave. A conexão Platform e criação de chaves são operações separadas e devem ser autorizadas; uso da API pode gerar cobrança. Não grave chaves ou dados clínicos no repositório público. Skills não ampliam autorização de execução. Não habilite plugins automaticamente no CI.

## Instalação opcional (não executada)

Codex: abra /plugins, procure OpenAI Developers, instale somente se necessário e abra nova sessão. Claude Code, conforme a documentação oficial:

```text
/plugin marketplace add openai/openai-developers-for-claude
/plugin install openai-developers@openai-developers
```

Abra nova sessão, confira /mcp e faça consulta de documentação com fontes. Não conecte a Platform nem gere chaves apenas para testar o Docs MCP.

## Decisão proposta

Manter o MCP de documentação simples como padrão deste projeto. Adiar a instalação do plugin até existir necessidade concreta de desenvolvimento com a OpenAI API. Não alterar o catálogo de plugins nem as permissões atuais; esta avaliação não comprova instalação ou funcionamento em nenhum cliente.
