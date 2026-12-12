# Evidência de produção — 12/12/2026

- Coleção Stellar Crown, group_id=23537, bucket tcg no RustFS.
- [Execução de reconstrução manual aprovada](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48934474843), duração 3m12s.
- Secrets configurados no GitHub Actions; valores fora dos commits.
- Agendamento: cron 35 20 * * *, habilitado. Primeira execução diária automática prevista para 12/12/2026, às 20h35 UTC.

## Origem e período

40 arquivos diários de 01/11 a 10/12/2026 foram obtidos do espelho público [PokeFolio](https://github.com/landonrroy/pokefolio-data/tree/main/data/2026). Para cada arquivo foi extraído exclusivamente o membro AAAA-MM-DD/3/23537/prices, validado o JSON, productId, acabamento e campos de preço. A Raw conserva os bytes do snapshot e publica origem_historico.json. Total de preços no histórico: 13.424.

A observação própria de 11/12 tem 336 linhas, recuperadas da resposta TCGCSV original do cassette, gravada nessa data (HTTP Date 11/12/2026 20:24 UTC); catálogo e grupos consultados antes da atualização seguinte, com last-updated.txt de 11/12 às 20:06 UTC. PTAX e CDI foram coletados nas APIs oficiais do BCB, incluindo a janela anterior para ASOF e histórico de taxas. Dias de CDI ainda não publicados recebem flag provisória.

## Contagem e validação

| Indicador | Resultado |
|---|---:|
| Objetos da Raw própria (sem marcador) | 133 |
| Parquets da Silver própria | 45 |
| Parquets da Gold própria | 7 |
| Parquet de carteira comunitária próprio | 1 |
| Objetos de quarentena próprios | 0 |
| Produtos próprios | 212 |
| Dias com preços próprios, incluindo histórico | 41 |
| Período | 01/11–11/12/2026 |
| Preços próprios | 13.760 |
| Market price próprio não nulo USD | 13.394 |
| Market price próprio não nulo BRL | 13.394 |
| Fato de preços consolidado | 112.941 |
| Coleções no fato | 15 |
| Duplicidades por chave do fato | 0 |
| Linhas de fato com data PTAX posterior | 0 |
| Linhas de carteira própria | 5 |
| Linhas de carteira comunitária total | 1.695 |
| Coleções na carteira comunitária | 11 |

- A listagem da Raw confirmou as 133 chaves. Após a publicação, todos os 133 objetos originais foram lidos e comparados byte a byte com o lote local. Backup ZIP verificado, mantido fora do Git. A [listagem dos 186 objetos próprios](listagem_s3_2026-12-12.txt) foi registrada.
- Os 45 Parquets próprios da Silver remota foram comparados com as tabelas validadas localmente, com igualdade de dados e schema.
- O contrato Arrow de carteira comunitária foi conferido antes da publicação e novamente após a leitura do objeto real.
- Dashboard Streamlit validado com AppTest no backend S3: seis abas sem exceção, BRL e USD, alternância da taxa de venda.
- Análises: 41 linhas elegíveis de ranking; 41 dias no índice Selados × Cartas; 13 coleções e PTAX no índice comparável; 125 linhas de participação por raridade; 488 observações de risco/retorno.
- A janela inicial do índice usa a maior cobertura conjunta, o que exclui duas coleções sem preço válido nessa data. A Gold preserva as 15 coleções.

O intervalo publicado não tem lacunas internas de data. Na primeira execução de produção documentada acima, a carteira iniciou em 11/12 com uma observação por estratégia. Após essa execução, a data-base foi alterada para 01/11, conforme ADR-003 e evidência complementar de reconstrução retrospectiva. Os números desta página registram a primeira execução e não são as contagens atualizadas das carteiras.
