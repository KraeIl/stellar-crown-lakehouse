# Autoauditoria — revisão de 12/12/2026

Referência: seções 3, 4, 7 e 11 do [material da Aula 08](https://afonsolelis.github.io/aulas_mackenzie/aulas/data_collection_and_storage/aula_08_mentoria_e_entrega_do_projeto_final/material/material_aula_08_mentoria_e_entrega_do_projeto_final.html) e contrato do [projeto](https://afonsolelis.github.io/aulas_mackenzie/pages/projeto_data_collection.html).

| Item | Estado | Evidência / lacuna |
|---|---|---|
| Artefatos SDD exigidos | Presentes | AGENTS.md, docs/00_persona.md, docs/01_objetivos_negocio.md, specs/spec.md, plan.md, tasks.md, ATAM, ADRs, matriz e prompts |
| Coleta diária | Habilitada | Snapshot próprio em 11/12, primeiro cron previsto para 12/12 às 20h35 UTC |
| Raw | Validada em produção | 133 objetos próprios, amostras conferidas byte a byte |
| Silver | Validada em produção | 45 Parquets próprios, equivalentes à validação local; schema tipado |
| Gold | Validada em produção | 112.941 observações de 15 coleções, sem duplicidades ou PTAX futura |
| Reprocessamento | Validado localmente | Duas reconstruções produzem tabelas equivalentes |
| Dashboard | Validado em produção | AppTest com RustFS, seis abas, BRL/USD e taxa; 13 coleções no índice comparável |
| Carteiras | Publicadas | Cinco estratégias simuladas desde 01/11 com a carga inicial; contrato e placar da turma validados |
| Testes | Validado em CI | [12 testes aprovados](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48930699352), incluindo VCR e Testcontainers |
| Rastreabilidade | Presente | docs/rastreabilidade.md com linha por requisito |
| Ordem SDD | Parcial | Protótipo antecede consolidação formal, sem retroagir commits; limitação prevista na avaliação |
| Segredos e prefixos | Validado localmente | .env excluído, escopo validado, busca de padrões no histórico |
| Lacunas de coleta | Documentadas | 41 dias seguidos de 01/11 a 11/12; 40 importados, um próprio |
| Operação e entrega | Parcial | Repositório público, CI aprovado, reconstrução real e cron habilitado; formulário e primeira execução agendada pendentes |

## Limitadores

O funcionamento local foi demonstrado com respostas reais e o contrato da Silver foi conferido. A execução no RustFS foi validada em 12/12. O primeiro cron ainda ocorrerá após a janela de atualização da fonte. Não há evidência de preço fictício enviado ao bucket, escrita na coleção de um colega ou chave da turma versionada. A ausência de especificação formal anterior ao protótipo é uma limitação explícita e pode afetar a avaliação.

Evidência local: [validacao_2026-12-11.txt](evidencias/validacao_2026-12-11.txt).

Evidência de produção: [workflow](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48934474843) e [validação de dados](evidencias/validacao_producao_2026-12-12.md).
