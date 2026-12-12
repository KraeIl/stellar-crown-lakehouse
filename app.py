import os

from dotenv import load_dotenv

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

from tcg_lake.analytics import (class_portfolio_summary, collection_index, concentration,
                                drawdown_leaders, portfolio_comparison, rankings, read_prices,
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
            class_portfolio_summary(conn),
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
missing = pd.date_range(days[0], days[-1], freq="D").difference(pd.to_datetime(days))
if len(missing):
    st.warning("Dias sem coleta: " + ", ".join(day.strftime("%d/%m/%Y") for day in missing))
if mine.fonte.str.contains("histórico", regex=False).any():
    st.caption("A carga inicial contém snapshots históricos reais. As carteiras são simuladas desde a primeira data disponível.")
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
    st.caption("Própria: até R$ 300 em um selado acessível, R$ 100 por carta acessível (até cinco) e restante em CDI. Revisão 2 do ADR-003.")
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
        observed = portfolios.groupby("carteira").data.nunique()
        drawdowns = portfolios.sort_values("data").groupby("carteira")[value].apply(
            lambda v: (v / v.cummax() - 1).min()
        ).where(observed >= 2)
        closing["perda_maxima"] = closing.carteira.map(drawdowns)
        empty_holdings = closing.composicao.eq("")
        cash_labels = {"selado": "Caixa em CDI (nenhuma unidade)", "cesta_raras": "Caixa em CDI (nenhuma unidade)",
                       "propria": "Caixa em CDI (nenhuma unidade)", "cdi": "Caixa remunerado pelo CDI",
                       "dolar": "Dólares mantidos em caixa"}
        closing.loc[empty_holdings, "composicao"] = closing.loc[empty_holdings, "carteira"].map(cash_labels)
        if (observed < 2).any():
            st.caption("Perda máxima indisponível para carteiras com apenas um dia observado.")
        st.dataframe(closing[["carteira", value, "retorno", "excesso", "perda_maxima",
                              "dias_preco_carregado", "composicao"]], hide_index=True,
                     column_config={k: pct for k in ("retorno", "excesso", "perda_maxima")})
    if not class_summary.empty:
        st.markdown("**Placar da turma**")
        labels = {"selado": "Selado", "cesta_raras": "Cesta de raras", "propria": "Própria",
                  "dolar": "Dólar", "cdi": "CDI"}
        left, center, right = st.columns(3)
        selados, total_selados = portfolio_comparison(class_summary, "selado", "cdi")
        cestas, total_cestas = portfolio_comparison(class_summary, "cesta_raras", "dolar")
        left.metric("Selados que superaram o CDI", f"{selados} / {total_selados}" if total_selados else "—")
        center.metric("Cestas que superaram o dólar", f"{cestas} / {total_cestas}" if total_cestas else "—")
        leaders = drawdown_leaders(class_summary)
        if leaders.empty:
            right.metric("Menor perda máxima", "—")
        elif len(leaders) == 1:
            best = leaders.iloc[0]
            right.metric("Menor perda máxima", f"{abs(best.drawdown):.1%}")
            right.caption(f"{best.colecao} · {labels.get(best.carteira, best.carteira)}")
        else:
            right.metric("Menor perda máxima", f"{abs(leaders.drawdown.iloc[0]):.1%}")
            right.caption(f"Empate entre {len(leaders)} carteiras")
        st.caption("O placar compara cada carteira em seu período observado. As duas comparações "
                   "de retorno exigem datas inicial e final iguais dentro da coleção. "
                   "Carteiras com menos de dois dias não entram nos indicadores.")
        if not leaders.empty:
            names = ", ".join(f"{row.colecao} ({labels.get(row.carteira, row.carteira)})"
                              for row in leaders.itertuples(index=False))
            st.caption(f"Menor perda máxima observada: {names}.")
        board = class_summary.copy()
        board["carteira"] = board.carteira.map(labels).fillna(board.carteira)
        board["situacao"] = board.dias_observados.map(
            lambda days: "Histórico insuficiente" if days < 2 else "Comparável no próprio período"
        )
        board = board[["colecao", "carteira", "inicio", "fim", "dias_observados",
                       "retorno", "drawdown", "situacao", "group_id"]]
        st.dataframe(board, hide_index=True, column_config={
            "colecao": "Coleção", "carteira": "Estratégia",
            "inicio": st.column_config.DateColumn("Início", format="DD/MM/YYYY"),
            "fim": st.column_config.DateColumn("Fim", format="DD/MM/YYYY"),
            "dias_observados": "Dias", "retorno": st.column_config.NumberColumn("Retorno", format="percent"),
            "drawdown": st.column_config.NumberColumn("Perda máxima", format="percent"),
            "situacao": "Situação", "group_id": "ID da coleção",
        })
