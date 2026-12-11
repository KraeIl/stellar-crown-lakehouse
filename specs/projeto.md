# Especificação Stellar Crown

## Persona e objetivos

Colecionador brasileiro com R$ 1.000 para investir em cartas e selados. Compara evolução em BRL e USD, composição de valor, risco e retorno e desempenho frente ao dólar e ao CDI.

## Requisitos e tarefas

| Requisito | Implementação | Critério de aceite |
|---|---|---|
| R1. Coleta diária | `collect.py`, `storage.py`, workflow | Mesmo dia pode ser repetido e a chave raw original é preservada |
| R2. Contrato comum | `silver.py` | Parquet tipado, preço ausente nulo, registros inválidos em quarentena |
| R3. Modelo dimensional | `gold.py` | Câmbio de fechamento do dia ou anterior, com data do boletim |
| R4. Cinco análises | `analytics.py`, `app.py` | Variação, selados, coleção, raridade e risco com filtros em USD |
| R5. Carteiras | `portfolio.py`, `app.py` | Unidades inteiras, composição congelada, taxa com/sem cenário, CDI, dólar e placar |
| R6. Histórico | `history.py` | Importa snapshots disponíveis na data de observação e retém os bytes |
| R7. Reconstrução | CLI `reconstruir` | Regenera Silver e Gold consumindo a Raw já armazenada |

## Sequência de desenvolvimento

Definir contratos e chave da coleção. Implementar o armazenamento e a coleta. Normalizar para Parquet. Construir o esquema estrela e a carteira. Ligar as consultas ao Streamlit. Validar com fixtures locais e reservar a publicação para uma etapa autorizada.

## Histórico de solicitações

1. Criar o prefixo da coleção Stellar Crown no lake da turma.
2. Desenvolver o projeto, com execução de produção adiada.
3. Verificar se o endpoint retorna cerca de 28 dias sem parâmetro de data e aproveitar histórico real quando disponível.
