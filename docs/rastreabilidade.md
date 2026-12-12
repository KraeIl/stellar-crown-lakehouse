# Matriz de rastreabilidade

Estado em 12/12/2026. Atendido indica evidência local registrada; requisitos que dependem da turma ou da publicação permanecem parciais.

| Requisito | Objetivo | Decisão | Componente | Evidência | Estado |
|---|---|---|---|---|---|
| RF-01 — Coletar diariamente os produtos e preços, PTAX e CDI | OBJ-01 | ADR-001, ADR-004 | collect.py, coleta.yml | test_repeated_collect_is_offline, test_tcgcsv_vcr_preserves_original | Parcial: job real inativo |
| RF-02 — Preservar a resposta original na Raw | OBJ-05 | ADR-001 | storage.py | test_no_write_outside_collection_or_raw_overwrite, test_minio_conditional_write_and_rebuild | Atendido em CI |
| RF-03 — Produzir Silver no contrato comum da turma | OBJ-05 | ADR-002 | silver.py, contracts.py | test_contract_and_reprocessing, test_local_pipeline, test_real_ptax_closing_label | Atendido localmente |
| RF-04 — Converter preços usando a PTAX do dia ou anterior | OBJ-01 | ADR-002 | gold.py | test_local_pipeline | Atendido localmente |
| RF-05 — Construir modelo estrela de todas as coleções | OBJ-03 | ADR-002 | gold.py | test_contract_and_reprocessing, test_gold_reads_class_silver | Parcial: leitura real da turma pendente |
| RF-06 — Responder perguntas 1, 2 e 4 | OBJ-02 | ADR-002 | analytics.py, app.py | test_local_pipeline, test_gap_remains_visible | Atendido localmente |
| RF-07 — Responder perguntas 3 e 5 | OBJ-03 | ADR-002 | analytics.py, app.py | test_gold_reads_class_silver | Parcial: dados reais da turma pendentes |
| RF-08 — Simular as cinco carteiras | OBJ-04 | ADR-003 | portfolio.py, app.py | test_local_pipeline, test_imported_history_does_not_move_portfolio_start | Atendido localmente |
| RF-09 — Publicar o contrato comum das carteiras | OBJ-04 | ADR-003 | gold.py, portfolio.py, contracts.py | test_local_pipeline, test_contract_and_reprocessing | Parcial: publicação pendente |
| RF-10 — Importar histórico disponível com procedência | OBJ-01 | ADR-001 | history.py, collect.py | test_archive_keeps_day_and_original, test_macro_backfill_keeps_its_own_window | Parcial: lote real pendente |
| RNF-01 — Reconstruir sem duplicação | OBJ-05 | ADR-002 | __main__.py, silver.py, gold.py | test_contract_and_reprocessing | Atendido localmente |
| RNF-02 — Isolar escrita e proteger credenciais | OBJ-05 | ADR-001, ADR-004 | storage.py, .gitignore | test_no_write_outside_collection_or_raw_overwrite, auditoria local | Atendido localmente |
| RNF-03 — Testar unidades e integrações | OBJ-05 | ADR-001, ADR-002 | tests/, testes.yml | pytest, cassette real TCGCSV e Testcontainers/MinIO | Atendido em CI |
| RNF-04 — Operar e reproduzir projeto | OBJ-05 | ADR-004 | README, coleta.yml, testes.yml | pytest e demo local | Parcial: repositório publicado e CI aprovado; operação de produção pendente |

## Lacunas

- Credenciais de produção e primeira execução real.
- Evidências de listagem das partições publicadas e dashboard com dados reais.
- Ordem SDD: documentos formais foram consolidados depois do protótipo existente; as correções seguem a especificação registrada em commit anterior. Histórico real em docs/prompts.md.

Evidência de CI: [12 testes aprovados em 12/12/2026](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48930699352).
