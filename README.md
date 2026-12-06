# AI Document Intelligence

**Automação inteligente de documentos fiscais com Python, FastAPI, n8n e IA local.**

Sistema desenvolvido para automatizar o recebimento, a leitura, a interpretação, a validação e o registro de documentos fiscais em PDF, com rastreabilidade, prevenção de duplicidades e revisão humana.

## 1. Visão geral

O projeto automatiza uma rotina que tradicionalmente exige abrir documentos, localizar informações fiscais, preencher planilhas e conferir os dados manualmente.

A solução combina extração determinística em Python com interpretação por inteligência artificial, permitindo automatizar tarefas repetitivas sem depender exclusivamente das respostas do modelo.

**Tecnologias utilizadas:**

- Python e FastAPI — API de processamento e validação.
- pdfplumber — extração textual de PDFs.
- Ollama com Qwen 2.5 3B — interpretação local dos documentos.
- n8n — orquestração dos workflows.
- Gmail — recebimento de documentos e notificações.
- Google Sheets — registro de documentos, revisões e decisões humanas.
- Pytest e HTTPX — testes automatizados.
- Git e GitHub — versionamento.

## 2. Arquitetura da solução

### Workflow principal — Processamento documental

1. Recebimento do documento pelo Gmail.
2. Normalização e envio do PDF para o FastAPI.
3. Extração do texto e geração do identificador SHA-256 do arquivo.
4. Interpretação das informações pelo Ollama.
5. Validação financeira e fiscal pelo Python.
6. Classificação do documento como aprovado ou encaminhado à revisão.
7. Consulta ao Google Sheets para prevenção de duplicidade por arquivo.
8. Registro do resultado e notificação quando aplicável.

### Workflow complementar — Decisões humanas

O segundo workflow consulta decisões registradas na planilha de revisão manual.

A solução contempla verificações de decisão, responsável, existência de documento vinculado e compatibilidade da identidade fiscal.

A associação de documentos por chave NF-e foi testada com registros controlados. O fluxo de reconciliação ainda requer salvaguardas adicionais antes de ser considerado pronto para produção.

## 3. Funcionalidades implementadas

### Processamento de PDFs

- Recebimento de arquivos PDF.
- Verificação de arquivo e limite de tamanho.
- Extração de texto.
- Identificação de documentos sem texto extraível.
- Geração de identificador SHA-256 para cada arquivo.

### Extração híbrida

O Ollama interpreta os campos do documento, enquanto funções determinísticas do Python recuperam identificadores fiscais diretamente do texto.

A abordagem reduz a dependência de respostas generativas para informações estruturadas.

### Validação fiscal

- Verificação estrutural e matemática da chave de acesso NF-e.
- Extração do número da nota e da chave de acesso.
- Comparação dos identificadores extraídos com os informados pela IA.
- Comparação do CNPJ e do número da nota com os dados codificados na chave NF-e.
- Encaminhamento de inconsistências para revisão.

**Limitação:** a validação matemática da chave não comprova autenticidade ou autorização fiscal perante a SEFAZ.

### Validação financeira

- Extração do valor total diretamente do texto do documento, nos formatos tratados pela API.
- Comparação com o valor interpretado pela IA.
- Identificação de divergências.
- Preservação dos valores originais para auditoria.

### Controle de duplicidade e revisão

- Consulta de registros por identificador SHA-256.
- Prevenção de registros duplicados nos caminhos testados.
- Encaminhamento de documentos inconsistentes à revisão manual.
- Registro de motivos e informações de auditoria.
- Registro de decisões humanas.
- Testes controlados de reconciliação entre documentos.

O hash identifica arquivos binariamente idênticos. PDFs diferentes referentes à mesma nota fiscal exigem comparação adicional de identidade fiscal.

## 4. Estrutura de dados

O Google Sheets utiliza duas abas principais:

**Documentos Aprovados:** registros dos documentos processados, seus identificadores e dados fiscais.

**Revisão Manual:** histórico de inconsistências, decisões humanas, identificadores fiscais e possíveis vínculos com documentos aprovados.

Os dados de revisão são preservados para permitir rastreabilidade das decisões.

