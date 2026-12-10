# Teste com dados públicos brasileiros

Em 10 de dezembro de 2026, o CotaFlux recebeu preços publicados por uma locadora e o Pedido em Dia processou três anexos derivados de processos de compra oficiais. Cada execução usa bancos SQLite vazios. O verificador baixa as fontes, confere a versão dos PDFs por SHA-256 e compara as respostas das APIs com os valores transcritos dos originais. [Código do verificador](../verificar_fontes_publicas.py) · [Execução HTTP com regras](execucao-regras.json)

## CotaFlux

A página da Eletropeças TI anuncia diárias de R$ 120,00 para o projetor multimídia, R$ 110,00 para o microfone sem fio de mão e R$ 120,00 para a caixa amplificada. O verificador extrai a tarifa de uma diária de cada equipamento e a fornece à API em centavos. Os preços são públicos. As mensagens, a data de locação e as quantidades em estoque pertencem ao cenário de teste. [Tabela original da locadora](https://eletropecasti.com.br/locacao/)

| Entrada ou ação | Resultado observado |
| --- | --- |
| Uma diária de um projetor e um microfone | Proposta de R$ 230,00 aguardando aprovação |
| Reenvio do mesmo evento | Mesma proposta e mesmo identificador |
| Aprovação e nova solicitação de projetor na mesma data | Reserva aprovada no estoque local e segunda solicitação devolvida por falta de unidade |
| Duas caixas de som por uma diária | Proposta de R$ 240,00 |

O mesmo conjunto passou pelo webhook do n8n 2.50.9 e pelo modelo Qwen2.5 1.5B Instruct Q4_K_M executado localmente. O modelo identificou os equipamentos e as quantidades. A API calculou os preços e administrou a reserva. [Respostas obtidas pelo n8n e pela IA](execucao-n8n-ia.json)

## Pedido em Dia

O importador enviou um e-mail MIME de teste, com três anexos, à API por HTTP. Processou duas vezes a mesma mensagem e manteve três registros. Os documentos contêm quatro ordens. Para cada uma, o verificador compara o número, o fornecedor, a página, a quantidade, o valor unitário, o subtotal impresso e o total. A leitura das tabelas e a aritmética usam regras. As quatro ordens permaneceram na fila de revisão para conferência com o cadastro interno do comprador.

| Ordem | Página do original | Quantidade × valor unitário | Total impresso | Fonte |
| --- | --- | ---: | ---: | --- |
| 12710 | 4 | 1 × R$ 647,50 | R$ 647,50 | [Processo 111/2025](https://crcmg.org.br/wp-content/uploads/2025/06/Portal-18.pdf#page=4) |
| 12711 | 5 | 1 × R$ 1.942,50 | R$ 1.942,50 | [Processo 111/2025](https://crcmg.org.br/wp-content/uploads/2025/06/Portal-18.pdf#page=5) |
| 13896 | 4 | 1 × R$ 220,00 | R$ 220,00 | [Processo 277/2025](https://crcmg.org.br/wp-content/uploads/2025/12/Portal-5.pdf#page=4) |
| 12462 | 15 | 2 × R$ 60,00 | R$ 120,00 | [Processo 177/2024](https://crcmg.org.br/wp-content/uploads/2024/11/PROCESSO-COMPLETO-8.pdf#page=15) |

Os processos 111 e 277 entraram na API como PDFs integrais. O processo 177 tem 25 páginas e 6.623.891 bytes. Como a API aceita até 12 páginas e 2 MB, o verificador extrai a página 15 do PDF original e envia essa página como anexo. No JSON, ela aparece como página 1 do anexo e página 15 do original. O recebimento por uma caixa do Outlook depende de validação em um ambiente Microsoft.

## Resultado da versão anterior

No commit `6e9c0fc`, o catálogo de demonstração calculou R$ 225,00 para um projetor e um microfone. Os processos 111 e 277 entraram em revisão sem valores extraídos. A versão deste teste aceita preços externos e reconhece a tabela de ordens do CRCMG. A amostra documenta o comportamento para esse formato e para estes preços. [Resultados anteriores à adaptação](antes-dos-ajustes.json)

## Reproduzir

Com Python 3.12 e acesso à internet, execute na raiz do repositório:

```bash
python -m pip install -r projetos/pedido-em-dia/requirements.txt
python projetos/verificar_fontes_publicas.py --saida resultado.json
```

O comando inicia as duas APIs em portas locais, reprocessa as entradas e grava as respostas verificadas. Uma mudança de preço ou de arquivo na fonte interrompe a comparação com os valores desta coleta. No GitHub Actions, o job `fontes-publicas` executa a versão sem modelo e publica o JSON quando a conferência passa.

Para repetir pelo fluxo de IA, inicie o modelo local compatível com JSON Schema, defina `LLM_BASE_URL` e `LLM_MODEL`, e ative o [fluxo n8n do CotaFlux](../cotaflux/n8n/cotaflux.json) apontando para a API na porta 8011. Acrescente `--ia --webhook http://127.0.0.1:5688/webhook/cotaflux` ao comando e ajuste a porta do webhook para a da sua instância.
