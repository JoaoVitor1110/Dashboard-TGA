import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import time

st.set_page_config(
    page_title="TGA Empregos — Dashboard",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

TOKEN = "3ec47984-37e8-4de8-a5fc-814148740fbc"
BASE_URL = "https://tgaempregos.tweezer.jobs/api/v1/"
HEADERS = {"Authorization": f"Token {TOKEN}", "Accept": "application/json"}

st.markdown("""
<style>
    div[data-testid="stMetric"] {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1rem 1.2rem;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=300)
def fetch_vagas(status=None, time_filter=None):
    all_results = []
    page = 1
    while True:
        params = {"page": page, "page_size": 200}
        if status:
            params["status"] = status
        if time_filter:
            params["time"] = time_filter
        try:
            r = requests.get(BASE_URL + "vagas/", headers=HEADERS, params=params, timeout=15)
            r.raise_for_status()
            data = r.json()
        except requests.exceptions.RequestException as e:
            st.error(f"Erro ao conectar na API: {e}")
            return pd.DataFrame()
        results = data.get("results", [])
        all_results.extend(results)
        if not data.get("next"):
            break
        page += 1
        if page > 20:
            break
    if not all_results:
        return pd.DataFrame()
    df = pd.DataFrame(all_results)
    df["register_date"] = pd.to_datetime(df["register_date"], errors="coerce")
    df["open_days"] = pd.to_numeric(df["open_days"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(1).astype(int)
    df["salary"] = pd.to_numeric(df["salary"], errors="coerce")
    for col in ["qtd_close", "qtd_forward", "qtd_selection"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    for col in ["comp_name", "comp_name_fantasy", "status", "branch", "function_area", "line_business"]:
        if col not in df.columns:
            df[col] = None
    df["city"] = df["city"].fillna("Não informado").str.strip()
    df["picker"] = df["picker"].fillna("Sem registro").str.strip()
    df["job_type"] = df["job_type"].fillna("Não informado").str.strip()
    if "urgent" not in df.columns:
        df["urgent"] = False
    df["urgent"] = df["urgent"].fillna(False)
    return df


@st.cache_data(ttl=300)
def fetch_procsel():
    all_results = []
    page = 1
    while True:
        params = {"page": page, "page_size": 200}
        try:
            r = requests.get(BASE_URL + "procsel/", headers=HEADERS, params=params, timeout=15)
            if r.status_code in [404, 403]:
                return pd.DataFrame()
            r.raise_for_status()
            data = r.json()
        except:
            return pd.DataFrame()
        results = data.get("results", [])
        all_results.extend(results)
        if not data.get("next"):
            break
        page += 1
        if page > 20:
            break
    if not all_results:
        return pd.DataFrame()
    df = pd.DataFrame(all_results)
    for col in ["dt_insertion", "dt_approved", "dt_forwarded", "dt_start"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


# ── Sidebar ──
with st.sidebar:
    try:
        st.image("https://tgaempregos.tweezer.jobs/media/images/logo_cliente.png", width=160)
    except:
        st.markdown("## TGA Empregos")
    st.markdown("---")
    st.subheader("⚙️ Filtros")
    status_opt = ["Todas", "Aberta", "Fechada", "Cancelada", "Suspensa", "Reaberta"]
    status_sel = st.selectbox("Status da vaga", status_opt)
    time_opt = {"Todas": None, "Últimas 24h": "DAY", "Últimos 7 dias": "WEEK", "Últimos 30 dias": "MONTH"}
    time_sel = st.selectbox("Período", list(time_opt.keys()))
    st.markdown("---")
    auto_refresh = st.toggle("Auto-refresh (5 min)", value=False)
    if st.button("🔄 Atualizar agora", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.markdown("---")
    st.caption(f"Atualizado: {datetime.now().strftime('%d/%m/%Y %H:%M')}")

# ── Carrega dados ──
status_param = None if status_sel == "Todas" else status_sel
time_param = time_opt[time_sel]

with st.spinner("Carregando dados da API Tweezer..."):
    df = fetch_vagas(status=status_param, time_filter=time_param)
    df_proc = fetch_procsel()

if df.empty:
    st.error("⚠️ Não foi possível carregar os dados. Verifique o token e a conexão.")
    st.stop()

# ── Header ──
st.title("💼 TGA Empregos — Dashboard RH")
st.caption("Dados em tempo real via API Tweezer · Cache de 5 minutos")

# ── KPIs ──
total_vagas = len(df)
total_posicoes = int(df["quantity"].sum())
total_urgentes = int(df["urgent"].sum())
total_recrutadoras = df["picker"].nunique()
total_cidades = df["city"].nunique()
media_dias = int(df["open_days"].mean())

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("📋 Vagas cadastradas", f"{total_vagas:,}")
c2.metric("🎯 Posições abertas", f"{total_posicoes:,}")
c3.metric("🚨 Urgentes", f"{total_urgentes:,}")
c4.metric("👤 Recrutadoras", f"{total_recrutadoras}")
c5.metric("📍 Cidades", f"{total_cidades}")
c6.metric("⏱️ Média dias aberto", f"{media_dias}d")

if "qtd_close" in df.columns and df["qtd_close"].sum() > 0:
    st.markdown("---")
    k1, k2, k3 = st.columns(3)
    k1.metric("✅ Vagas Fechadas", int(df["qtd_close"].sum()))
    k2.metric("📨 Encaminhamentos", int(df["qtd_forward"].sum()) if "qtd_forward" in df.columns else "—")
    if "qtd_selection" in df.columns:
        k3.metric("🔍 Em Seleção", int(df["qtd_selection"].sum()))

st.markdown("---")

# ── Tabs ──
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🏆 Ranking Recrutadoras", "🏢 Empresas", "📍 Cidades", "📊 Análises", "📋 Vagas"
])

# TAB 1 — Ranking
with tab1:
    st.subheader("🏆 Ranking de Recrutadoras")
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("##### Vagas cadastradas")
        rank = df.groupby("picker").size().reset_index(name="vagas").sort_values("vagas", ascending=False).head(12)
        fig = px.bar(rank, x="vagas", y="picker", orientation="h",
                     color="vagas", color_continuous_scale="Blues",
                     labels={"picker": "", "vagas": "Vagas"}, height=420)
        fig.update_layout(showlegend=False, coloraxis_showscale=False,
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                          yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.markdown("##### Posições abertas (quantity)")
        rank2 = df.groupby("picker")["quantity"].sum().reset_index(name="posicoes").sort_values("posicoes", ascending=False).head(12)
        fig2 = px.bar(rank2, x="posicoes", y="picker", orientation="h",
                      color="posicoes", color_continuous_scale="Greens",
                      labels={"picker": "", "posicoes": "Posições"}, height=420)
        fig2.update_layout(showlegend=False, coloraxis_showscale=False,
                           plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                           yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig2, use_container_width=True)

    if "qtd_close" in df.columns and df["qtd_close"].sum() > 0:
        st.markdown("##### 🥇 Quem mais fechou vagas")
        rank3 = df.groupby("picker")["qtd_close"].sum().reset_index(name="fechadas").sort_values("fechadas", ascending=False).head(12)
        fig3 = px.bar(rank3, x="fechadas", y="picker", orientation="h",
                      color="fechadas", color_continuous_scale="Oranges",
                      labels={"picker": "", "fechadas": "Fechadas"}, height=350)
        fig3.update_layout(showlegend=False, coloraxis_showscale=False,
                           plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                           yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig3, use_container_width=True)

    st.markdown("##### Tabela resumo")
    agg = df.groupby("picker").agg(
        Vagas=("id", "count"), Posições=("quantity", "sum"),
        Urgentes=("urgent", "sum"), Média_dias=("open_days", "mean")
    ).reset_index().sort_values("Vagas", ascending=False)
    agg["Média_dias"] = agg["Média_dias"].round(0).astype(int)
    agg.columns = ["Recrutadora", "Vagas", "Posições", "Urgentes", "Média dias"]
    if "qtd_close" in df.columns:
        cl = df.groupby("picker")["qtd_close"].sum().reset_index()
        cl.columns = ["Recrutadora", "Fechadas"]
        agg = agg.merge(cl, on="Recrutadora", how="left")
    st.dataframe(agg, use_container_width=True, hide_index=True)

# TAB 2 — Empresas
with tab2:
    st.subheader("🏢 Empresas")
    if df["comp_name"].notna().any():
        col_a, col_b = st.columns(2)
        with col_a:
            emp = df[df["comp_name"].notna()].groupby("comp_name").agg(
                vagas=("id","count"), posicoes=("quantity","sum")
            ).reset_index().sort_values("vagas", ascending=False).head(15)
            fig = px.bar(emp, x="vagas", y="comp_name", orientation="h",
                         color="vagas", color_continuous_scale="Purples",
                         labels={"comp_name": "", "vagas": "Vagas"}, height=450)
            fig.update_layout(showlegend=False, coloraxis_showscale=False,
                              plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                              yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig, use_container_width=True)
        with col_b:
            if df["line_business"].notna().any():
                ramo = df["line_business"].value_counts().head(10).reset_index()
                ramo.columns = ["Ramo", "Vagas"]
                fig2 = px.pie(ramo, names="Ramo", values="Vagas", hole=0.4, height=450,
                              title="Ramo de atividade")
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("Campo ramo de atividade não disponível.")
        st.dataframe(emp.rename(columns={"comp_name":"Empresa","vagas":"Vagas","posicoes":"Posições"}),
                     use_container_width=True, hide_index=True)
    else:
        st.info("💡 Dados de empresa disponíveis apenas na **API Completa**. Solicite acesso ao suporte da Tweezer.")

# TAB 3 — Cidades
with tab3:
    st.subheader("📍 Distribuição Geográfica")
    col_a, col_b = st.columns(2)
    cidades = df.groupby("city").agg(vagas=("id","count"), posicoes=("quantity","sum")).reset_index().sort_values("vagas", ascending=False).head(15)
    with col_a:
        fig = px.bar(cidades, x="vagas", y="city", orientation="h",
                     color="vagas", color_continuous_scale="Teal",
                     labels={"city": "", "vagas": "Vagas"}, height=480)
        fig.update_layout(showlegend=False, coloraxis_showscale=False,
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                          yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig, use_container_width=True)
    with col_b:
        fig2 = px.bar(cidades.sort_values("posicoes", ascending=False).head(15),
                      x="posicoes", y="city", orientation="h",
                      color="posicoes", color_continuous_scale="Teal",
                      labels={"city": "", "posicoes": "Posições"}, height=480)
        fig2.update_layout(showlegend=False, coloraxis_showscale=False,
                           plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                           yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig2, use_container_width=True)

# TAB 4 — Análises
with tab4:
    st.subheader("📊 Análises")
    col_a, col_b = st.columns(2)
    with col_a:
        tipo = df["job_type"].value_counts().reset_index()
        tipo.columns = ["Tipo", "Vagas"]
        fig = px.pie(tipo, names="Tipo", values="Vagas", hole=0.45, height=320,
                     title="Tipo de contrato", color_discrete_sequence=px.colors.qualitative.Set2)
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
    with col_b:
        urg = df["urgent"].value_counts().reset_index()
        urg["urgent"] = urg["urgent"].map({True: "Urgente", False: "Normal"})
        urg.columns = ["Status", "Vagas"]
        fig2 = px.pie(urg, names="Status", values="Vagas", hole=0.45, height=320,
                      title="Urgentes vs Normal",
                      color_discrete_map={"Urgente": "#ef4444", "Normal": "#3b82f6"})
        fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig2, use_container_width=True)

    df_m = df.dropna(subset=["register_date"]).copy()
    df_m["mes"] = df_m["register_date"].dt.to_period("M").astype(str)
    monthly = df_m.groupby("mes").agg(vagas=("id","count"), posicoes=("quantity","sum")).reset_index().sort_values("mes")
    fig3 = px.line(monthly, x="mes", y=["vagas","posicoes"], markers=True, height=280,
                   title="Vagas cadastradas por mês",
                   labels={"mes":"Mês","value":"Qtd","variable":""})
    fig3.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig3, use_container_width=True)

    col_c, col_d = st.columns(2)
    with col_c:
        fig4 = px.histogram(df, x="open_days", nbins=30, height=280,
                            title="Dias em aberto (distribuição)",
                            labels={"open_days":"Dias","count":"Vagas"},
                            color_discrete_sequence=["#6366f1"])
        fig4.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig4, use_container_width=True)
    with col_d:
        df_sal = df[df["salary"].notna() & (df["salary"] > 0)]
        if not df_sal.empty:
            fig5 = px.box(df_sal, y="salary", height=280, title="Faixa salarial",
                          labels={"salary":"Salário (R$)"},
                          color_discrete_sequence=["#10b981"])
            fig5.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig5, use_container_width=True)
        else:
            st.info("Sem dados de salário disponíveis.")

    if not df_proc.empty:
        st.markdown("---")
        st.subheader("🔍 Processos Seletivos")
        col_e, col_f = st.columns(2)
        with col_e:
            if "approved" in df_proc.columns:
                apv = df_proc["approved"].value_counts().reset_index()
                apv["approved"] = apv["approved"].map({True:"Aprovado",False:"Não aprovado"})
                apv.columns = ["Status","Qtd"]
                fig6 = px.pie(apv, names="Status", values="Qtd", hole=0.4, height=300,
                              title="Aprovações")
                st.plotly_chart(fig6, use_container_width=True)
        with col_f:
            if "stage" in df_proc.columns:
                etapa = df_proc["stage"].value_counts().head(8).reset_index()
                etapa.columns = ["Etapa","Qtd"]
                fig7 = px.bar(etapa, x="Qtd", y="Etapa", orientation="h", height=300,
                              title="Por etapa")
                fig7.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                   yaxis=dict(autorange="reversed"))
                st.plotly_chart(fig7, use_container_width=True)

# TAB 5 — Tabela
with tab5:
    st.subheader("📋 Tabela de Vagas")
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        search = st.text_input("🔎 Buscar título", placeholder="Ex: Auxiliar")
    with col_f2:
        picker_f = st.selectbox("Recrutadora", ["Todas"] + sorted(df["picker"].unique().tolist()))
    with col_f3:
        city_f = st.selectbox("Cidade", ["Todas"] + sorted(df["city"].unique().tolist()))

    dv = df.copy()
    if search:
        dv = dv[dv["title"].str.contains(search, case=False, na=False)]
    if picker_f != "Todas":
        dv = dv[dv["picker"] == picker_f]
    if city_f != "Todas":
        dv = dv[dv["city"] == city_f]

    cols = [c for c in ["title","city","picker","job_type","quantity","salary","open_days","urgent","register_date"] if c in dv.columns]
    st.caption(f"{len(dv):,} vagas")
    st.dataframe(dv[cols].rename(columns={
        "title":"Título","city":"Cidade","picker":"Recrutadora","job_type":"Tipo",
        "quantity":"Qtd","salary":"Salário","open_days":"Dias aberto",
        "urgent":"Urgente","register_date":"Cadastro"
    }), use_container_width=True, hide_index=True)

    csv = dv[cols].to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Baixar CSV", csv, "vagas_tga.csv", "text/csv", use_container_width=True)

if auto_refresh:
    time.sleep(300)
    st.cache_data.clear()
    st.rerun()
