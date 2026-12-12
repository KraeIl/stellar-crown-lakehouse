# Reconstrução retrospectiva das carteiras — 12/12/2026

Esta evidência preserva o cálculo original, anterior à revisão 2 da carteira própria. Consulte a [decisão posterior](../adr/003-carteiras.md).

A carga inicial validada contém 40 snapshots históricos autênticos (01/11–10/12) e o primeiro snapshot próprio (11/12). A simulação começa em 01/11, com R$ 1.000 por estratégia. A composição usa exclusivamente os preços e a PTAX conhecidos nessa data, seguindo as regras anteriores de alocação e unidades inteiras.

A reconstrução foi realizada sobre a Gold existente, com a mesma função calculate_portfolios utilizada pelo job diário. Foram publicados e relidos os objetos gold/group_id=23537/carteiras_detalhe.parquet e gold_turma/carteira/group_id=23537/carteira.parquet. O contrato comunitário foi validado antes da publicação.

- 41 dias consecutivos e 5 carteiras, total de 205 linhas em cada Parquet.
- Composição estável ao longo do período, verificada por estratégia.
- Raw, Silver e demais objetos Gold preservados.
- Dashboard validado contra o S3 real em seis abas. Placar: 1/10 selados superam CDI, 3/10 cestas superam dólar.
- O cron e a coleta diária permanecem com a rotina de snapshot do dia; o backfill histórico não será repetido pelo workflow.

| Estratégia | Patrimônio em 11/12 (R$) | Retorno | Drawdown |
|---|---:|---:|---:|
| Selado | 1.013,80 | 1,38% | 0,00% |
| Cesta de raras | 972,37 | -2,76% | -1,51% |
| Própria | 1.013,80 | 1,38% | 0,00% |
| Dólar | 1.058,82 | 5,88% | -3,85% |
| CDI | 1.013,80 | 1,38% | 0,00% |

Valores arredondados. O Booster Box custava R$ 1.665,99 em 01/11; as cinco cartas mais caras custavam entre R$ 183,56 e R$ 506,94. Com as regras previamente adotadas, orçamento total de R$ 1.000 para selados e limite de R$ 100 por carta na estratégia própria, não foi possível adquirir unidades nessas duas carteiras. O saldo permaneceu em CDI. A cesta de raras adquiriu quatro unidades.

Os dados são uma simulação retrospectiva, sem compras efetivas. A série histórica está identificada pelo marcador origem_historico.json na Raw. Não há alegação de coleta própria antes de 11/12.
