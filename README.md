# Lakehouse Pokémon TCG | Stellar Crown

Cesar Costa · MBA Engenharia de Dados · Mackenzie

**SV07: Stellar Crown** · SCR · `group_id=23537` · lançamento em 13/09/2024.

[Enunciado do projeto](https://afonsolelis.github.io/aulas_mackenzie/pages/projeto_data_collection.html) · [Aula 08 e avaliação](https://afonsolelis.github.io/aulas_mackenzie/aulas/data_collection_and_storage/aula_08_mentoria_e_entrega_do_projeto_final/material/material_aula_08_mentoria_e_entrega_do_projeto_final.html)

## Execução a partir de um clone limpo

Requer Python 3.12; Docker é necessário para a integração MinIO. Todos os comandos abaixo partem da raiz do repositório.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python -m pytest -ra
```

No Windows, ative com `.venv\Scripts\Activate.ps1` e use `Copy-Item .env.example .env`. Os testes usam diretórios temporários, gravações VCR reais da fonte pública e um MinIO descartável quando Docker está disponível. Para exigir a execução de Docker, configure `TCG_REQUIRE_DOCKER=1`, como no CI.

### Demonstração local (dados fictícios)

```bash
python -m tests.demo
TCG_LAKE_DIR=lake/demo python -m streamlit run app.py
```

No PowerShell, use `$env:TCG_LAKE_DIR="lake/demo"` antes de iniciar Streamlit. Dados fictícios existem exclusivamente em `lake/demo/` e nos testes, não no S3 da turma.

### Execução real no RustFS

Preencha `S3_ACCESS_KEY` e `S3_SECRET_KEY` no `.env` local, usando as credenciais do professor. O endpoint, região e bucket estão em `.env.example`. Execute a coleta após 20h15 UTC:

```bash
python -m tcg_lake diario --target s3
TCG_DASHBOARD_TARGET=s3 python -m streamlit run app.py
```

No Windows, use `$env:TCG_DASHBOARD_TARGET="s3"` antes de abrir o Streamlit. Para reconstruir Silver e Gold a partir da Raw, execute:

```bash
python -m tcg_lake reconstruir --target s3
```

O comando diário coleta catálogo, preços, PTAX e CDI e reconstrói as camadas derivadas. Escrita limitada à partição própria; DuckDB httpfs lê a Silver da turma. O dashboard oferece cinco perguntas e cinco carteiras com R$ 1.000.

## Caminhos no bucket tcg

| Prefixo | Objetos |
|---|---|
| raw/tcgplayer/group_id=23537/data=AAAA-MM-DD/ | groups.json, products.json, prices.json |
| raw/bcb_ptax/group_id=23537/data=AAAA-MM-DD/ | cotacao.json |
| raw/bcb_cdi/group_id=23537/data=AAAA-MM-DD/ | cdi.json; arquivos de janela retroativa quando aplicável |
| quarentena/<fonte>/group_id=23537/data=AAAA-MM-DD/ | JSON com motivo e registro inválido |
| silver/colecao/group_id=23537/ | colecao.parquet |
| silver/produto/group_id=23537/ | produto.parquet |
| silver/preco_diario/group_id=23537/data=AAAA-MM-DD/ | preco.parquet |
| silver/cambio_diario/group_id=23537/ | cambio.parquet |
| silver/cdi_diario/group_id=23537/ | cdi.parquet |
| gold/group_id=23537/ | dim_colecao, dim_produto, dim_data, dim_acabamento, fato_cambio_diario, fato_preco_diario, carteiras_detalhe (Parquet) |
| gold_turma/carteira/group_id=23537/ | carteira.parquet |

Raw preserva os bytes e recusa sobrescrita, Silver valida tipos com DuckDB antes da publicação. Gold preserva `chave_raw` e a data de referência da PTAX.

## Histórico e lacunas

O endpoint `/tcgplayer/3/23537/prices` representa o snapshot atual. O importador opcional lê snapshots diários autênticos extraídos no formato `AAAA-MM-DD/3/23537/prices`. A procedência é registrada em `origem_historico.json`. A carteira tem início na primeira coleta própria e as análises de preço podem incluir observações anteriores importadas.

```bash
python -m tcg_lake importar-historico --historico-dir ./arquivo-extraido --target s3
python -m tcg_lake coletar-macro --inicio AAAA-MM-DD --fim AAAA-MM-DD --target s3
python -m tcg_lake reconstruir --target s3
```

Até a revisão local de 11/12/2026, não houve carga real executada por este projeto; foi criado apenas o marcador do prefixo 23537 em 30/11. Não há série real publicada nem datas de coleta própria verificadas neste estágio. O espelho PokeFolio foi identificado como fonte secundária de snapshots do TCGCSV, mas o lote ainda não foi importado. Dias anteriores à primeira coleta ficam sem observação. Após a primeira carga, atualizar esta seção com a lista de datas realmente ausentes e a razão. O dashboard mostra lacunas internas sem interpolar os preços de mercado.

## GitHub Actions

- `testes.yml`: CI em pushes e PRs, com Docker disponível e integração obrigatória.
- `coleta.yml`: cron às 20h35 UTC (17h35 de São Paulo), execução manual também disponível.
- Actions Secrets: `S3_ACCESS_KEY`, `S3_SECRET_KEY`.
- Actions Variables: `S3_ENDPOINT=https://lake-aulas-mackenzie.afonsolelis.tech`, `TCG_COLETA_HABILITADA=true` após a revisão e liberação de produção.

O repositório está publicado no GitHub. A validação em CI de 12/12/2026 obteve [12 testes aprovados, incluindo VCR e Testcontainers](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48930699352). O agendamento e a carga real no RustFS ainda estão pendentes. Nunca versionar `.env` nem valores de chaves.

## Documentação acadêmica

[Persona](docs/00_persona.md) · [Objetivos](docs/01_objetivos_negocio.md) · [Spec](specs/spec.md) · [Plano](specs/plan.md) · [Tarefas](specs/tasks.md) · [ATAM](docs/atam.md) · [ADRs](docs/adr/) · [Rastreabilidade](docs/rastreabilidade.md) · [Histórico de prompts](docs/prompts.md) · [Pendências](docs/pendencias_aula08.md) · [Autoauditoria](docs/autoauditoria.md) · [Evidência de execução](docs/evidencias/validacao_2026-12-11.txt).

A documentação formal foi consolidada em 11/12, depois do protótipo de novembro. O Git registra o estado inicial e a revisão antes das correções subsequentes, sem retroagir commits.
