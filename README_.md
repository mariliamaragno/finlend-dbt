# FinLend dbt: teste técnico Analytics Engineer

Refatoração do projeto dbt legado da FinLend, camada semântica para um agente de IA e modelo fato incremental. Roda localmente com dbt-duckdb; onde a diferença importa, está indicado como ficaria no BigQuery.

## Como rodar (Linux / WSL)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt     # dbt-duckdb + dbt-metricflow

python scripts/gerar_dados.py       # gera data/lote_1 e data/lote_2
python scripts/carregar_lote.py 1   # carrega o lote 1 no schema raw
dbt build --profiles-dir .          # modelos + testes

mf validate-configs                 # valida a camada semântica
python scripts/provar_invariante.py # Parte 4: incremental == full-refresh
```

Resultado esperado no lote 1: `PASS=32 WARN=1` (o aviso é intencional, ver Parte 2).

## Premissas

- **O repositório `finlend-dbt` não foi recebido**, só o enunciado. O legado foi recriado a partir do PDF, sem corrigir a lógica, e os dados são sintéticos (`scripts/gerar_dados.py`, seed fixa). O gerador segue as regras do enunciado: 16.110 linhas de transação (7.998 transações, jun–nov/2026), 20 merchants e 2.929 repasses no lote 1. As armadilhas injetadas estão listadas no topo do script.
- **Adaptações de dialeto no legado** (BigQuery → DuckDB), comentadas no código: `CURRENT_TIMESTAMP()` → `CURRENT_TIMESTAMP`; `IN UNNEST(...)` → `list_contains(...)`; `partition_by` comentado.
- **"Agora"** é o maior `_ingested_at` de `raw.transactions`: 20/11/2026 às 11:49 (Brasília) no lote 1.
- O estado legado está marcado com a tag `legado-diagnostico`.

## Parte 1: Diagnóstico

Consultas em [`docs/diagnostico_legado.sql`](docs/diagnostico_legado.sql), medidas no lote 1. Ordem: do mais grave ao menos grave.

| # | Problema | Prova (lote 1) | Impacto | Correção |
| --- | --- | --- | --- | --- |
| 1 | `stg_transactions` não deduplica uma tabela append-only, e o `QUALIFY rn = 1` do `revenue_report` escolhe uma versão qualquer | 15.855 linhas para 7.743 transações; 441 transações com status errado (356 `refunded` e 85 `chargeback` aparecem como `captured`) | Nenhum estorno ou chargeback chega ao mart; taxa de chargeback = 0 para todos | Deduplicar no staging pela última versão (`updated_at`, desempate `_ingested_at`) |
| 2 | Taxa do repasse inteiro repetida em cada transação (fan-out) | R$ 29.534,43 no mart contra R$ 10.069,83 reais (2,9x) | Receita da FinLend superestimada | Taxa no grão do repasse (`fct_settlements`) |
| 3 | "Receita" = valor da transação (TPV), não a taxa; estorno subtrai valor que nunca foi somado | R$ 40.875,42 de transações estornadas ou contestadas contadas como receita | `total_revenue` mistura conceitos | Métricas separadas: TPV, TPV líquido e receita de taxas |
| 4 | `DATE(created_at)` em UTC; o negócio opera em Brasília | 1.657 transações mudam de dia | "Hoje" e "último mês" errados | Datas em `America/Sao_Paulo` no staging |
| 5 | Não determinismo: `CURRENT_TIMESTAMP()`, `ROW_NUMBER` sem desempate, coluna `rn` vazando | — | Quebra incremental e comparações | `_ingested_at` e ordenação total |
| 6 | Custo: `IN UNNEST` no JOIN, `metadata` JSON sem uso, tabela reconstruída inteira | — | Bytes escaneados crescem a cada execução | Ver Parte 6 |
| 7 | Dinheiro em float (`/ 100`) | — | Arredondamento em somas | Centavos ou decimal |
| 8 | Regras de status implícitas (`test` filtrado antes de deduplicar, `failed`/`authorized` sem regra) | — | Números dependem de regra não documentada | Regras explícitas no staging e na camada semântica |
| 9 | Merchants lido direto do raw, sem staging nem histórico | 3 merchants mudam de nome no lote 2 | Baixo: o id não muda | Staging; snapshot se o histórico importar |
| 10 | Sem testes, descrições ou grão | — | Erros passam despercebidos | Testes e documentação |

## Parte 2: Refatoração

**Por que esses 3 problemas (1, 2 e 3):** são os que produzem números errados hoje, e são exatamente a reclamação "os números nunca batem". O fuso (4) entrou junto porque a correção é uma linha no staging. Custo e documentação não alteram o valor reportado, então ficaram para depois.

| Camada | Modelo | Grão |
| --- | --- | --- |
| staging | `stg_transactions` | Uma linha por `transaction_id`, última versão, sem `test` |
| staging | `stg_merchants` | Uma linha por merchant |
| staging | `stg_settlements` | Uma linha por repasse |
| intermediate | `int_settlement_transactions` | Uma linha por par repasse × transação (UNNEST feito uma vez) |
| marts | `fct_transactions` | Uma linha por transação, status final, datas em Brasília (incremental) |
| marts | `fct_settlements` | Uma linha por repasse; fonte da receita de taxas |
| marts | `dim_merchants` | Uma linha por merchant |

**Decisões:**
- **Sem rateio da taxa por transação.** A taxa fica no grão em que nasce (repasse), e `fct_transactions` aponta para o `settlement_id`. A soma sempre bate com o raw, sem erro de arredondamento. Resultado: R$ 10.069,83, igual ao raw.
- **Receita sem sinal negativo:** `tpv_cents` (tudo que foi capturado) e `net_tpv_cents` (o que continua capturado).

**Testes:** `unique`/`not_null` nas chaves, `accepted_values` em `status` e `payment_method`, `relationships` para merchants e o `unique` em `int_settlement_transactions.transaction_id` (uma transação em no máximo um repasse). Teste singular: [`tests/assert_repasse_bruto_igual_soma_transacoes.sql`](tests/assert_repasse_bruto_igual_soma_transacoes.sql), que verifica se o bruto de cada repasse é igual à soma das transações que ele cobre.

**O aviso (WARN) no lote 1 é intencional:** 17 transações aparecem num repasse, mas ainda não chegaram em `raw.transactions`. O repasse chegou antes da transação. O teste de relationships repasse → transação tem severidade `warn`, e o aviso some depois do lote 2.

## Parte 3: Camada semântica

MetricFlow (dbt Semantic Layer), em [`semantic/`](semantic/). Ver também [`semantic/SEMANTIC_NOTES.md`](semantic/SEMANTIC_NOTES.md).

- **Modelos semânticos e grão:** `transactions` (transação), `settlements` (repasse) e `merchants` (merchant), ligados pela entidade `merchant`.
- **Tempo:** a dimensão principal é `created_date`, em horário de Brasília. Os estornos usam `status_updated_date` (data do estorno), e as taxas usam `settlement_date`.
- **Taxa de chargeback:** `chargebacks / captured_transactions`. O numerador é o status atual `chargeback`. O denominador é o status atual `captured`, `refunded` ou `chargeback` (exclui `authorized` e `failed`).

Comandos, SQL gerado (`--explain`) e saídas em [`semantic/perguntas/`](semantic/perguntas/).

| # | Pergunta | Período | Resultado (lote 1) |
| --- | --- | --- | --- |
| 1 | Volume Pix do merchant X no último mês | Outubro, M001 | TPV R$ 2.968,01 em 28 transações capturadas |
| 2 | Chargeback acima de 2% no trimestre | 1/10 a 20/11 | M017 (2,91%) e M011 (2,88%) |
| 3 | Taxas na última semana | 9/11 a 15/11 | R$ 537,80 |
| 4 | Estornadas hoje até agora | 20/11 até 11:49 | 3 (pela data do estorno) |
| 5 | Clientes únicos no trimestre | 1/10 a 20/11 | 1.592 no total; por merchant em `q5b`, e a soma por merchant é maior (não aditiva) |

**Ressalva da pergunta 2:** o M003 tem 4,4% de chargeback no histórico, mas 0% no trimestre, porque o chargeback chega de 10 a 60 dias depois da transação. A resposta é segura como número, mas o agente deve avisar que o trimestre atual ainda está imaturo.

## Parte 4: Incremental

`fct_transactions` é incremental com `unique_key = transaction_id`, estratégia `delete+insert` no DuckDB (`merge` no BigQuery).

- **Quais linhas reprocessar:** as transações afetadas desde a última carga, ou seja, com linha nova em `raw.transactions` **ou** que entraram num repasse novo. Cada uma é recalculada a partir do **histórico completo**, para o último status sair certo.
- **Janela:** `_ingested_at` maior que o máximo já carregado menos 3 dias. O filtro é pelo `_ingested_at` e não pelo `created_at`, então linhas com `created_at` de dias anteriores entram normalmente.
- **Prova da invariante:** [`scripts/provar_invariante.py`](scripts/provar_invariante.py). O script carrega o lote 1 e faz full-refresh, carrega o lote 2 e roda o incremental, guarda uma cópia, roda o full-refresh e compara as duas com `EXCEPT` nos dois sentidos. Resultado: 8.058 linhas nos dois lados e 0 diferenças. **Contraprova:** sem os repasses novos no filtro, 89 linhas divergem (transações antigas que só ganharam repasse no lote 2).

**No BigQuery:**
- Fato particionada por `created_date_brt` e clusterizada por `merchant_id` e `status`.
- Raw particionada por data de `_ingested_at` e clusterizada por `transaction_id`.
- `merge` com `incremental_predicates` limitando as partições da fato tocadas.
- Cada execução escaneia as partições de raw dos últimos 3 dias, mais o histórico só das transações afetadas, mais as partições da fato tocadas pelo merge. O custo fica proporcional ao volume novo, e não ao histórico.

**Linha que chega depois da janela:** não entra no incremental. É corrigida no rebuild diário (`--full-refresh` noturno). Proposta: um teste de reconciliação entre raw e fato que alerte quando isso acontecer.

**Impacto na pergunta 4:** a contagem de estornos de "hoje" cresce ao longo do dia, a cada execução de 15 minutos. O agente deve responder com o horário de corte, por exemplo "3 estornos hoje, dados até 11:49 (Brasília)", usando o maior `_ingested_at`, e informar que a defasagem é de até 15 minutos mais o atraso de ingestão.

## Parte 5: Decisões

**Processo.** Comecei lendo o código legado e anotando os problemas antes de rodar qualquer coisa. Como o repositório não veio, recriei o legado e gerei os dados. Depois medi cada problema com uma consulta, o que mudou minha leitura do item 3: eu esperava ver estornos com sinal negativo em dobro, mas o problema real era que nenhum estorno chegava ao mart. Priorizei pelo critério "isso produz um número errado hoje?". Fiz o incremental antes da camada semântica, porque ela depende da fato final.

**Ambiguidades e decisões:**

| Ambiguidade | Decisão | Motivo |
| --- | --- | --- |
| Repositório não recebido | Recriar o legado do PDF e gerar dados sintéticos | Manter o desafio reproduzível |
| O que é "receita" | Receita da FinLend = taxas; TPV é outra métrica | Uma credenciadora fatura a taxa, não o valor transacionado |
| Rateio da taxa por transação | Sem rateio; taxa no grão do repasse | A soma sempre bate com o raw |
| Status coberto pelo repasse | `captured`; estorno ou chargeback posterior é ajuste do merchant | Repasse acontece depois da captura |
| Denominador do chargeback | Transações capturadas (inclui as que depois viraram estorno ou chargeback) | `authorized` e `failed` nunca geraram valor |
| Fuso | `America/Sao_Paulo` em todas as datas de negócio | O negócio opera em Brasília |
| "Último mês", "última semana" | Período calendário anterior completo, relativo ao maior `_ingested_at` | Regra do enunciado para "agora" |
| Transações com status final `test` | Removidas depois de deduplicar | Uma transação de teste não pode virar real por ordem de chegada |

**Uso de IA.** Usei o Claude ao longo do desafio para ler o enunciado, montar o plano, gerar os dados sintéticos e o script de carga, e revisar consultas e modelos. Onde precisei intervir:
- O SQL legado do PDF é BigQuery e não rodava no DuckDB. Adaptei 3 trechos de sintaxe sem mexer na lógica.
- A previsão inicial para o item 3 ("estorno negativo em dobro") não se confirmou ao medir: o problema real era o status errado. Ajustei o diagnóstico com base nos números.
- A primeira versão do teste singular falhava por causa de 17 transações atrasadas. Em vez de afrouxar o teste, separei a regra: o singular cobre os repasses completos, e um relationships com severidade warn cobre as atrasadas.
- Revisei os números e comentários do diagnóstico, e corrigi a causa atribuída à taxa inflada (fan-out do repasse, e não falta de deduplicação).

**O que faria com mais tempo, em ordem:**
1. Fato de eventos de status (linha do tempo da transação).
2. Snapshot de merchants (SCD tipo 2).
3. Taxa de chargeback por coorte madura (só transações com mais de 60 dias).
4. Orquestração: incremental a cada 15 minutos, full-refresh noturno, freshness das fontes e alertas.
5. Teste de reconciliação raw × fato para linhas fora da janela.

## Parte 6: Extra, custo no BigQuery

A causa mais provável de a conta triplicar é o `revenue_report` ser reconstruído inteiro a cada execução com um join caro. Se a frequência de execução aumentou, o custo cresce na mesma proporção.

| Causa provável | Por que custa | Solução |
| --- | --- | --- |
| `materialized='table'` reconstruída inteira | Escaneia todo o histórico a cada execução; a partição não ajuda na escrita | Incremental com `merge` e `incremental_predicates` (Parte 4) |
| `IN UNNEST` dentro do JOIN | Vira um produto cruzado entre transações e repasses | UNNEST uma vez em `int_settlement_transactions`, join por igualdade |
| `metadata` JSON no staging | Coluna larga lida a cada execução (BigQuery cobra por coluna lida) | Removida do staging |
| Staging como view sem deduplicação | Cada consulta a jusante relê o raw inteiro, com todas as versões | Staging deduplicado e fato materializada |
| Consultas sem filtro de partição | Escaneiam a tabela toda | `require_partition_filter` e clustering na fato |
| Agente de IA consultando tabelas brutas | Consultas livres e repetidas | Camada semântica com métricas definidas |
