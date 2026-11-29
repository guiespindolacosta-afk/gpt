# Validação estrutural de skills

Em ambiente isolado (Python 3.10+):

```sh
cd estudos/codex
python3 -m venv /tmp/codex-skill-validation-venv
source /tmp/codex-skill-validation-venv/bin/activate
python -m pip install -r scripts/requirements.txt
python scripts/quick_validate.py skills/skill-creator
python scripts/quick_validate.py skills/review-agent
python -m unittest discover -s scripts -p 'test_*.py'
```

O script adaptado usa yaml.safe_load, não executa o Markdown e retorna 0 para válido e 1 para inválido. Use apenas arquivos de origem confiável e de tamanho razoável. Não é certificação de segurança nem verificação integral da especificação Agent Skills; não valida todos os campos opcionais, ferramentas, dependências ou comportamento. Não envia arquivos à rede. O teste usa diretórios temporários. Instalação de dependências é manual; verifique hashes e vulnerabilidades antes de usar. Não foi incorporado o gerador upstream de YAML porque ele sobrescreve agents/openai.yaml; não há necessidade de alterar metadados existentes.

A suíte principal do gpt-oss coleta este arquivo, mas ignora os testes opcionais quando PyYAML não está instalado. Para realmente executar os testes do validador, use o ambiente isolado acima.

## GitHub Actions

O job **Validate Codex study skills** do CI usa um venv separado, instala PyYAML pinado via wheel, confirma sua importação, valida as duas skills e roda os testes unitários. Executa nos mesmos eventos do CI atual, com acesso somente de leitura ao repositório, sem segredos, MCP, SDKs ou agentes. A suíte principal permanece independente. A validação não implica que as skills tenham sido instaladas ou executadas.
