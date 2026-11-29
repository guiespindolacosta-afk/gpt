# MCP de documentação OpenAI

A [documentação oficial](https://developers.openai.com/learn/docs-mcp) apresenta o endpoint público HTTP https://developers.openai.com/mcp para consulta de documentação, sem chave da API. O servidor não executa chamadas da API em nome do usuário.

## Configuração no projeto

Os dois arquivos de configuração de projeto declaram openaiDeveloperDocs com o mesmo endpoint: .codex/config.toml (Codex) e .mcp.json (Claude Code, type http). Notion, Figma, Canva, Context7 e GitHub permanecem inalterados. O [fragmento TOML](openai-docs.example.toml) continua como referência, não é um segundo registro.

Após incorporar a mudança à branch usada pelo cliente, abra uma sessão nova no projeto confiável e confirme o registro:

```sh
codex mcp list
claude mcp list
```

No Claude Code, confira também /mcp e aprove o servidor de projeto se o cliente solicitar. No Codex, confirme a política de confiança do projeto. Peça a cada agente: "Use openaiDeveloperDocs para localizar a documentação de configuração MCP do Codex e cite a URL oficial." A configuração estática e a paridade podem ser validadas pelo CI; isso não comprova conectividade, aprovação local ou disponibilidade em sessão hospedada. Não instale novamente o mesmo servidor em escopo de usuário.

O servidor deve ser usado sob demanda; não envie dados pessoais, clínicos ou segredos nas buscas. Se indisponível, use os domínios oficiais. Consulte a [avaliação do plugin](openai-developers-plugin.md) antes de instalar, pois o plugin Claude inclui um servidor equivalente. Nenhuma credencial ou configuração de conta foi alterada.
