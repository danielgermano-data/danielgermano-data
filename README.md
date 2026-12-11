# Daniel Germano

**IA aplicada e automação de processos** · São Paulo, SP

Sou estagiário de Engenharia de Dados e estudante de Análise e Desenvolvimento de Sistemas. Nos meus projetos pessoais, uso Python, APIs e n8n para automatizar tarefas como preparar um orçamento ou conferir uma ordem de compra. Busco oportunidades de estágio ou júnior em IA e automação.

[Portfólio](https://danielgermano-data.github.io/) · [LinkedIn](https://www.linkedin.com/in/danielgerm/) · [E-mail](mailto:danielgermano.mic@gmail.com)

## CotaFlux · Do pedido à reserva de equipamentos

Um cliente pede um projetor e um microfone por mensagem. O fluxo no n8n envia o texto à API, o modelo local Qwen identifica os itens e o sistema calcula a diária. A pessoa responsável confere o orçamento e aprova a reserva.

No teste com preços publicados por uma locadora, o projetor de **R$ 120** e o microfone de **R$ 110** geraram uma proposta de **R$ 230**. Reenviar a mensagem manteve o mesmo orçamento. Depois da aprovação, o sistema impediu uma segunda reserva do único projetor disponível no estoque de teste.

[Ver código e executar](https://github.com/danielgermano-data/cotaflux) · [Conferir a execução com n8n e IA](https://github.com/danielgermano-data/danielgermano-data/blob/main/projetos/validacao-publica/execucao-n8n-ia.json) · [Ver testes da API e da interface](https://github.com/danielgermano-data/cotaflux/actions/workflows/verificar.yml)

<a href="https://github.com/danielgermano-data/cotaflux"><img src="https://raw.githubusercontent.com/danielgermano-data/cotaflux/main/docs/demonstracao.png" alt="Interface do CotaFlux com os orçamentos de locação e a disponibilidade dos equipamentos" width="690"></a>

## Outras automações que você pode conferir

### Pedido em Dia · Conferência de compras em PDF

A API recebe anexos de e-mail e extrai fornecedor, quantidades e valores com referência à página. Em um teste com documentos públicos do Conselho Regional de Contabilidade de Minas Gerais, o sistema leu **quatro ordens de compra em três anexos**. O reenvio do e-mail manteve três registros. As quatro ordens seguiram para uma pessoa conferir com o cadastro interno.

[Ver código e exemplos](https://github.com/danielgermano-data/danielgermano-data/tree/main/projetos/pedido-em-dia) · [Comparar os resultados com as páginas dos PDFs](https://github.com/danielgermano-data/danielgermano-data/blob/main/projetos/validacao-publica/README.md#pedido-em-dia)

### Leitor de Retificações · Qual prazo está valendo?

O leitor compara editais e erratas de pregões e indica o arquivo, a página e o trecho que sustentam a resposta. No pregão 31/2025 de Poxoréu, identificou a mudança de **12 para 30 de setembro**, com encerramento às **08h59**. A bateria pública cobre 14 cenários, incluindo avisos de suspensão e documentos que exigem revisão.

[Ver código e documentos](https://github.com/danielgermano-data/leitor-de-retificacoes) · [Ver os 14 resultados](https://github.com/danielgermano-data/leitor-de-retificacoes/blob/main/validacao/resultado.txt)

## Engenharia de dados

Também trabalho com SQL, PostgreSQL e qualidade de dados. No **BankGuard**, uma API permite consultar transações processadas pelo pipeline. No **RetailFlow**, a validação com dados da Olist reconciliou 1.341 pedidos entregues e 1.528 itens no PostgreSQL.

[BankGuard](https://github.com/danielgermano-data/bankguard) · [RetailFlow Analytics](https://github.com/danielgermano-data/retailflow-analytics) · [Fontes e resultados dos demais projetos](https://github.com/danielgermano-data/danielgermano-data/blob/main/projetos/dados-publicos.md)

<details>
<summary>English summary</summary>

I am a Data Engineering intern and a Systems Analysis and Development student based in São Paulo, Brazil. My personal projects use Python, APIs and n8n to automate equipment rental quotes and purchase order checks. I am looking for internship or junior roles in applied AI and workflow automation.

</details>
