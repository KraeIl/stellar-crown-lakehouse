# Projeto Stellar Crown

Escopo: lakehouse Pokémon TCG para a disciplina Data Collection and Storage. Pasta de escrita compartilhada: somente `group_id=23537` no bucket `tcg`. A Gold pode ler as silvers e carteiras dos colegas.

- Leia a persona, objetivos, especificação, plano, ADRs e tarefas antes de implementar.
- Execute testes unitários localmente (`python -m pytest -m "not integration"`). Valide integrações com cassettes e um MinIO descartável (`python -m pytest -m integration`).
- Use `.env.example` como modelo. Credenciais reais ficam no ambiente ou nos GitHub Actions Secrets. Nunca registre valores em código, logs ou commits.
- Operações locais usam `--target local`; dados de teste ficam em diretórios temporários. A escrita no RustFS e ativação do workflow dependem de liberação do responsável.
- Raw é imutável. Não invente snapshots, não altere o prefixo de outro aluno. Valide os tipos da Silver em DuckDB antes de publicá-la.
- Atualize teste, evidência e matriz junto de cada mudança. Commits de implementação: `tipo(T-xx): descrição [RF-yy]` ou `[RNF-yy]`. Registre os prompts realmente enviados; a cronologia não pode ser reconstruída artificialmente.
