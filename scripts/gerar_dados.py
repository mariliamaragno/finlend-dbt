"""
Gera dados sinteticos para o desafio FinLend (lotes 1 e 2).

O repositorio original nao foi recebido; este script recria os dados seguindo
as regras do enunciado. Seed fixa: rodar de novo gera exatamente os mesmos dados.

Uso:  python scripts/gerar_dados.py
Saida: data/lote_1/*.parquet e data/lote_2/*.parquet

Armadilhas injetadas de proposito (o modelo refatorado precisa trata-las):
  1. transactions e append-only: cada mudanca de status e uma linha nova
     com o mesmo transaction_id (authorized -> captured -> refunded/chargeback).
  2. ~1% das versoes chegam duplicadas (mesmo status, _ingested_at diferente).
  3. ~3% de transacoes 'test' e ~7% 'failed'.
  4. Transacoes entre 21h e 23h59 de Brasilia (00h-03h UTC do dia seguinte).
  5. Um repasse cobre varias transacoes e a taxa vem no repasse inteiro.
  6. Transacoes capturadas e depois estornadas/chargeback continuam no repasse.
  7. 3 merchants com taxa de chargeback acima de 2%.
  8. trade_name de 3 merchants muda no lote 2 (merchants e sobrescrita).
  9. Lote 2: transacoes novas, mudancas de status em transacoes antigas,
     linhas atrasadas (created_at de dias anteriores) e repasses de
     transacoes que ja existiam.
  10. Repasses recentes com paid_at nulo.
"""

import json
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

SEED = 42
N_TRANSACOES_LOTE_1 = 8000
N_TRANSACOES_NOVAS_LOTE_2 = 300
N_MERCHANTS = 20
N_CLIENTES = 3000

INICIO = datetime(2026, 6, 1, 3, 0)          # 01/06/2026 00h em Brasilia
CORTE_LOTE_1 = datetime(2026, 11, 20, 15, 0)  # "agora" do lote 1 (UTC)
FIM_LOTE_2 = datetime(2026, 11, 25, 15, 0)    # "agora" do lote 2 (UTC)

MERCHANTS_CHARGEBACK_ALTO = {"M003", "M011", "M017"}

METODOS = ["pix", "credit_card", "debit_card", "boleto"]
PESOS_METODOS = [0.40, 0.35, 0.15, 0.10]
TAXA_POR_METODO = {"pix": 0.0099, "debit_card": 0.015, "credit_card": 0.032, "boleto": 0.012}
DIAS_REPASSE = {"pix": 1, "debit_card": 1, "boleto": 2, "credit_card": 30}

NOMES = [
    "Padaria Sol", "Mercado Bom Preco", "Farmacia Vida", "Loja Estilo", "Pet Amigo",
    "Auto Pecas Rota", "Livraria Saber", "Cafe Central", "Otica Visao", "Academia Forma",
    "Eletro Mais", "Doceria Mel", "Bike Point", "Floricultura Rosa", "Moveis Lar",
    "Sapataria Passo", "Hortifruti Verde", "Papelaria Traco", "Barbearia Navalha", "Brinquedos Ludo",
]
MCCS = ["5462", "5411", "5912", "5651", "5995", "5533", "5942", "5814", "8043", "7997",
        "5732", "5441", "5940", "5992", "5712", "5661", "5431", "5943", "7241", "5945"]

rnd = random.Random(SEED)


def gerar_merchants():
    base = []
    for i in range(N_MERCHANTS):
        mid = f"M{i + 1:03d}"
        base.append({
            "id": mid,
            "trade_name": NOMES[i],
            "legal_name": f"{NOMES[i]} Comercio Ltda",
            "mcc_code": MCCS[i],
            "updated_at": datetime(2026, 5, 15, 12, 0) + timedelta(days=rnd.randint(0, 10)),
        })
    lote_2 = [dict(m) for m in base]
    for m in lote_2:
        if m["id"] in {"M002", "M008", "M015"}:
            m["trade_name"] = m["trade_name"] + " Express"
            m["updated_at"] = CORTE_LOTE_1 + timedelta(days=2)
    return base, lote_2


def instante_criacao(inicio, fim):
    """Sorteia um created_at; ~20% caem entre 21h e 23h59 de Brasilia."""
    dias = (fim - inicio).days
    while True:
        dia = (inicio + timedelta(days=rnd.randint(0, max(dias, 0)))).date()
        if rnd.random() < 0.20:
            hora_brt = rnd.randint(21, 23)
        else:
            hora_brt = rnd.randint(8, 20)
        brt = datetime(dia.year, dia.month, dia.day, hora_brt, rnd.randint(0, 59), rnd.randint(0, 59))
        utc = brt + timedelta(hours=3)
        if inicio <= utc < fim:
            return utc


