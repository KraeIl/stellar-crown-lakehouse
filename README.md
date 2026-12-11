# Lakehouse Pokémon TCG | Stellar Crown

Cesar Costa · MBA Engenharia de Dados · Mackenzie

**SV07: Stellar Crown** · SCR · `group_id=23537` · lançamento em 13/09/2024.
[Enunciado do projeto](https://afonsolelis.github.io/aulas_mackenzie/pages/projeto_data_collection.html)

## Desenvolvimento local

Requer Python 3.12. O backend padrão é o diretório local `lake/`.

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
```

Os testes remontam o lakehouse num diretório temporário com respostas fictícias. Para montar o mesmo cenário local e abrir o dashboard:

```bash
python -m tests.demo
TCG_LAKE_DIR=lake/demo python -m streamlit run app.py
```

A demonstração usa `lake/demo/`. As datas e os preços da demonstração são fictícios.

## Coleta e reconstrução

| Comando após `python -m tcg_lake` | Operação |
|---|---|
| `coletar` | Busca catálogo, preços do dia, PTAX e CDI e grava a resposta original |
| `coletar-macro --inicio AAAA-MM-DD --fim AAAA-MM-DD` | Consulta PTAX e CDI para um intervalo, incluindo câmbio anterior para fins de semana e feriados |
| `importar-historico --historico-dir ./arquivo-extraido` | Importa snapshots originais já extraídos em `AAAA-MM-DD/3/23537/prices` |
| `reconstruir` | Regenera a Silver e a Gold a partir do que estiver na Raw |
| `diario` | Executa a coleta e depois a reconstrução |

O endpoint `/tcgplayer/3/23537/prices` do TCGCSV representa o snapshot atual. A importação histórica usa a data do arquivo diário, preserva os bytes originais e pula chaves existentes. Para preços anteriores ao início da coleta é necessário obter snapshots autorizados. O anúncio de suspensão do arquivo no TCGCSV torna a disponibilidade desses dados incerta. A importação não baixa arquivos automaticamente. Para conversão dos dias importados, é necessário coletar PTAX e CDI do período.

O backend remoto exige `--target s3` e as variáveis de `.env.example`. O DuckDB lê a Silver da turma via `httpfs`. O dashboard aceita `TCG_DASHBOARD_TARGET=s3` para abrir as tabelas Gold publicadas. O workflow possui cron às 20:35 UTC, condicionado a `TCG_COLETA_HABILITADA=true`. As chaves ficam em variáveis de ambiente e segredos do CI. A execução e o agendamento em produção estão pendentes.

Veja a [especificação](specs/projeto.md), as [decisões de arquitetura](docs/adr.md) e a [validação](docs/atam.md).
