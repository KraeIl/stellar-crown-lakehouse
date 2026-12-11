import os

from dotenv import load_dotenv

import duckdb
import plotly.express as px
import streamlit as st

from tcg_lake.analytics import (collection_index, concentration, rankings, read_prices,
                                risk_return, sealed_vs_cards)
from tcg_lake.gold import load_class_portfolios, load_gold
from tcg_lake.storage import GROUP_ID, lake_for

load_dotenv()
st.set_page_config(page_title="Stellar Crown | Lakehouse TCG", layout="wide")
st.title("Stellar Crown")
st.caption("Preços de Pokémon TCG · Coleção SCR e comparativo da turma")


@st.cache_data(ttl=300)
def read_dashboard(target):
    with duckdb.connect() as conn:
        lake = lake_for(target)
        load_gold(lake, conn)
        load_class_portfolios(lake, conn)
        return (
            read_prices(conn),
            conn.table("fato_cambio_diario").df(),
            conn.table("carteiras_detalhe").df(),
            conn.execute("""
                WITH daily AS (
                    SELECT *, max(valor_brl) OVER (PARTITION BY group_id, carteira ORDER BY data) AS pico
                    FROM carteiras_turma
                ), summary AS (
                    SELECT group_id, carteira, arg_max(retorno_acumulado, data) AS retorno,
                           min(valor_brl / nullif(pico, 0) - 1) AS drawdown
                    FROM daily GROUP BY group_id, carteira
                )
                SELECT s.group_id, coalesce(c.sigla, cast(s.group_id AS VARCHAR)) AS colecao,
                       s.carteira, s.retorno, s.drawdown
                FROM summary s LEFT JOIN dim_colecao c USING (group_id)
            """).df(),
        )


try:
    prices, calendar, portfolios, class_summary = read_dashboard(os.getenv("TCG_DASHBOARD_TARGET", "local"))
except FileNotFoundError:
    st.info("Gere a camada Gold para visualizar os dados da coleção.")
    st.stop()

mine = prices[prices.group_id == GROUP_ID]
currency = st.radio("Moeda das análises", ["BRL", "USD"], horizontal=True)
field = "market_price_brl" if currency == "BRL" else "market_price"
if mine.empty:
    st.info("A coleção ainda não tem preços.")
    st.stop()
days = sorted(mine.data.dt.date.unique())
st.caption(f"Período observado: {days[0]:%d/%m/%Y} a {days[-1]:%d/%m/%Y} · {len(days)} dias com preço")
import pandas as pd
missing = pd.date_range(days[0], days[-1], freq="D").difference(pd.to_datetime(days))
if len(missing):
    st.warning("Dias sem coleta: " + ", ".join(day.strftime("%d/%m/%Y") for day in missing))
if mine.fonte.str.contains("histórico", regex=False).any():
    st.caption("Histórico importado aparece nas análises. A carteira começa na primeira coleta própria.")
if mine.data.nunique() < 2:
    st.info("As análises de evolução ficam disponíveis conforme entram novos dias de coleta.")
if mine[field].isna().all():
    st.info("A série ainda não tem valores para a moeda escolhida.")
tabs = st.tabs(["Variação", "Selados × cartas", "Coleções", "Raridade", "Risco e retorno", "Carteiras"])
link = st.column_config.LinkColumn("TCGplayer", display_text="Abrir produto")
image = st.column_config.ImageColumn("Carta")
pct = st.column_config.NumberColumn(format="percent")


def show_cards(frame, cols):
    st.dataframe(frame[cols], hide_index=True, column_config={
        "url": link, "image_url": image, "variacao": pct, "efeito_carta": pct,
        "efeito_cambio": pct, "efeito_cruzado": pct, "retorno": pct, "volatilidade": pct,
    })


with tabs[0]:
    st.subheader("Maiores valorizações e desvalorizações")
    if mine.data.nunique() >= 2:
        data = rankings(mine, field)
        cols = ["image_url", "nome", "acabamento", f"{field}_inicio", field, "variacao",
                "efeito_carta", "efeito_cambio", "efeito_cruzado", "url"]
        st.caption("Corte de US$ 1 no início. Os três efeitos decompõem a variação em BRL.")
        left, right = st.columns(2)
        with left:
            st.markdown("**Valorizações**")
            show_cards(data[data.variacao > 0].nlargest(10, "variacao"), cols)
        with right:
            st.markdown("**Desvalorizações**")
            show_cards(data[data.variacao < 0].nsmallest(10, "variacao"), cols)