def caminho_status(merchant_id):
    """Sequencia de status e o atraso (em horas) de cada mudanca."""
    r = rnd.random()
    if r < 0.03:
        return [("test", 0)]
    if r < 0.10:
        return [("authorized", 0), ("failed", rnd.uniform(0.01, 0.5))]
    if r < 0.13:
        return [("authorized", 0)]  # autorizada e nunca capturada
    caminho = [("authorized", 0), ("captured", rnd.uniform(0.05, 6))]
    p_chargeback = 0.045 if merchant_id in MERCHANTS_CHARGEBACK_ALTO else 0.008
    r2 = rnd.random()
    if r2 < 0.05:
        caminho.append(("refunded", rnd.uniform(24, 24 * 15)))
    elif r2 < 0.05 + p_chargeback:
        caminho.append(("chargeback", rnd.uniform(24 * 10, 24 * 60)))
    return caminho


def gerar_transacoes(n, inicio, fim, prefixo, inicio_seq, chegam_depois_de=None):
    """chegam_depois_de: se informado, todas as linhas so chegam ao warehouse depois desse instante."""
    transacoes = []  # (cabecalho, [versoes])
    for i in range(n):
        tid = f"{prefixo}{inicio_seq + i:06d}"
        merchant_id = f"M{rnd.randint(1, N_MERCHANTS):03d}"
        metodo = rnd.choices(METODOS, PESOS_METODOS)[0]
        valor = max(500, int(rnd.lognormvariate(8.6, 1.0)))  # centavos; mediana ~R$ 54
        criado = instante_criacao(inicio, fim)
        atraso_ingestao_extra = timedelta(0)
        if rnd.random() < 0.02:  # linhas que chegam atrasadas (1 a 6 dias)
            atraso_ingestao_extra = timedelta(days=rnd.uniform(1, 6))
        if chegam_depois_de is not None:
            atraso_ingestao_extra = (chegam_depois_de - criado) + timedelta(hours=rnd.uniform(1, 48))
        cab = {
            "transaction_id": tid,
            "merchant_id": merchant_id,
            "customer_id": f"C{rnd.randint(1, N_CLIENTES):05d}",
            "amount_cents": valor,
            "payment_method": metodo,
            "created_at": criado,
        }
        versoes = []
        acumulado = 0.0
        for status, horas in caminho_status(merchant_id):
            acumulado += horas
            atualizado = criado + timedelta(hours=acumulado)
            ingerido = atualizado + timedelta(minutes=rnd.uniform(1, 30)) + atraso_ingestao_extra
            versoes.append({"status": status, "updated_at": atualizado, "_ingested_at": ingerido})
            if rnd.random() < 0.01:  # versao reenviada pelo ingestor
                versoes.append({"status": status, "updated_at": atualizado,
                                "_ingested_at": ingerido + timedelta(hours=rnd.uniform(1, 12))})
        transacoes.append((cab, versoes))
    return transacoes


def metadata(cab):
    dados = {"acquirer": rnd.choice(["adq_a", "adq_b"]), "nsu": str(rnd.randint(10**8, 10**9 - 1))}
    if cab["payment_method"] in ("credit_card", "debit_card"):
        dados["card_brand"] = rnd.choice(["visa", "mastercard", "elo"])
        dados["installments"] = rnd.choice([1, 1, 1, 2, 3, 6]) if cab["payment_method"] == "credit_card" else 1
    return json.dumps(dados)


def linhas_transacoes(transacoes, ate):
    """Achata em linhas append-only, separando por lote pelo _ingested_at."""
    lote_1, lote_2 = [], []
    for cab, versoes in transacoes:
        meta = metadata(cab)
        for v in versoes:
            if v["_ingested_at"] > ate:
                continue  # ainda nao aconteceu
            linha = {**cab, "status": v["status"], "updated_at": v["updated_at"],
                     "metadata": meta, "_ingested_at": v["_ingested_at"]}
            (lote_1 if v["_ingested_at"] <= CORTE_LOTE_1 else lote_2).append(linha)
    return lote_1, lote_2


