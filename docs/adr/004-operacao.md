# ADR-004 — GitHub Actions
Status: planejada, ainda inativa. Uma execução diária às 20:35 UTC, depois da atualização da fonte, e CI independente para validar código. Agendamento no GitHub evita serviço 24 horas quando o pipeline só precisa rodar uma vez ao dia. Risco: atraso ou falha do runner; usar reexecução do mesmo dia, logs de falhas, declaração de lacunas e segredos externos.
