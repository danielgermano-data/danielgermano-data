# CotaFlux

Automação de orçamentos para uma locadora de equipamentos. Uma mensagem vira uma proposta com data, itens e preços. O operador aprova a proposta e o sistema reserva as unidades disponíveis para a diária.

![Demonstração da mesa de locações](docs/demonstracao.png)

[Ver a ficha no celular](docs/celular.png) · [Assistir no navegador (51 s)](https://danielgermano-data.github.io/#cotaflux) · [Baixar a gravação](docs/cotaflux.mp4) · [Ver a animação da versão anterior](docs/fluxo.gif) · [Consultar os testes com IA](docs/validacao.md)

**Teste com preços publicados.** O verificador lê três diárias no site da Eletropeças TI e as carrega na API por meio de `COTA_DIARIAS_JSON`. O arquivo associa cada SKU ao preço inteiro em centavos. O estoque e a reserva são locais. [Fontes, valores e execução reproduzível](https://github.com/danielgermano-data/danielgermano-data/tree/main/projetos/validacao-publica)

**Experimente:** envie “Preciso de 2 caixas de som e 1 microfone para 20/09/2035”. Com o catálogo de demonstração, o total é **R$ 285,00**. Aprove pelo CRM e reenvie o mesmo evento para verificar a proteção contra duplicidade.

## Interface

A mesa reúne o painel de locações, a ficha do orçamento, o acompanhamento da automação e a disponibilidade por data. O gráfico diferencia unidades livres e reservadas. A aprovação humana atualiza o saldo da diária escolhida. O campo de data aceita um link direto, por exemplo `/?dia=2027-01-24`.

A referência visual é o estudo [Tavli CRM, de Tetiana Butenko](https://www.behance.net/gallery/256453667/Tavli-CRM-SaaS-UX-UI-Design). A interface usa Fixel, da MacPaw, com a [licença incluída no projeto](interface/fontes/OFL.txt). Para reproduzir os valores do vídeo, defina `COTA_DIARIAS_JSON` como `docs/diarias-publicas.json` ao iniciar a aplicação.

## Como executar

Python 3.12. Na pasta do projeto:

```bash
python -m venv .venv
```

Ative o ambiente com `.venv\Scripts\Activate.ps1` no PowerShell ou `source .venv/bin/activate` no Linux/macOS. Depois execute:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8011
```

Abra [Mesa de locações](http://127.0.0.1:8011) ou [documentação interativa da API](http://127.0.0.1:8011/docs). A demonstração padrão usa um extrator de regras em português, um catálogo de três equipamentos e um CRM local em SQLite. O campo `motor` identifica o extrator utilizado em cada evento.

## Fluxo n8n

```mermaid
flowchart LR
  A[Webhook n8n] --> B[Interpretar mensagem]
  B --> C[Consultar estoque e montar proposta]
  C --> D{Dados completos?}
  D -->|Sim e há estoque| E[CRM local]
  D -->|Pendência| F[Devolver pergunta ou exceção]
  E --> G[Aprovação humana]
  G --> H[Reservar estoque por data]
```

1. Com a API em execução, abra uma instância local do n8n 2.x. Em um terminal com Node.js 24, a versão usada no projeto pode ser iniciada com `npx n8n@2.50.9 start`.
2. Importe [cotaflux.json](n8n/cotaflux.json) no editor. Os dois nós HTTP usam a API em `127.0.0.1:8011`. Se o n8n estiver em contêiner ou outra máquina, ajuste a URL dos dois nós para o endereço da API acessível a partir dele.
3. Clique em **Listen for test event** e envie a mensagem abaixo. Com o fluxo publicado, use o caminho `/webhook/cotaflux`. A resposta do último nó é o resultado da cotação.

```json
{"evento":"loc-001","conversa":"demo-01","texto":"Preciso de 2 caixas de som e 1 microfone para 20/09/2035"}
```

Exemplo em PowerShell, com o editor aguardando o evento de teste:

```powershell
$mensagem = @{ evento = 'loc-001'; conversa = 'demo-01'; texto = 'Preciso de 2 caixas de som e 1 microfone para 20/09/2035' }
Invoke-RestMethod -Method Post -Uri http://localhost:5678/webhook-test/cotaflux -ContentType 'application/json' -Body ($mensagem | ConvertTo-Json)
```

A tela envia os pedidos a `POST /mesa/solicitar`. Por padrão, essa rota executa o mesmo processamento local de `POST /solicitacoes`. Para passar pelo fluxo publicado, defina `COTA_WEBHOOK_URL` na API com a URL do webhook (por exemplo, `http://127.0.0.1:5678/webhook/cotaflux`). O n8n chama `POST /interpretacoes` e depois `POST /eventos/{evento}/processar`. Uma falha entre as etapas permite repetir o evento. O identificador `conversa` mantém o rascunho enquanto falta data ou equipamento. Envie uma correção como novo `evento`, na mesma `conversa`; uma lista explícita substitui os itens do rascunho.

## Usar um modelo real

Configure um servidor compatível com Chat Completions e saída estruturada por JSON Schema. Antes de iniciar a API, defina as variáveis no terminal. Um exemplo para um servidor local que exponha o alias `local`:

```powershell
$env:LLM_BASE_URL = 'http://127.0.0.1:8080/v1'
$env:LLM_MODEL = 'local'
```

Se o provedor exigir uma chave, defina `LLM_API_KEY` no ambiente. O serviço envia a mensagem ao provedor configurado. O modelo propõe SKU, quantidade e trecho de origem. O servidor confere os itens reconhecíveis, calcula o preço em centavos e verifica estoque novamente ao aprovar. Uma resposta indisponível retorna 503 e permite nova tentativa.

## O que testar

| Entrada ou ação | Resultado esperado |
| --- | --- |
| “2 caixas de som para sábado”, seguido de “20/09/2035” na mesma conversa | Solicita data exata e prepara a proposta de R$ 240 |
| “4 projetores para 20/09/2035” | Informa a quantidade disponível e evita criar a proposta |
| Mesmo evento recebido duas vezes | Devolve o resultado original e mantém uma oportunidade |
| Duas propostas para o único projetor da mesma data | A primeira aprovação reserva a unidade; a seguinte encontra conflito |
| Produto desconhecido ou quantidade incerta | Encaminha para revisão quando o extrator sinaliza a dúvida |

```bash
python -m unittest discover -s tests -v
python avaliar_modelo.py
```

O primeiro comando roda sem provedor. O segundo exige `LLM_BASE_URL` e imprime os resultados de quatro mensagens fictícias em banco temporário. [Resultados da validação](docs/validacao.md).

### Testes da interface

O roteiro cria pedidos em um banco temporário, aprova uma reserva e força uma falha de conexão para testar o reenvio. Percorre as quatro telas, testa as margens do painel, a ampliação do texto, a ficha com valores de seis dígitos e mensagens com códigos longos. O cenário móvel usa toque emulado nos perfis Pixel 7 e iPhone 13.

```bash
python -m pip install playwright
python -m playwright install chromium firefox webkit
python tests/verificar_interface.py
```

Em Linux, use `python -m playwright install --with-deps chromium firefox webkit` para instalar também as bibliotecas de sistema. Para salvar as imagens da execução, acrescente `--capturas capturas` ao último comando.

## Escopo

Projeto pessoal de portfólio. O CRM é a mesa de oportunidades deste aplicativo. A reserva cobre uma única diária e a precisão de extração depende do vocabulário e do modelo. O webhook recebe texto por HTTP; a demonstração dispensa conta de mensageria ou de CRM comercial. Para separar bases locais, defina `APP_DB`. No uso entre serviços, configure `APP_TOKEN` e um cabeçalho `Authorization: Bearer …` nos nós HTTP. A interface de demonstração foi desenhada para uso local sem token.
