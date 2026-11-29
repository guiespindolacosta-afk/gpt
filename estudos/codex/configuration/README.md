# MCP de documentação OpenAI — avaliação

A [documentação oficial](https://developers.openai.com/learn/docs-mcp) confirma o endpoint público streamable HTTP https://developers.openai.com/mcp, somente para busca/leitura de documentação, sem necessidade de token. Não executa a API OpenAI pelo usuário.

O projeto já possui .codex/config.toml com Notion, Figma, Canva, Context7 e GitHub. Foi preservado sem alterações, assim como .mcp.json e os fluxos Claude. O [fragmento TOML](openai-docs.example.toml) é opcional e não é carregado automaticamente. Se desejar conectar no cliente local, após autorização:

```sh
codex mcp add openaiDeveloperDocs --url https://developers.openai.com/mcp
codex mcp list
```

Ou mescle apenas a tabela no arquivo de configuração suportado, sem duplicar o nome. Confirme pelo cliente e faça uma busca real de documentação. Não envie dados pessoais, credenciais ou prontuários como termos de busca. Não foi testada uma sessão real nem alterada configuração hospedada; acesso local não implica acesso no ChatGPT/Codex Cloud. O servidor deve ser usado quando pertinente, com fallback aos domínios oficiais.
