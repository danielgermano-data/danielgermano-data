# Validação do CotaFlux

Em 10 de dezembro de 2026, o mesmo conjunto de quatro mensagens sintéticas foi processado com dois modelos locais. O resultado esperado foi definido por cenário. O critério de acerto comparou o estado final do pedido e o total em centavos quando havia proposta.

| Cenário | Esperado | Qwen2.5 0.5B | Qwen2.5 1.5B |
| --- | --- | --- | --- |
| Dois equipamentos, data e quantidade | Proposta de R$ 285 | Pediu revisão | Proposta de R$ 285 |
| Um projetor e data relativa | Solicitar data completa | Solicitou data | Solicitou data |
| Quatro projetores, estoque de um | Informar falta de estoque | Informou falta | Informou falta |
| Projetor e produto fora do catálogo | Pedir revisão | Pediu revisão | Pediu revisão |

O modelo de 1.5B atingiu **4/4** e o de 0.5B, **3/4**. A amostra cobre os exemplos de demonstração. Uma avaliação de generalização precisa de mensagens independentes, incluindo gírias, alterações de pedido e vocabulário fora do catálogo.

**Reprodução.** Python 3.12, modelos Qwen2.5 Instruct em GGUF Q4_K_M, inferência na CPU com llama-cpp-python 0.3.2, temperatura 0 e semente 417. O cliente solicitou saída estruturada por esquema JSON. Execute `python avaliar_modelo.py` da raiz com o servidor configurado. Os modelos e a base de trabalho ficam fora do repositório. [Saída 0.5B](avaliacao-0.5B.json) · [Saída 1.5B](avaliacao-1.5B.json)

**Fluxo e interface.** A suíte verifica a aprovação concorrente, a repetição de eventos, as mensagens incompletas, a validação dos itens e o tratamento de falhas do provedor. A demonstração foi capturada no navegador em uma base SQLite temporária. A interface também foi verificada com largura de 375 pixels. [Gravação do fluxo](fluxo.gif)

**Integração n8n.** O fluxo foi importado e ativado em uma instância local do n8n 2.50.9. O webhook recebeu um pedido sem data, a resposta com a data completa, a repetição dessa resposta e um pedido acima do estoque. A proposta de R$ 240,00 manteve o mesmo identificador na reentrega. O cenário foi executado com os dois extratores. [Execução com regras](webhook.json) · [Execução com Qwen2.5 1.5B](webhook-ia.json)