def gerar_repasses(transacoes):
    """Um repasse por merchant por data de repasse, cobrindo as transacoes capturadas."""
    grupos = defaultdict(list)
    for cab, versoes in transacoes:
        captura = next((v for v in versoes if v["status"] == "captured"), None)
        if captura is None:
            continue
        data_captura_brt = (captura["updated_at"] - timedelta(hours=3)).date()
        data_repasse = data_captura_brt + timedelta(days=DIAS_REPASSE[cab["payment_method"]])
        grupos[(cab["merchant_id"], data_repasse)].append(cab)

    lote_1, lote_2 = [], []
    seq = 1
    for (merchant_id, data_repasse), cabs in sorted(grupos.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        ingerido = datetime(data_repasse.year, data_repasse.month, data_repasse.day, 9, 0) + timedelta(
            minutes=rnd.randint(0, 120))
        if ingerido > FIM_LOTE_2:
            continue
        bruto = sum(c["amount_cents"] for c in cabs)
        taxa = sum(round(c["amount_cents"] * TAXA_POR_METODO[c["payment_method"]]) for c in cabs)
        pago = datetime(data_repasse.year, data_repasse.month, data_repasse.day, 15, 0) + timedelta(days=1)
        corte = CORTE_LOTE_1 if ingerido <= CORTE_LOTE_1 else FIM_LOTE_2
        linha = {
            "settlement_id": f"S{seq:06d}",
            "merchant_id": merchant_id,
            "transaction_ids": sorted(c["transaction_id"] for c in cabs),
            "gross_amount_cents": bruto,
            "fee_amount_cents": taxa,
            "net_amount_cents": bruto - taxa,
            "settlement_date": data_repasse,
            "paid_at": pago if pago <= corte else None,
            "_ingested_at": ingerido,
        }
        seq += 1
        (lote_1 if ingerido <= CORTE_LOTE_1 else lote_2).append(linha)
    return lote_1, lote_2


def gravar(con, linhas, colunas, tipos, destino):
    con.execute("DROP TABLE IF EXISTS tmp")
    defs = ", ".join(f"{c} {t}" for c, t in zip(colunas, tipos))
    con.execute(f"CREATE TABLE tmp ({defs})")
    con.executemany(f"INSERT INTO tmp VALUES ({', '.join('?' for _ in colunas)})",
                    [[l[c] for c in colunas] for l in linhas])
    con.execute(f"COPY (SELECT * FROM tmp ORDER BY ALL) TO '{destino.as_posix()}' (FORMAT PARQUET)")


def main():
    raiz = Path(__file__).resolve().parent.parent / "data"
    (raiz / "lote_1").mkdir(parents=True, exist_ok=True)
    (raiz / "lote_2").mkdir(parents=True, exist_ok=True)

    merchants_1, merchants_2 = gerar_merchants()
    antigas = gerar_transacoes(N_TRANSACOES_LOTE_1, INICIO, CORTE_LOTE_1, "T", 1)
    novas = gerar_transacoes(N_TRANSACOES_NOVAS_LOTE_2, CORTE_LOTE_1, FIM_LOTE_2, "T", N_TRANSACOES_LOTE_1 + 1)
    # transacoes criadas nos 5 dias antes do corte, mas que so chegam no lote 2
    atrasadas = gerar_transacoes(30, CORTE_LOTE_1 - timedelta(days=5), CORTE_LOTE_1, "T",
                                 N_TRANSACOES_LOTE_1 + N_TRANSACOES_NOVAS_LOTE_2 + 1,
                                 chegam_depois_de=CORTE_LOTE_1)
    todas = antigas + novas + atrasadas

    tx_1, tx_2 = linhas_transacoes(todas, FIM_LOTE_2)
    st_1, st_2 = gerar_repasses(todas)

    col_tx = ["transaction_id", "merchant_id", "customer_id", "amount_cents", "status", "payment_method",
              "created_at", "updated_at", "metadata", "_ingested_at"]
    tip_tx = ["VARCHAR", "VARCHAR", "VARCHAR", "BIGINT", "VARCHAR", "VARCHAR",
              "TIMESTAMP", "TIMESTAMP", "JSON", "TIMESTAMP"]
    col_m = ["id", "trade_name", "legal_name", "mcc_code", "updated_at"]
    tip_m = ["VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "TIMESTAMP"]
    col_s = ["settlement_id", "merchant_id", "transaction_ids", "gross_amount_cents", "fee_amount_cents",
             "net_amount_cents", "settlement_date", "paid_at", "_ingested_at"]
    tip_s = ["VARCHAR", "VARCHAR", "VARCHAR[]", "BIGINT", "BIGINT", "BIGINT", "DATE", "TIMESTAMP", "TIMESTAMP"]

    con = duckdb.connect()
    for lote, tx, ms, st in [(1, tx_1, merchants_1, st_1), (2, tx_2, merchants_2, st_2)]:
        pasta = raiz / f"lote_{lote}"
        gravar(con, tx, col_tx, tip_tx, pasta / "transactions.parquet")
        gravar(con, ms, col_m, tip_m, pasta / "merchants.parquet")
        gravar(con, st, col_s, tip_s, pasta / "settlements.parquet")
        print(f"lote {lote}: {len(tx)} linhas de transacao "
              f"({len({l['transaction_id'] for l in tx})} transacoes), "
              f"{len(ms)} merchants, {len(st)} repasses")


if __name__ == "__main__":
    main()
