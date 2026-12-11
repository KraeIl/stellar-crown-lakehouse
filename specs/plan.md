# Plano de arquitetura

## C4 – contexto

```mermaid
C4Context
  Person(colecionador, "Colecionador")
  System(lakehouse, "Lakehouse Stellar Crown", "Coleta, modelagem e análise")
  System_Ext(tcg, "TCGCSV", "Produtos e preços em USD")
  System_Ext(bcb, "Banco Central", "PTAX e CDI")
  System_Ext(rustfs, "RustFS da turma", "Raw individual e Silver compartilhada")
  Rel(colecionador, lakehouse, "Consulta preços e carteira")
  Rel(lakehouse, tcg, "Coleta diária")
  Rel(lakehouse, bcb, "Coleta diária")
  Rel(lakehouse, rustfs, "Grava coleção própria e lê turma")
```

## C4 – contêineres

```mermaid
C4Container
  Person(colecionador, "Colecionador")
  System_Boundary(projeto, "Lakehouse Stellar Crown") {
    Container(job, "GitHub Actions", "Python", "Agendamento e coleta")
    Container(modelo, "Transformações", "Pydantic, PyArrow, DuckDB", "Silver e Gold")
    Container(web, "Dashboard", "Streamlit", "Perguntas e carteiras")
  }
  System_Ext(fontes, "TCGCSV e BCB")
  System_Ext(lake, "RustFS", "Prefixo próprio e Silver dos colegas")
  Rel(job, fontes, "HTTPS")
  Rel(job, lake, "S3 Raw")
  Rel(job, modelo, "Executa reconstrução")
  Rel(modelo, lake, "Lê Raw própria e Silver da turma; grava Silver e Gold próprias")
  Rel(web, lake, "Lê Gold e carteiras comunitárias")
  Rel(colecionador, web, "Consulta")
```

A execução padrão é local. As mesmas transformações operam em RustFS pela interface Lake, e DuckDB httpfs consulta a Silver compartilhada. Contrato Parquet validado antes da publicação. O workflow será ativado após validação real autorizada.
