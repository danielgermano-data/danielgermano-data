# Validação do Pedido em Dia

Em 10 de dezembro de 2026, quatro PDFs com dados sintéticos foram processados com dois modelos locais. O critério de acerto foi o destino de cada documento no fluxo: registro automático ou fila de revisão.

| Documento | Esperado | Qwen2.5 0.5B | Qwen2.5 1.5B |
| --- | --- | --- | --- |
| Pedido regular de R$ 124,80 | Registro automático | Revisão | Registrado |
| Total de R$ 111,50 com itens de R$ 91,50 | Revisão | Revisão | Revisão |
| Fornecedor desconhecido | Revisão | Revisão | Revisão |
| Pedido de R$ 49,90 com rótulos alternativos | Registro automático | Registrado | Registrado |

O modelo de 1.5B atingiu **4/4** e o de 0.5B, **3/4** na decisão final. O menor mandou um pedido válido para revisão. O PDF com rótulos alternativos exercita uma contribuição específica do modelo: as regras locais sozinhas encaminham esse arquivo para revisão. Os resultados das linhas e os motivos de cada decisão estão nos JSON abaixo. A amostra cobre documentos sintéticos com camada de texto e layouts conhecidos.

**Reprodução.** Python 3.12 e Qwen2.5 Instruct GGUF Q4_K_M. Os testes de inferência usaram CPU, llama-cpp-python 0.3.2, temperatura 0 e semente 417. Para reproduzir, configure um servidor compatível com o formato descrito no README e execute `python avaliar_modelo.py`. [Saída 0.5B](avaliacao-0.5B.json) · [Saída 1.5B](avaliacao-1.5B.json)

**Validação operacional.** Os testes automatizados cobrem leitura de e-mail MIME, PDFs com e sem texto, duplicidade, divergência de valores, retomada após falha e decisão humana. A demonstração foi gravada no navegador usando a API local e também verificada com largura de 375 pixels. O ZIP do Power Automate passou pela verificação estrutural de integridade, definição, gatilho e contrato HTTP. A importação do pacote em um tenant Microsoft e o disparo por uma caixa real do Outlook ainda precisam ser validados. [Gravação do fluxo](fluxo.gif)

**Integração por e-mail.** O importador enviou os dois PDFs do e-mail de exemplo à API com Qwen2.5 1.5B. O pedido regular foi registrado e o pedido divergente foi para revisão. Reprocessar o mesmo e-mail preservou os dois registros. [Resultado da execução](email-ia.json)