with tabs[1]:
    st.subheader("Selados e cartas a partir de Double Rare")
    st.line_chart(sealed_vs_cards(mine, field), y_label="Índice base 100")
with tabs[2]:
    st.subheader("Valorização das coleções e da PTAX")
    indices = collection_index(prices, calendar, field)
    if not indices.empty:
        chart = px.line(indices, labels={"value": "Índice base 100", "variable": "Série"})
        for trace in chart.data:
            if trace.name in {"SCR", "PTAX"}:
                trace.update(line={"width": 4, "dash": "dot" if trace.name == "PTAX" else "solid"})
        st.plotly_chart(chart)
with tabs[3]:
    st.subheader("Concentração do valor por raridade")
    shares, counts = concentration(prices, field)
    if not shares.empty:
        chart = px.bar(shares, x="colecao", y="participacao", color="raridade", barmode="stack")
        chart.update_yaxes(tickformat=".0%")
        st.plotly_chart(chart)
        st.dataframe(counts, hide_index=True)
with tabs[4]:
    st.subheader("Retorno e volatilidade das cartas")
    risk = risk_return(prices, field)
    if risk.empty:
        st.info("A análise exige ao menos dois retornos entre dias consecutivos e preço inicial acima de US$ 5.")
    else:
        chart = px.scatter(risk, x="volatilidade", y="retorno", color="colecao",
                           hover_name="nome", hover_data=["acabamento"],
                           custom_data=["nome", "colecao", "acabamento"])
        chart.update_xaxes(tickformat=".1%")
        chart.update_yaxes(tickformat=".1%")
        event = st.plotly_chart(chart, on_select="rerun", selection_mode="points")
        if event.selection.points:
            point = event.selection.points[0]["customdata"]
            risk = risk[(risk.nome == point[0]) & (risk.colecao == point[1]) & (risk.acabamento == point[2])]
        show_cards(risk, ["image_url", "nome", "acabamento", "colecao", "volatilidade", "retorno", "url"])
with tabs[5]:
    st.subheader("Carteiras com R$ 1.000")
    if portfolios.empty:
        st.info("As carteiras precisam da PTAX aplicável no primeiro dia da coleção.")
    else:
        fee = st.toggle("Aplicar taxa de venda", value=True)
        value = "valor_brl" if fee else "valor_sem_taxa"
        chart = px.line(portfolios, x="data", y=value, color="carteira", markers=True,
                        hover_data=["preco_carregado", "cdi_publicado", "data_ptax"])
        st.plotly_chart(chart)
        closing = portfolios.sort_values("data").groupby("carteira").tail(1).copy()
        cdi = closing.loc[closing.carteira == "cdi", value].iloc[0]
        closing["retorno"] = closing[value] / 1000 - 1
        closing["excesso"] = (closing[value] - cdi) / 1000
        drawdowns = portfolios.groupby("carteira")[value].apply(lambda v: (v / v.cummax() - 1).min())
        closing["perda_maxima"] = closing.carteira.map(drawdowns)
        st.dataframe(closing[["carteira", value, "retorno", "excesso", "perda_maxima",
                              "dias_preco_carregado", "composicao"]], hide_index=True,
                     column_config={k: pct for k in ("retorno", "excesso", "perda_maxima")})
    if not class_summary.empty:
        st.markdown("**Placar da turma**")
        board = class_summary.pivot(index="colecao", columns="carteira", values="retorno")
        left, center, right = st.columns(3)
        if {"selado", "cdi"} <= set(board):
            left.metric("Selados que superaram o CDI", int((board.selado > board.cdi).sum()))
        if {"cesta_raras", "dolar"} <= set(board):
            center.metric("Cestas que superaram o dólar", int((board.cesta_raras > board.dolar).sum()))
        best = class_summary.loc[class_summary.drawdown.idxmax()] if class_summary.drawdown.notna().any() else None
        if best is not None:
            right.metric("Menor perda máxima", f"{best.colecao} · {abs(best.drawdown):.1%}")
        st.dataframe(class_summary, hide_index=True, column_config={"retorno": pct, "drawdown": pct})
