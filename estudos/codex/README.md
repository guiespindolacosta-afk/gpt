# Codex — kit de estudo (skills não instaladas)

Revisão upstream: [0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2](https://github.com/openai/codex/commit/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2), consultada em 29/11/2026. Não é uma cópia do runtime do Codex. O projeto continua sendo uma cópia de estudo do gpt-oss.

- [Referências técnicas](references.md) e [manifesto de fontes](upstream-sources.json).
- [Skill creator](skills/skill-creator/SKILL.md) e [Review agent](skills/review-agent/SKILL.md): adaptações para leitura explícita, fora das pastas de descoberta automática. Não substituem as skills nativas nem a versão canônica pessoal no Notion.
- [Validação local e CI](scripts/README.md): verificação estrutural, sem executar instruções das skills.
- [MCP de documentação](configuration/README.md): configuração de projeto compartilhada; conexão real depende do cliente. [Avaliação do plugin Developers](configuration/openai-developers-plugin.md).
- [Exemplos SDK](sdk-examples/README.md): execução manual em ambiente descartável, nunca em CI automaticamente.

## Exemplos oficiais para estudo

- [create-statusline](skills/create-statusline/SKILL.md) reúne o exemplo em Python e os tipos usados pelo rodapé do CLI.
- [imagegen](skills/imagegen/SKILL.md) reúne exemplos de prompts, scripts de geração e edição de imagens e a licença do pacote.

## Criação de skills e exemplos dos SDKs

- [Inicializador de skills](skills/skill-creator/scripts/init_skill.py), [gerador de metadados](skills/skill-creator/scripts/generate_openai_yaml.py) e [guia de openai.yaml](skills/skill-creator/references/openai_yaml.md). Os scripts usam Python e PyYAML.
- [Exemplos Python](sdk-examples/python) de eventos em streaming, retomada de conversa e tratamento de erros. Cada pasta contém as versões síncrona e assíncrona. As adaptações usam o SDK `openai_codex` instalado e seu runtime.
- [Exemplos TypeScript](sdk-examples/typescript) de respostas estruturadas com JSON Schema ou Zod. Ambos usam `@openai/codex-sdk`. O exemplo Zod usa também `zod` v3 e `zod-to-json-schema` e valida a resposta recebida.

## Segurança e licença

O upstream Codex e os SDKs consultados usam Apache-2.0. O texto da licença upstream acompanha este kit em [LICENSE.upstream](LICENSE.upstream). As adaptações e o validador têm atribuição e modificações identificadas; ver [NOTICE.md](NOTICE.md). Nenhum binário, chave, token, log pessoal, material clínico ou dependência instalada é incluído. O validador usa PyYAML (MIT; instalação isolada); SDKs são dependências opcionais, não adicionadas ao projeto principal. Revisar versões, licenças transitivas, vulnerabilidades e origem do pacote antes de instalar; não houve auditoria dinâmica da cadeia de dependências. Os links não habilitam ferramentas.

A sandbox de arquivos não limita por si só ferramentas MCP remotas. Use perfil isolado sem MCPs autenticados, não conceda escrita externa, e não passe dados sensíveis a agentes. Não acione Claude ou Notion nem modifique a ponte como efeito colateral. As regras de AGENTS.md permanecem válidas.
