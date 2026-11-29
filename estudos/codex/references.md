# Referências técnicas

Use os links versionados para rastreabilidade e a documentação oficial atual para decisões de configuração. Não assuma que uma função experimental ou um recurso do CLI está disponível na nuvem.

- [skill-creator](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/skill-creator/SKILL.md) — adapted.
- [review-agent](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/review-agent/SKILL.md) — adapted.
- [quick_validate](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/skill-creator/scripts/quick_validate.py) — adapted.
- [openai-docs](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/openai-docs/SKILL.md) — link-only.
- [codex-self-knowledge](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/openai-docs/references/codex-self-knowledge.md) — link-only.
- [mcp-diagnostics](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/openai-docs/references/mcp-diagnostics.md) — link-only.
- [prompting-guide](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/openai-docs/references/prompting-guide.md) — link-only.
- [skill-installer](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/skill-installer/SKILL.md) — link-only.
- [config-schema](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/core/config.schema.json) — link-only.
- [python-sdk](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/sdk/python/README.md) — example.
- [typescript-sdk](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/sdk/typescript/README.md) — example.
- [app-server](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/app-server/README.md) — link-only.
- [review-template](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/.github/codex/labels/codex-review.md) — link-only.
- [triage-template](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/.github/codex/labels/codex-triage.md) — link-only.

## Codex CLI e skills oficiais

- [create-statusline](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/create-statusline/SKILL.md) — personalização do rodapé do Codex CLI via MCP, com [exemplo em Python](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/create-statusline/assets/statusline.py).
- [imagegen](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/imagegen/SKILL.md) — geração e edição de imagens para projetos, com [guia de prompts](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/skills/src/assets/samples/imagegen/references/prompting.md).
- [Instalação e compilação](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/docs/install.md) — requisitos do CLI e instruções para compilar a partir do código-fonte.
- [Comandos com barra](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/docs/slash_commands.md) — referência para os comandos interativos do CLI.
- [Memórias do Codex](https://github.com/openai/codex/blob/0c28cdec2bf05c19938a6fe58a251d1cfc1b4eb2/codex-rs/memories/README.md) — documentação da implementação de leitura e gravação de memórias.

## Documentação atual

- [Configuração](https://developers.openai.com/codex/config-reference), [exemplo](https://developers.openai.com/codex/config-sample), [AGENTS.md](https://developers.openai.com/codex/guides/agents-md), [skills](https://developers.openai.com/codex/skills).
- [Execução não interativa](https://developers.openai.com/codex/noninteractive), [segurança](https://developers.openai.com/codex/security), [MCP de documentação](https://developers.openai.com/learn/docs-mcp).

A maior parte dos Markdown em docs/ upstream apenas aponta para o site. Não vendorizamos esses redirecionamentos nem o schema completo. Em caso de divergência, confira o schema/versão do cliente instalado.
