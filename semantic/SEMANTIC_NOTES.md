1. O que o modelo responde: volume (valor e quantidade) por merchant, método e período; taxa de chargeback; receita de taxas; estornos por dia do estorno; clientes únicos (total ou por merchant).

2. O que o modelo não responde (e o que faltaria):
• Linha do tempo de status (quando foi capturada, quanto tempo até o estorno). Faltaria uma fato de eventos de status.
• Nome do merchant em uma data passada (dados sobrescritos). Faltaria um snapshot (SCD2) de merchants.
• Receita de taxas por transação ou por método de pagamento. A taxa vem por repasse e não é rateada.

3. Armadilhas e como o modelo as impede:
• Somar amount como "receita" → a métrica fee_revenue vem de settlements, e a descrição avisa.
• Contar volume de linhas em vez de transações → o grão é uma linha por transação.
• Dia em UTC enquanto todas as dimensões de tempo estão no fuso de Brasília.
• "Estornadas hoje" pela data de criação → a métrica refunded_transactions usa a data do estorno.
• Somar clientes únicos por merchant → a descrição diz que a métrica não é aditiva.
• Filtrar merchant pelo nome → recomendaria o id, porque o nome muda e traria viés na métrica.
• Taxa de chargeback de período recente → o chargeback chega de 10 a 60 dias depois. O M003 tem 4,4% no histórico e 0% no trimestre. O agente deve avisar que o período está em aberto.
• "Agora", "último mês" → o agente calcula as datas a partir do maior _ingested_at e passa --start-time e --end-time.

4. O que falta para uma camada semântica completa: períodos relativos nativos (o agente ainda calcula as datas), métrica de chargeback por coorte em períodos fechados, freshness exposta ao agente, controle de acesso por merchant e testes automatizados das métricas.
