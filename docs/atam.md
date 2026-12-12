# ATAM — avaliação de arquitetura

## Utility tree

| Atributo | Cenário | Importância / dificuldade |
|---|---|---|
| Confiabilidade / continuidade | C-01, C-02 | Alta / média |
| Integridade e interoperabilidade | C-03 | Alta / alta |
| Corretude temporal | C-04, C-05 | Alta / alta |
| Segurança | C-06 | Alta / média |
| Modificabilidade / reprocessamento | C-07 | Alta / média |

## Cenários de seis partes

| ID | Fonte | Estímulo | Artefato | Ambiente | Resposta | Medida |
|---|---|---|---|---|---|---|
| C-01 | Agendador | TCGCSV 503 | Coletor | Produção diária | Retry com backoff; falha após limite | Raw do dia ou falha registrada; nenhum preço inventado |
| C-02 | Colega | Série interrompida | Dashboard | Dados compartilhados | Exibe lacuna e janela disponível | Dia sem observação permanece nulo |
| C-03 | Parser | Preço negativo ou tipo incorreto | Silver | Reconstrução | Pydantic rejeita; DuckDB valida Parquet | Zero arquivo próprio publicado fora do contrato |
| C-04 | Calendário | Sábado, domingo e feriado | Gold | Sem PTAX no dia | ASOF usa cotação anterior | 09/10 até 12/10 usam fechamento de 09/10 |
| C-05 | Fonte | Carta dispara depois do início ou fica sem preço | Carteira | Reprocessamento | Composição congelada; último preço observado só na avaliação da carteira | Mesmo conjunto de unidades; dia carregado identificado |
| C-06 | Configuração | Escrita em coleção alheia ou reexecução do dia | Storage | Conta da turma | Recusa a escrita indevida e usa PUT condicional na Raw | Zero bytes sobrescritos ou gravados fora da partição própria |
| C-07 | Operador | Reconstrói duas vezes | Silver e Gold | Raw idêntica | Parquet reconstruído com chaves estáveis | Mesmas linhas e chaves nas duas execuções |

## Pontos de sensibilidade, riscos e trade-offs

- Taxa de venda e PTAX: diferenças de retorno entre carteiras respondem diretamente aos parâmetros. Mostrar cenários bruto e líquido.
- CDI: publicação pode atrasar. Zero em fins de semana e feriados; enquanto a taxa útil não estiver publicada, o resultado mais recente é provisório.
- Acabamento: selecionar o maior preço em análises de um exemplar por carta simplifica agregação, mas a mudança de acabamento pode alterar o índice.
- Comparativos da turma: janela-base com maior cobertura simultânea aumenta comparabilidade, mas não garante inclusão de todas as séries incompletas; os dados continuam segregados por coleção.
- Arquivo histórico: melhora cobertura quando genuíno, acrescenta dependência externa e exige procedência; a composição da carteira usa a primeira data do histórico validado na carga inicial, sem preços futuros.
- Imutabilidade: evita perda de evidência, mas uma falha de coleta não pode ser preenchida por preço atual rotulado com data anterior. Reprocessamento trabalha sobre o que existe.
- Segurança: segredo fora do repositório, escopo de escrita restrito no software. O acesso compartilhado do professor é mais amplo que a aplicação.
- DuckDB remoto e MinIO: CI verificou httpfs e PUT condicional em MinIO descartável ([execução aprovada](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48930699352)). Execução no RustFS [validada em 12/12](https://github.com/KraeIl/stellar-crown-lakehouse/actions/runs/48934474843).

Decisões detalhadas em [ADR-001](adr/001-raw.md), [ADR-002](adr/002-modelagem.md), [ADR-003](adr/003-carteiras.md), [ADR-004](adr/004-operacao.md).
