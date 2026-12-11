# Validação e cenários ATAM

| Cenário | Decisão | Evidência de desenvolvimento |
|---|---|---|
| Repetir a coleta no mesmo dia | Chave determinística e escrita condicional | Teste local repete o mesmo dia sem consultar a fonte |
| Dados do sábado, domingo e feriado | PTAX conhecida até cada observação | Teste de 09/10 a 13/10 valida a data de origem |
| Nova carta valoriza depois do início | Seleção limitada ao primeiro dia | Teste adiciona dias e compara a composição |
| Preço ausente | Silver preserva nulo e carteira carrega a observação anterior | Teste verifica o nulo e o indicador da carteira |
| Mudança da taxa de venda | Taxa parametrizada | Teste compara valor líquido e valor sem taxa |
| Snapshot histórico reimportado | Chave imutável e data de observação do arquivo | Teste verifica bytes e partição diária |
| Contrato e dashboard | Gold em Parquet e consultas do Streamlit | Teste local abre seis abas e troca de moeda |

A publicação do CDI pode atrasar um dia útil. O calendário guarda se a taxa já foi publicada, e o resultado mais recente é provisório quando o dado estiver pendente. Há validação local com dados fictícios. A ativação do workflow, a série observada e o catálogo real da turma dependem da execução posterior.
