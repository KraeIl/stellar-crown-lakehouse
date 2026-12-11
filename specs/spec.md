# Especificação funcional e não funcional

Revisão formal de 11/12/2026, baseada na página do projeto e Aula 08. O protótipo anterior foi registrado como tal; esta revisão orienta as correções subsequentes.

| ID | Objetivo | Requisito | Dado / Quando / Então | Aula |
|---|---|---|---|---|
| RF-01 | OBJ-01 | Coletar diariamente os produtos e preços, PTAX e CDI | Dado um dia após a atualização; quando o job rodar; então a resposta válida de cada fonte será gravada por data | 02/03 |
| RF-02 | OBJ-05 | Preservar a resposta original na Raw | Dada uma chave previamente gravada; quando houver reexecução; então os bytes originais permanecerão intactos | 01–03 |
| RF-03 | OBJ-05 | Produzir Silver no contrato comum da turma | Dadas respostas válidas e inválidas; quando reconstruir; então os Parquets terão tipos exatos, nulos preservados e rejeições com motivo | 04/07 |
| RF-04 | OBJ-01 | Converter preços usando a PTAX do dia ou anterior | Dado fim de semana ou feriado; quando converter; então o fechamento conhecido mais recente será usado sem antecipação | 03/04 |
| RF-05 | OBJ-03 | Construir modelo estrela de todas as coleções | Dada a Silver da turma; quando gerar a Gold; então fatos e dimensões com grãos definidos e origem verificável ficarão disponíveis | 04/05 |
| RF-06 | OBJ-02 | Responder perguntas 1, 2 e 4 | Dada série válida; quando selecionar BRL/USD; então valorização e desvalorização, selados/raras e concentração serão visualizados conforme o enunciado | Projeto |
| RF-07 | OBJ-03 | Responder perguntas 3 e 5 | Dadas coleções com dados; quando abrir os comparativos; então índices base 100 e retorno versus risco serão exibidos | Projeto |
| RF-08 | OBJ-04 | Simular as cinco carteiras | Dado o primeiro dia de observação e R$ 1.000; quando avaliar diariamente; então compras inteiras, câmbio, juros, taxa e retenção de último preço serão aplicados com composição congelada | Projeto |
| RF-09 | OBJ-04 | Publicar o contrato comum das carteiras | Dadas cinco séries; quando reconstruir; então carteira.parquet terá o grão dia, coleção e carteira e os seis campos previstos | Projeto |
| RF-10 | OBJ-01 | Importar histórico disponível com procedência | Dado snapshot diário autêntico; quando importar; então data e bytes serão preservados e a origem identificada | Projeto, extensão |
| RNF-01 | OBJ-05 | Reconstruir sem duplicação | Dada a Raw; quando executar duas vezes; então as chaves e linhas de Silver/Gold serão equivalentes | 04 |
| RNF-02 | OBJ-05 | Isolar escrita e proteger credenciais | Dada configuração externa; quando o job gravar; então só o prefixo individual será alterado e segredos não serão versionados | 01/04 |
| RNF-03 | OBJ-05 | Testar unidades e integrações | Dados fixtures e infraestrutura descartável; quando executar pytest; então contratos, parsers, VCR e MinIO serão verificados sem depender do lake da turma | 07 |
| RNF-04 | OBJ-05 | Operar e reproduzir projeto | Dado clone limpo; quando seguir README e configurar ambiente; então pipeline, dashboard e testes serão executáveis e o job terá agendamento diário | 01/04 |
