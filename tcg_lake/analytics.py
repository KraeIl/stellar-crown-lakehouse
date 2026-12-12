from __future__ import annotations

import pandas as pd

RARE = {"double rare", "ultra rare", "illustration rare", "special illustration rare",
        "hyper rare", "mega hyper rare", "ace spec rare", "shiny rare", "shiny ultra rare"}


def read_prices(conn):
    return conn.execute("""
        SELECT f.*, a.acabamento, p.nome, p.tipo_produto, p.raridade, p.image_url, p.url,
               c.nome AS colecao, c.sigla,
               f.data - c.data_lancamento AS dias_desde_lancamento
        FROM fato_preco_diario f
        JOIN dim_acabamento a USING (acabamento_id)
        JOIN dim_produto p USING (group_id, product_id)
        JOIN dim_colecao c USING (group_id)
        ORDER BY f.data, group_id, product_id, acabamento_id
    """).df()


def cards(frame):
    return frame[(frame.tipo_produto == "carta") & (frame.raridade.fillna("").str.casefold() != "code card")]


def distinct_products(frame):
    return frame.sort_values(["market_price", "acabamento_id"], ascending=[False, True]).drop_duplicates(
        ["group_id", "data", "product_id"]
    )


def rankings(frame, currency):
    start, end = frame.data.min(), frame.data.max()
    valid = cards(frame)
    fields = ["product_id", "acabamento_id"]
    initial = valid[(valid.data == start) & (valid.market_price > 1)]
    recent = valid[valid.data == end]
    initial = initial[fields + ["market_price", "market_price_brl", "ptax_venda"]]
    joined = recent.merge(initial, on=fields, suffixes=("", "_inicio")).copy()
    joined["efeito_carta"] = joined.market_price / joined.market_price_inicio - 1
    joined["efeito_cambio"] = joined.ptax_venda / joined.ptax_venda_inicio - 1
    joined["efeito_cruzado"] = joined.efeito_carta * joined.efeito_cambio
    joined["variacao"] = joined[currency] / joined[f"{currency}_inicio"] - 1
    return joined.dropna(subset=["variacao"])


def indexed(series):
    series = series.sort_index().dropna()
    return series / series.iloc[0] * 100 if not series.empty and series.iloc[0] > 0 else series.iloc[:0]


def sealed_vs_cards(frame, currency):
    chosen = distinct_products(frame.dropna(subset=[currency]))
    rare = cards(chosen)
    rare = rare[rare.raridade.fillna("").str.casefold().isin(RARE)]
    sealed = chosen[chosen.tipo_produto == "selado"]
    series = pd.concat({"Selados": indexed(sealed.groupby("data")[currency].mean()),
                        "Cartas Double Rare+": indexed(rare.groupby("data")[currency].sum())}, axis=1)
    return series.reindex(pd.date_range(frame.data.min(), frame.data.max(), freq="D")).rename_axis("data")


def collection_index(frame, calendar, currency):
    chosen = distinct_products(cards(frame).dropna(subset=[currency]))
    aggregates = chosen.groupby(["data", "sigla"])[currency].sum().unstack()
    if aggregates.empty:
        return aggregates
    counts = aggregates.notna().sum(axis=1)
    first = counts[counts == counts.max()].index.min()
    aggregates = aggregates.loc[first:, aggregates.loc[first].notna()]
    base = aggregates.loc[first]
    series = aggregates.div(base.where(base > 0)) * 100
    fx = calendar.set_index("data").cotacao_venda
    if first in fx.index and pd.notna(fx.loc[first]):
        series["PTAX"] = fx.reindex(series.index) / fx.loc[first] * 100
    return series.reindex(pd.date_range(first, aggregates.index.max(), freq="D")).rename_axis("data")


def concentration(frame, currency):
    latest = frame.groupby("group_id").data.transform("max")
    chosen = distinct_products(cards(frame[frame.data == latest]).dropna(subset=[currency]))
    shares, counts = [], []
    for sigla, group in chosen.groupby("sigla"):
        total = group[currency].sum()
        if total <= 0:
            continue
        by_rarity = group.assign(raridade=group.raridade.fillna("Sem raridade")).groupby("raridade")[currency].sum()
        shares.extend({"colecao": sigla, "raridade": rarity, "participacao": value / total}
                      for rarity, value in by_rarity.items())
        running = group[currency].sort_values(ascending=False).cumsum()
        counts.append({"colecao": sigla, "cartas_para_80_pct": int((running < total * .8).sum()) + 1,
                       "data": group.data.iloc[0]})
    return pd.DataFrame(shares), pd.DataFrame(counts)


def risk_return(frame, currency):
    result = []
    valid = cards(frame)
    for (_, _, _), group in valid.groupby(["group_id", "product_id", "acabamento_id"]):
        group = group.sort_values("data").dropna(subset=[currency])
        if len(group) < 3 or group.market_price.iloc[0] <= 5 or group[currency].iloc[0] <= 0:
            continue
        prices = group[currency]
        daily = (prices / prices.shift(1).where(prices.shift(1) > 0) - 1).where(
            group.data.diff().dt.days.eq(1))
        if daily.count() < 2:
            continue
        last = group.iloc[-1]
        result.append({"nome": last.nome, "colecao": last.sigla, "acabamento": last.acabamento,
                       "volatilidade": daily.std(), "retorno": prices.iloc[-1] / prices.iloc[0] - 1,
                       "image_url": last.image_url, "url": last.url})
    return pd.DataFrame(result)


def class_portfolio_summary(conn):
    return conn.execute("""
        WITH daily AS (
            SELECT *, max(valor_brl) OVER (
                PARTITION BY group_id, carteira ORDER BY data
            ) AS pico
            FROM carteiras_turma
            WHERE valor_brl IS NOT NULL
        ), summary AS (
            SELECT group_id, carteira,
                   min(data) AS inicio, max(data) AS fim,
                   count(DISTINCT data) AS dias_observados,
                   arg_max(retorno_acumulado, data) AS retorno,
                   CASE WHEN count(DISTINCT data) >= 2
                        THEN min(valor_brl / nullif(pico, 0) - 1)
                   END AS drawdown
            FROM daily GROUP BY group_id, carteira
        )
        SELECT s.group_id, coalesce(c.sigla, cast(s.group_id AS VARCHAR)) AS colecao,
               s.carteira, s.inicio, s.fim, s.dias_observados, s.retorno, s.drawdown
        FROM summary s LEFT JOIN dim_colecao c USING (group_id)
        ORDER BY s.group_id, s.carteira
    """).df()


def portfolio_comparison(summary, strategy, benchmark):
    columns = ["group_id", "inicio", "fim"]
    valid = summary[(summary.dias_observados >= 2) & summary.retorno.notna()]
    pairs = valid[valid.carteira == strategy].merge(
        valid[valid.carteira == benchmark], on=columns, suffixes=("_carteira", "_referencia")
    )
    return int((pairs.retorno_carteira > pairs.retorno_referencia).sum()), len(pairs)


def drawdown_leaders(summary):
    valid = summary[(summary.dias_observados >= 2) & summary.drawdown.notna()]
    if valid.empty:
        return valid
    best = valid.drawdown.max()
    return valid[(valid.drawdown - best).abs() <= 1e-10].sort_values(
        ["colecao", "carteira", "group_id"]
    )