## 5. Endpoints da API

| Método | Endpoint | Finalidade |
|---|---|---|
| GET | `/status` | Verificar disponibilidade da API |
| POST | `/upload` | Receber PDF e extrair seu conteúdo |
| POST | `/validar` | Validar dados fiscais e financeiros |

A documentação interativa fica disponível em:

http://127.0.0.1:8000/docs

## 6. Instalação

Clone o repositório:

```bash
git clone https://github.com/samirmartinez1508-droid/AI-Document-Intelligence.git
cd AI-Document-Intelligence
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows — PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

### Iniciar o FastAPI

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Acesse http://127.0.0.1:8000/docs.

### Integrações

O processamento completo também utiliza instalações e configurações locais do n8n e do Ollama, incluindo o modelo `qwen2.5:3b`.

As credenciais do Gmail e Google Sheets devem ser configuradas no n8n. Não devem ser publicadas no repositório.

O código Python pode ser testado independentemente dessas integrações.

## 7. Testes automatizados

O projeto possui uma suíte de testes com Pytest, incluindo os seguintes cenários:

- Chave fiscal matematicamente válida.
- Chave fiscal inválida.
- Aprovação de documento consistente.
- Conflito no número da nota.
- Conflito de CNPJ.
- Divergência financeira.
- Chave incorreta informada pela IA.
- Ausência de identificadores na resposta da IA.
- Divergência entre número da nota no PDF e na chave NF-e.

Para executar:

```bash
python -m pytest test_main.py -v
```

Esses testes verificam a lógica da API. A cobertura ponta a ponta do n8n e do Google Sheets depende de testes de integração separados.

## 8. Métricas e resultados

### Baseline manual

Foi realizada uma medição manual de referência para o processamento de uma nota fiscal:

**7 minutos por documento**, em uma observação.

### Amostra preliminar do workflow principal

Foram registradas cinco durações no histórico do n8n:

| Resultado | Tempo |
|---|---:|
| Revisão manual | 0,672 s |
| Aprovado | 6,392 s |
| Revisão manual | 19,278 s |
| Aprovado | 23,781 s |
| Duplicado | 17,946 s |

**Indicadores da amostra:**

- 5 execuções observadas.
- Duração média: 13,614 segundos.
- Mediana: 17,946 segundos.
- 40% classificados como aprovados.
- 40% encaminhados à revisão manual.
- 20% classificados como duplicados.

A execução de 0,672 segundo necessita de verificação adicional quanto à abrangência do fluxo percorrido.

### Interpretação

A diferença entre a medição manual de 7 minutos e os tempos automatizados indica potencial de redução do tempo operacional.

Entretanto, a amostra é pequena e não inclui uma medição completa do esforço humano nas revisões. Portanto, não constitui comprovação de economia líquida, produtividade média em produção ou ROI financeiro.

## 9. Limitações e próximos cuidados

Antes de utilizar a solução em produção, ainda são necessários:

- Verificar a proteção contra sobrescrita de vínculos preexistentes.
- Tratar falhas parciais entre atualizações das duas planilhas.
- Revisar o tratamento de registros históricos incompletos.
- Validar os caminhos de aprovação após revisão e associação rejeitada.
- Ampliar os testes de integração e a amostra de desempenho.
- Definir controles de acesso, retenção e proteção de dados dos documentos processados.

O projeto deve ser interpretado como um protótipo funcional de engenharia de automação, não como um serviço oficial de autenticação fiscal.

## 10. Objetivo técnico

Este projeto demonstra a aplicação conjunta de:

**Engenharia de automação, integração de APIs, processamento documental, validação determinística, IA local, auditoria, tratamento de exceções e testes automatizados.**

O princípio central é utilizar a IA para interpretação, mantendo regras verificáveis para decisões críticas.

---

**Projeto de portfólio — Engenharia de Automação e Inteligência Artificial.**

## Fluxo de desenvolvimento

Este projeto utiliza Git para controle de versões.

Novas funcionalidades e melhorias são desenvolvidas em branches
separadas antes de serem integradas à branch principal (`main`).

As alterações devem ser verificadas por testes automatizados
antes da integração.