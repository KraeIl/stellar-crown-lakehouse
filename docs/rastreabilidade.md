# Matriz de rastreabilidade

Estado em 12/12/2026. Atendido indica evidência registrada; a primeira execução por cron ainda aguarda a janela da fonte.

| Requisito | Objetivo | Decisão | Componente | Evidência | Estado |
|---|---|---|---|---|---|
| RF-01 — Coletar diariamente os produtos e preços, PTAX e CDI | OBJ-01 | ADR-001, ADR-004 | collect.py, coleta.yml | test_repeated_collect_is_offline, test_tcgcsv_vcr_preserves_original | Parcial: carga própria e agendamento configurado; primeiro cron pendente |
| RF-02 — Preservar a resposta original na Raw | OBJ-05 | ADR-001 | storage.py | test_no_write_outside_collection_or_raw_overwrite, test_minio_conditional_write_and_rebuild | Atendido em CI e produção |
| RF-03 — Produzir Silver no contrato comum da turma | OBJ-05 | ADR-002 | silver.py, contracts.py | test_contract_and_reprocessing, test_local_pipeline, test_real_ptax_closing_label | Atendido em produção |
| RF-04 — Converter preços usando a PTAX do dia ou anterior | OBJ-01 | ADR-002 | gold.py | test_local_pipeline | Atendido em produção |
| RF-05 — Construir modelo estrela de todas as coleções | OBJ-03 | ADR-002 | gold.py | test_contract_and_reprocessing, test_gold_reads_class_silver | Atendido em produção: 15 coleções |
| RF-06 — Responder perguntas 1, 2 e 4 | OBJ-02 | ADR-002 | analytics.py, app.py | test_local_pipeline, test_gap_remains_visible | Atendido em produção |
| RF-07 — Responder perguntas 3 e 5 | OBJ-03 | ADR-002 | analytics.py, app.py | test_gold_reads_class_silver | Atendido em produção: dashboard e comparativos |
| RF-08 — Simular as cinco carteiras | OBJ-04 | ADR-003 | portfolio.py, app.py | test_local_pipeline, test_initial_history_sets_portfolio_start_without_lookahead, test_class_scoreboard_excludes_one_day_and_reports_ties | Atendido em produção |
| RF-09 — Publicar o contrato comum das carteiras | OBJ-04 | ADR-003 | gold.py, portfolio.py, contracts.py | test_local_pipeline, test_contract_and_reprocessing | Atendido em produção: contrato publicado |
| RF-10 — Importar histórico disponível com procedência | OBJ-01 | ADR-001 | history.py, collect.py | test_archive_keeps_day_and_original, test_macro_backfill_keeps_its_own_window | Atendido em produção: 40 snapshots |
| RNF-01 — Reconstruir sem duplicação | OBJ-05 | ADR-002 | __main__.py, silver.py, gold.py | test_contract_and_reprocessing | Atendido em CI |
| RNF-02 — Isolar escrita e proteger credenciais | OBJ-05 | ADR-001, ADR-004 | storage.py, .gitignore | test_no_write_outside_collection_or_raw_overwrite, auditoria local | Atendido em CI e produção |
| RNF-03 — Testar unidades e integrações | OBJ-05 | ADR-001, ADR-002 | tests/, testes.yml | pytest, cassette real TCGCSV e Testcontainers/MinIO | Atendido em CI |
| RNF-04 — Operar e reproduzir projeto | OBJ-05 | ADR-004 | README, coleta.yml, testes.yml | pytest e demo local | Atendido: repositório, CI, reconstrução e agendamento habilitado; cron ainda pendente |

## Lacunas

- Primeiro disparo por cron ainda não ocorreu, previsto para 12/12 às 20h35 UTC.
- A carteira é simulada desde 01/11 segundo a decisão de carga inicial; a coleta própria diária começou em 11/12.
- Envio do formulário pelo aluno.
- Ordem SDD: documentos formais foram consolidados depois do protótipo existente; as correções seguem a especificação registrada em commit anterior. Histórico real em docs/prompts.md.

Evidência de CI: [12 testes aprovados em 12/12/2026](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48930699352).

Evidência de produção: [reconstrução real](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48934474843) e [validação de dados](evidencias/validacao_producao_2026-12-12.md).
