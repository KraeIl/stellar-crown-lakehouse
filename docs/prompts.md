# Histórico real de solicitações

Registro retrospectivo das mensagens disponíveis na conversa, sem atribuir prompts CREATE ou aprovações que não ocorreram.

| Data | Mensagem do aluno | Resultado |
|---|---|---|
| 30/11/2026 | “consegue criar a pasta lá da coleção que eu queria” | Marcador do prefixo 23537 criado e listado |
| 30/11/2026 | “agora vamos seguir com o projeto, sem rodar nada de prod ainda, só desenvolva” | Protótipo local de coleta, Silver, Gold e dashboard |
| 30/11/2026 | “da para na API a gente pegar os dados históricos dos ultimos 28 dias parece, só n passar data no endpoint” | Investigação do TCGCSV e importador de snapshots |
| Após desenvolvimento | “consegue ver a documentação da lib? para ver se acha os dados históricos?” | Espelho PokeFolio localizado e três snapshots inspecionados |
| Antes da revisão | “olhar o conteúdo do módulo para ver oq a gente precisa fazer exatamente lá no S3” | Mapa de chaves e critérios da Aula 08 revisados |
| 11/12/2026 | “vamos só garantir que esteja tudo de acordo com o que o professor solicita, parece que o prof vai querer validar pelo repositório” | Revisão formal de conformidade e correções subsequentes |
| 12/12/2026 | “blz, faça tudo menos enviar o formulário, as secrets vc tem ai? precisa que eu coloque lá?” | Autorizada carga de produção, configuração de credenciais, validação e agendamento. Entrega formal reservada ao aluno. |
| 12/12/2026 | “eu quero só uma carga inicial, a rotina de produção tem que fazer o que foi solicitado que é tirar a foto do dia e atualizar” | Data-base da carteira passa à primeira observação da carga inicial histórica. Job diário segue com snapshot atual. |
| 12/12/2026 | “revisa a estratégia e registra no ADR” | Revisão transparente da carteira própria, ADR publicado antes do recálculo da nova estratégia; preservação das regras obrigatórias. |

A especificação formal e os artefatos SDD foram consolidados após a implementação do protótipo. O primeiro commit local identifica esse estado anterior. Não há registro de execução dos prompts CREATE da Aula 01 na ordem exigida para o protótipo.
