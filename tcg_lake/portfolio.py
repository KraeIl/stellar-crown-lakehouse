from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

import pyarrow as pa

BUDGET = Decimal("1000")
portfolio_schema = pa.schema([
    ("data", pa.date32()), ("group_id", pa.int32()), ("carteira", pa.string()),
    ("valor_brl", pa.float64()), ("retorno_acumulado", pa.float64()), ("taxa_venda", pa.float64()),
])
detail_schema = portfolio_schema
for name, typ in [
    ("valor_sem_taxa", pa.float64()), ("excesso_cdi", pa.float64()),
    ("drawdown", pa.float64()), ("dias_preco_carregado", pa.int32()),
    ("preco_carregado", pa.bool_()), ("cdi_publicado", pa.bool_()), ("data_ptax", pa.date32()),
    ("composicao", pa.string()),
]:
    detail_schema = detail_schema.append(pa.field(name, typ))

LISTINGS = """
SELECT f.data, f.product_id, f.acabamento_id, f.market_price, p.nome,
       p.tipo_produto, p.categoria_selado, p.raridade
FROM fato_preco_diario f
JOIN dim_produto p USING (group_id, product_id)
WHERE f.group_id = ?
ORDER BY f.data, f.product_id, f.acabamento_id
"""


@dataclass(frozen=True)
class Holding:
    product_id: int
    finish_id: int
    quantity: int
    name: str


def positions(candidates, allocation, sell_fx):
    holdings, cash = [], BUDGET
    for _, product_id, finish_id, usd, name, *_ in candidates:
        unit_price = Decimal(str(usd)) * sell_fx
        quantity = int(allocation // unit_price)
        if quantity:
            holdings.append(Holding(product_id, finish_id, quantity, name))
            cash -= quantity * unit_price
    return holdings, float(cash)


def own_positions(cards, sealed, sell_fx):
    """Diversificação do ADR-003, revisão 2; candidatos ordenados pelo preço inicial."""
    def affordable(row, allocation):
        return Decimal(str(row[3])) * sell_fx <= allocation

    sealed_budget = Decimal(300)
    card_budget = Decimal(100)
    selected_sealed = [row for row in sealed if affordable(row, sealed_budget)][:1]
    selected_cards = [row for row in cards if affordable(row, card_budget)][:5]
    sealed_holdings, sealed_cash = positions(selected_sealed, sealed_budget, sell_fx)
    card_holdings, card_cash = positions(selected_cards, card_budget, sell_fx)
    return sealed_holdings + card_holdings, sealed_cash + card_cash - float(BUDGET)


def calculate_portfolios(conn, group_id: int, fee: float) -> pa.Table:
    if not 0 <= fee < 1:
        raise ValueError("A taxa de venda deve estar entre 0 e 1, sem incluir 1.")
    listings = conn.execute(LISTINGS, [group_id]).fetchall()
    if not listings:
        return detail_schema.empty_table()
    start, end = conn.execute(
        "SELECT min(data), max(data) FROM fato_preco_diario WHERE group_id = ?", [group_id]
    ).fetchone()
    if start is None:
        return detail_schema.empty_table()
    first = start
    calendar = conn.execute("""
        SELECT data, cotacao_compra, cotacao_venda, taxa_cdi_pct, cdi_publicado, data_ptax
        FROM fato_cambio_diario WHERE data BETWEEN ? AND ? ORDER BY data
    """, [start, end]).fetchall()
    if not calendar or calendar[0][2] is None:
        return detail_schema.empty_table()
    sell_fx = Decimal(str(calendar[0][2]))
    initial_prices = sorted((row for row in listings if row[0] == first and row[3] and row[3] > 0),
                            key=lambda row: (-row[3], row[1], row[2]))
    cards, sealed = {}, {}
    for row in initial_prices:
        if row[5] == "carta" and (row[7] or "").casefold() != "code card":
            cards.setdefault(row[1], row)
        elif row[5] == "selado":
            sealed.setdefault(row[1], row)
    box = next((row for row in sealed.values() if row[6] == "Booster Box"), None)
    target = box or next(iter(sealed.values()), None)
    selected_cards = list(cards.values())[:10]
    allocations = {
        "selado": positions([target] if target else [], BUDGET, sell_fx),
        "cesta_raras": positions(selected_cards, Decimal(100), sell_fx),
        "propria": own_positions(cards.values(), sealed.values(), sell_fx),
        "dolar": ([], 0.0),
        "cdi": ([], float(BUDGET)),
    }
    observed = defaultdict(dict)
    for day, product_id, finish_id, usd, *_ in listings:
        if usd is not None:
            observed[day][product_id, finish_id] = usd
    last_prices = {}
    peak = defaultdict(float)
    carried_days = defaultdict(int)
    factor = 1.0
    result = []
    for day, buy_fx, _, cdi_pct, cdi_published, fx_day in calendar:
        factor *= 1 + cdi_pct / 100
        day_prices = observed[day]
        last_prices.update(day_prices)
        cdi_value = float(BUDGET) * factor
        for name, (holdings, cash) in allocations.items():
            carried = any((item.product_id, item.finish_id) not in day_prices for item in holdings)
            carried_days[name] += int(carried)
            gross = sum(item.quantity * last_prices[item.product_id, item.finish_id] for item in holdings)
            rate = fee if name in {"selado", "cesta_raras", "propria"} else 0.0
            if name == "dolar":
                gross = float(BUDGET / sell_fx)
            no_fee = cash * factor + gross * buy_fx
            value = cash * factor + gross * buy_fx * (1 - rate)
            peak[name] = max(peak[name], value)
            result.append({
                "data": day, "group_id": group_id, "carteira": name, "valor_brl": value,
                "retorno_acumulado": value / float(BUDGET) - 1, "taxa_venda": rate,
                "valor_sem_taxa": no_fee, "excesso_cdi": (value - cdi_value) / float(BUDGET),
                "drawdown": value / peak[name] - 1 if peak[name] else 0.0,
                "dias_preco_carregado": carried_days[name], "preco_carregado": carried,
                "cdi_publicado": cdi_published, "data_ptax": fx_day,
                "composicao": ", ".join(f"{item.quantity}× {item.name}" for item in holdings),
            })
    return pa.Table.from_pylist(result, schema=detail_schema)
