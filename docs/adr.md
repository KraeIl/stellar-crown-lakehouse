# Decisões de arquitetura

## Raw e reconstrução

Raw guarda o JSON recebido, sem reserialização, com chave da coleção e data do snapshot. A escrita condicional evita sobrescrita. Silver e Gold são reconstruíveis, com Parquet e contratos explícitos. O arquivo de histórico é opcional e usa a data registrada pelo snapshot. PTAX e CDI históricos são consultados nas APIs oficiais do BCB com datas explícitas.

## Modelo dimensional e comparações

A Gold tem grão diário por coleção, produto e acabamento. O câmbio aplicado é o último fechamento da PTAX com data menor ou igual à observação. Nas métricas com um exemplar por carta, o acabamento com maior preço observado representa a carta no dia. O índice das coleções usa a primeira data com maior cobertura simultânea. Concentração usa o último dia de cada coleção e exibe a data. Volatilidade usa retornos entre dias consecutivos.

## Carteiras

A carteira própria foi revisada para diversificar até R$ 300 no selado acessível de maior preço, até R$ 500 em cinco cartas distintas acessíveis (R$ 100 por carta) e reservar pelo menos R$ 200 em CDI. As sobras rendem CDI. A decisão, seus limites e a estratégia original estão registrados no [ADR-003](adr/003-carteiras.md). Selado prioriza Booster Box e usa o selado mais caro disponível no primeiro dia se a caixa estiver sem preço. A cesta das dez cartas tem orçamento de R$ 100 por carta. As compras usam PTAX de venda, a liquidação usa PTAX de compra, e o cenário padrão assume taxa de venda de 15%. O dashboard exibe as duas avaliações.
