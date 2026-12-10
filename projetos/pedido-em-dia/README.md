# Pedido em Dia

Conferência de pedidos de compra recebidos por e-mail. O serviço lê o PDF, compara fornecedor, itens e valores com um cadastro de pedidos e encaminha divergências para uma fila de revisão. Cada decisão preserva as linhas do documento e a página de origem.

![Conferência de um documento com total divergente](docs/demonstracao.png)

[Ver a demonstração animada](docs/fluxo.gif) · [Consultar os testes com IA](docs/validacao.md)

**Teste com ordens de compra públicas.** O leitor reconhece as páginas de ordem no formato do CRCMG dentro de um processo em PDF, extrai número, fornecedor, quantidade e valores e compara os totais. A conferência com o cadastro interno exige revisão humana. [Documentos oficiais e resultados por página](../validacao-publica/README.md)

**Experimente:** abra o PDF “Total divergente”. O documento declara **R$ 111,50**, mas as três unidades a R$ 30,50 somam **R$ 91,50**. Examine as evidências e registre uma decisão com justificativa.

## Como executar

Python 3.12. Na pasta do projeto:

```bash
python -m venv .venv
```

Ative o ambiente com `.venv\Scripts\Activate.ps1` no PowerShell ou `source .venv/bin/activate` no Linux/macOS. Depois execute:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8012
```

Abra [Conferência de compras](http://127.0.0.1:8012) ou a [documentação da API](http://127.0.0.1:8012/docs). Há seis PDFs fictícios e um e-mail com dois anexos em [exemplos](exemplos/). Para processar esse e-mail, abra outro terminal com o ambiente ativado:

```bash
python importar_email.py exemplos/entrada.eml
```

O importador lê a estrutura MIME, extrai os anexos e faz a mesma requisição HTTP usada pelo fluxo do Outlook. Repetir o comando com os mesmos PDFs devolve os registros existentes. A base fica em SQLite. Defina `APP_DB` para escolher outro arquivo.

## Como funciona

```mermaid
flowchart LR
  A[Outlook ou arquivo EML] --> B[Anexo PDF]
  B --> C[Linhas e páginas]
  C --> D[Identificar campos e itens]
  D --> E{Confere com o cadastro?}
  E -->|Sim| F[Registrar]
  E -->|Exceção| G[Fila de revisão]
  G --> H[Decisão e justificativa]
```

- **Extração.** O pypdf lê PDFs com camada de texto. O modo local reconhece dois layouts de exemplo. Com IA habilitada, o modelo classifica linhas e pode identificar campos com rótulos diferentes. O valor precisa estar presente no texto. O registro guarda a classificação do modelo e o texto usado para conferir cada campo.
- **Conferência.** O código calcula quantidade × preço em centavos, compara o total e consulta o pedido e o fornecedor no cadastro fictício. Uma leitura incerta entra na fila. PDFs sem texto precisam de revisão ou OCR externo.
- **Duplicidade.** O mesmo conteúdo, ainda que reenviado com outro nome, recupera o registro pelo SHA-256. Outro arquivo para um número de pedido já em tratamento gera uma exceção própria.
- **Revisão.** O operador pode rejeitar ou marcar como conferido manualmente. O registro conserva o motivo original e a justificativa. A decisão fica no aplicativo e não emite compra, cobrança ou pagamento.

## Integração com o Power Automate

O [pacote do fluxo](power-automate/pedido-em-dia.zip) inclui o gatilho **Office 365 Outlook — When a new email arrives (V3)**, um laço para anexos e a ação HTTP de envio à API. A [definição descompactada](power-automate/fonte/) permite revisar o pacote.

1. Em um ambiente que aceite pacotes de fluxos fora de soluções, abra **Meus fluxos → Importar pacote (legado)** e importe o ZIP como novo fluxo. Associe sua própria conexão do Office 365 Outlook.
2. Em **Conferir documento**, substitua `https://example.invalid/documentos` por um endpoint HTTPS da sua instalação, acessível pelo fluxo. Configure a autenticação usada por esse endpoint. A API aceita `APP_TOKEN` com o cabeçalho `Authorization: Bearer …`. Mantenha credenciais no ambiente e na configuração protegida da conexão.
3. Selecione a pasta de e-mail que quer monitorar. A ação ignora imagens embutidas e arquivos com outras extensões. Conexão corporativa e licenciamento compatível com a ação HTTP dependem do ambiente.
4. Envie [regular.pdf](exemplos/regular.pdf) e [divergente.pdf](exemplos/divergente.pdf) para a caixa de teste e compare a fila com o resultado do importador local.

O pacote foi montado para configuração no seu ambiente. A execução validada para este portfólio usa e-mails MIME e PDFs locais. A importação e a execução dentro de um tenant Microsoft ainda precisam ser verificadas. [Guia de importação da Microsoft](https://learn.microsoft.com/en-us/power-automate/export-import-flow-non-solution).

## Ligar a IA e reproduzir os testes

O modo padrão usa regras. Para habilitar IA, antes de iniciar a API defina `LLM_BASE_URL` (por exemplo `http://127.0.0.1:8080/v1`), `LLM_MODEL` e, se necessário, `LLM_API_KEY`. O servidor configurado deve aceitar Chat Completions com JSON Schema. O texto extraído do PDF é enviado ao provedor selecionado. Os exemplos do repositório são sintéticos.

```bash
python -m unittest discover -s tests -v
python avaliar_modelo.py
```

A suíte verifica reentregas simultâneas, totais divergentes, fornecedor desconhecido, revisão humana, falha do modelo, MIME e estrutura do pacote. O segundo comando requer um modelo e imprime a decisão para quatro PDFs em uma base temporária. [Resultados da validação](docs/validacao.md). Para recriar o ZIP a partir dos JSON, execute `python power-automate/empacotar.py`.

**Limites da demonstração:** PDFs em português, até 2 MB e 12 páginas, cadastro sintético e formatos numéricos brasileiros. A interface é local. O conector corporativo requer implantação e autenticação próprias. Este é um projeto pessoal de portfólio.
