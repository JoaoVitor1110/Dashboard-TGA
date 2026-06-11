import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
import time
import base64
from pathlib import Path

st.set_page_config(
    page_title="TGA Empregos — Dashboard TV",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Configuração ──────────────────────────────────────────────────────────────
# Cole aqui a URL do CSV no SharePoint (link de compartilhamento)
CSV_URL = "COLE_AQUI_A_URL_DO_CSV"

# Fallback: se tiver o arquivo local
CSV_LOCAL = "BACKLOG_ATUALIZADO.csv"

# ── CSS TV 16:9 ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Remove padding padrão */
    .block-container { padding: 0 !important; max-width: 100% !important; }
    header { display: none !important; }
    .stApp { background: #0a0f1e; }
    
    /* Métricas */
    div[data-testid="stMetric"] {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 12px 16px;
        text-align: center;
    }
    div[data-testid="stMetricValue"] { font-size: 2.5rem !important; font-weight: 900 !important; }
    div[data-testid="stMetricLabel"] { font-size: 0.7rem !important; color: #64748b !important; letter-spacing: .08em; }
    
    /* Remove margins */
    .stPlotlyChart { margin: 0 !important; padding: 0 !important; }
    div[data-testid="column"] { padding: 4px !important; }
    
    /* Texto geral */
    * { color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }
    
    /* Dataframe */
    .stDataFrame { font-size: 0.85rem; }

    /* Scrollbar invisível */
    ::-webkit-scrollbar { display: none; }
</style>
""", unsafe_allow_html=True)

# ── Funções ───────────────────────────────────────────────────────────────────
@st.cache_data(ttl=300)  # Atualiza a cada 5 minutos
def load_data(url):
    try:
        # Tenta ler do SharePoint
        if url and url != "COLE_AQUI_A_URL_DO_CSV":
            # Converte URL do SharePoint para download direto
            download_url = url.replace("/:x:/", "/").replace("?e=", "?download=1&e=")
            df = pd.read_csv(download_url, sep=";", encoding="utf-8")
        else:
            # Fallback local
            df = pd.read_csv(CSV_LOCAL, sep=";", encoding="utf-8")
    except Exception as e:
        st.error(f"Erro ao carregar dados: {e}")
        return pd.DataFrame()

    # Renomear colunas
    df.columns = df.columns.str.strip()
    col_map = {
        'LETRA': 'cod', 'STATUS': 'status', 'ID': 'id',
        'CLIENTE': 'cliente', 'VAGA': 'vaga', 'QTD': 'qtd',
        'MODALIDADE': 'modalidade', 'ENTRADA DE VAGA': 'entrada_vaga',
        'PRIORIDADE': 'prioridade', 'RECRUTADOR': 'recrutador',
        'ULTIMA MOVIMENTAÇÃO': 'ultima_mov', 'DIAS EM ABERTO': 'dias_aberto',
        'ULTIMA MOVIMENTAÇÃO2': 'obs1', 'OBSERVAÇÃO': 'observacao'
    }
    df = df.rename(columns=col_map)

    # Tipos
    df['dias_aberto'] = pd.to_numeric(df['dias_aberto'], errors='coerce').fillna(0)
    df['qtd'] = pd.to_numeric(df['qtd'], errors='coerce').fillna(1).astype(int)
    df['status'] = df['status'].fillna('').str.strip().str.upper()
    df['prioridade'] = df['prioridade'].fillna('').str.strip().str.upper()
    df['recrutador'] = df['recrutador'].fillna('').str.strip()
    df['cliente'] = df['cliente'].fillna('').str.strip()
    df['vaga'] = df['vaga'].fillna('').str.strip()
    df['obs1'] = df['obs1'].fillna('').str.strip()

    # Converter datas seriais do Excel
    def excel_date(val):
        try:
            v = float(val)
            if v > 40000:
                from datetime import timedelta
                return (datetime(1899, 12, 30) + timedelta(days=v)).strftime('%Y-%m-%d')
        except:
            pass
        return str(val)[:10] if val else ''

    df['ultima_mov'] = df['ultima_mov'].apply(excel_date)

    return df

def is_ativo(row):
    return row['status'] not in ['FECHADA', 'CANCELADA']

def is_aprovado(row):
    obs = row['obs1'].upper()
    return 'APROVAD' in obs or row['status'] in ['ADMISSIONAL', 'FECHADA']

# ── Carrega dados ─────────────────────────────────────────────────────────────
df = load_data(CSV_URL)
if df.empty:
    st.error("Sem dados. Verifique a URL do CSV.")
    st.stop()

ativos  = df[df.apply(is_ativo, axis=1)]
fechadas = df[df['status'] == 'FECHADA']
urgentes = ativos[ativos['prioridade'] == 'URGENTE'].sort_values('dias_aberto', ascending=False)
alta     = ativos[ativos['prioridade'] == 'ALTA'].sort_values('dias_aberto', ascending=False)

# Stats recrutadoras
rec_stats = df.groupby('recrutador').apply(lambda g: pd.Series({
    'total': len(g),
    'enviadas': g['obs1'].str.upper().str.contains('ENVIAD').sum(),
    'aprovados': g.apply(is_aprovado, axis=1).sum(),
    'fechadas': (g['status'] == 'FECHADA').sum(),
})).reset_index().sort_values('aprovados', ascending=False)
rec_stats = rec_stats[rec_stats['recrutador'] != '']

# Fechadas por dia
fechadas_dia = fechadas.groupby('ultima_mov').size().reset_index(name='n').sort_values('ultima_mov', ascending=False).head(8)

# ── SLIDE STATE ───────────────────────────────────────────────────────────────
if 'slide' not in st.session_state:
    st.session_state.slide = 0
if 'last_change' not in st.session_state:
    st.session_state.last_change = time.time()

# Auto-rotate 12s
if time.time() - st.session_state.last_change > 12:
    st.session_state.slide = (st.session_state.slide + 1) % 3
    st.session_state.last_change = time.time()

# ── LOGO ──────────────────────────────────────────────────────────────────────
# Coloca o arquivo logo_tga_transparente.png na mesma pasta do app.py
logo_b64 = ""
try:
    with open("logo_tga_transparente.png", "rb") as f:
        logo_b64 = base64.b64encode(f.read()).decode()
except:
    pass

# ── TOP BAR ───────────────────────────────────────────────────────────────────
hora = datetime.now().strftime("%H:%M:%S")
data = datetime.now().strftime("%A, %d de %B").capitalize()

logo_html = f'<img src="data:image/png;base64,{logo_b64}" style="height:52px;object-fit:contain"/>' if logo_b64 else '<span style="font-size:1.6rem;font-weight:900;color:#38bdf8">TGA EMPREGOS</span>'

st.markdown(f"""
<div style="display:flex;align-items:center;justify-content:space-between;background:#111827;padding:10px 32px;border-bottom:2px solid #1d4ed8;margin-bottom:8px">
    <div style="display:flex;align-items:center;gap:16px">
        {logo_html}
        <div style="width:1px;height:42px;background:#1d4ed8"></div>
        <span style="font-size:0.75rem;color:#64748b;letter-spacing:.06em">PAINEL OPERACIONAL · BACKLOG DE VAGAS</span>
    </div>
    <div style="display:flex;gap:32px;align-items:center">
        <div style="text-align:center">
            <div style="font-size:2rem;font-weight:900;color:#60a5fa;line-height:1">{len(ativos)}</div>
            <div style="font-size:0.6rem;color:#64748b;letter-spacing:.1em">VAGAS ATIVAS</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:2rem;font-weight:900;color:#f87171;line-height:1">{len(urgentes)}</div>
            <div style="font-size:0.6rem;color:#64748b;letter-spacing:.1em">URGENTES</div>
        </div>
        <div style="text-align:center">
            <div style="font-size:2rem;font-weight:900;color:#4ade80;line-height:1">{len(fechadas)}</div>
            <div style="font-size:0.6rem;color:#64748b;letter-spacing:.1em">FECHADAS</div>
        </div>
        <div style="text-align:right;border-left:1px solid #1e293b;padding-left:20px">
            <div style="font-size:1.6rem;font-weight:700;line-height:1;font-variant-numeric:tabular-nums">{hora}</div>
            <div style="font-size:0.65rem;color:#64748b;margin-top:2px">{data}</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ── NAVEGAÇÃO ──────────────────────────────────────────────────────────────────
col1, col2, col3 = st.columns(3)
slides = ["🚨 PRIORIDADES", "✅ FECHAMENTOS", "👤 RECRUTADORAS"]
with col1:
    if st.button(slides[0], use_container_width=True, type="primary" if st.session_state.slide==0 else "secondary"):
        st.session_state.slide = 0; st.session_state.last_change = time.time()
with col2:
    if st.button(slides[1], use_container_width=True, type="primary" if st.session_state.slide==1 else "secondary"):
        st.session_state.slide = 1; st.session_state.last_change = time.time()
with col3:
    if st.button(slides[2], use_container_width=True, type="primary" if st.session_state.slide==2 else "secondary"):
        st.session_state.slide = 2; st.session_state.last_change = time.time()

PRIO_COLOR = {"URGENTE":"#ef4444","ALTA":"#f97316","MEDIA":"#eab308","BAIXA":"#6b7280"}

def vaga_card(v, cor):
    dias = int(v['dias_aberto'])
    dc = "#ef4444" if dias>=60 else "#f97316" if dias>=30 else "#4ade80"
    rec = v['recrutador'] or "⚠ SEM REC."
    return f"""
    <div style="display:flex;align-items:center;gap:10px;padding:7px 14px;border-bottom:1px solid #0f172a;background:#0d1424">
        <div style="width:3px;align-self:stretch;background:{cor};border-radius:2px;flex-shrink:0"></div>
        <div style="flex:1;min-width:0">
            <div style="font-size:0.95rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{v['vaga']}</div>
            <div style="font-size:0.7rem;color:#64748b;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{v['cliente']}</div>
        </div>
        <span style="font-size:0.7rem;color:#94a3b8;background:#1e293b;padding:2px 8px;border-radius:12px;white-space:nowrap">👤 {rec}</span>
        <span style="font-size:1.1rem;font-weight:900;color:{dc};min-width:42px;text-align:right">{dias}d</span>
    </div>"""

# ── SLIDE 0: PRIORIDADES ───────────────────────────────────────────────────────
if st.session_state.slide == 0:
    col_urg, col_alt = st.columns(2)

    with col_urg:
        st.markdown(f"""
        <div style="padding:8px 14px;background:#1c0a0a;display:flex;align-items:center;gap:8px;border-radius:8px 8px 0 0">
            <span style="font-size:1rem;font-weight:800;color:#f87171;letter-spacing:.06em">⚠ URGENTE</span>
            <span style="font-size:0.7rem;background:#ef4444;color:#fff;padding:2px 9px;border-radius:20px;font-weight:700">{len(urgentes)} vagas</span>
        </div>""", unsafe_allow_html=True)
        cards = "".join(vaga_card(r, "#ef4444") for _, r in urgentes.head(10).iterrows())
        st.markdown(f'<div style="background:#0d1424;border-radius:0 0 8px 8px">{cards}</div>', unsafe_allow_html=True)

    with col_alt:
        st.markdown(f"""
        <div style="padding:8px 14px;background:#1c0f0a;display:flex;align-items:center;gap:8px;border-radius:8px 8px 0 0">
            <span style="font-size:1rem;font-weight:800;color:#fb923c;letter-spacing:.06em">▲ ALTA PRIORIDADE</span>
            <span style="font-size:0.7rem;background:#f97316;color:#fff;padding:2px 9px;border-radius:20px;font-weight:700">{len(alta)} vagas</span>
        </div>""", unsafe_allow_html=True)
        cards = "".join(vaga_card(r, "#f97316") for _, r in alta.head(10).iterrows())
        st.markdown(f'<div style="background:#0d1424;border-radius:0 0 8px 8px">{cards}</div>', unsafe_allow_html=True)

# ── SLIDE 1: FECHAMENTOS ───────────────────────────────────────────────────────
elif st.session_state.slide == 1:
    col_graf, col_lista = st.columns([1.3, 1])

    with col_graf:
        st.markdown('<div style="font-size:0.95rem;font-weight:800;color:#4ade80;letter-spacing:.06em;margin-bottom:12px">✅ FECHADAS POR DATA</div>', unsafe_allow_html=True)
        if not fechadas_dia.empty:
            fig = px.bar(fechadas_dia, x='n', y='ultima_mov', orientation='h',
                         color_discrete_sequence=["#22c55e"], height=340)
            fig.update_layout(
                plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)',
                font_color='#94a3b8', showlegend=False,
                xaxis=dict(showgrid=False, title=''),
                yaxis=dict(showgrid=False, title='', autorange='reversed'),
                margin=dict(l=0,r=0,t=0,b=0),
            )
            fig.update_traces(text=fechadas_dia['n'], textposition='outside', textfont_color='#4ade80', textfont_size=14)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown(f"""
        <div style="padding:12px 16px;background:#052e16;border-radius:8px;display:flex;justify-content:space-between;align-items:center;margin-top:8px">
            <span style="font-size:0.8rem;color:#86efac;font-weight:600">TOTAL VAGAS FECHADAS</span>
            <span style="font-size:2.5rem;font-weight:900;color:#4ade80">{len(fechadas)}</span>
        </div>""", unsafe_allow_html=True)

    with col_lista:
        st.markdown('<div style="font-size:0.95rem;font-weight:800;color:#94a3b8;letter-spacing:.06em;margin-bottom:12px">ÚLTIMAS FECHADAS</div>', unsafe_allow_html=True)
        for _, v in fechadas.head(12).iterrows():
            st.markdown(f"""
            <div style="padding:6px 10px;background:#052e16;border-radius:6px;margin-bottom:4px;display:flex;align-items:center;gap:8px">
                <div style="width:3px;background:#4ade80;border-radius:2px;align-self:stretch;flex-shrink:0"></div>
                <div style="flex:1;min-width:0">
                    <div style="font-size:0.8rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{v['vaga']}</div>
                    <div style="font-size:0.65rem;color:#86efac">{v['cliente']} · {v['recrutador'] or '—'}</div>
                </div>
                <span style="font-size:0.65rem;color:#4ade80;font-weight:700;flex-shrink:0">{v['ultima_mov'][5:] if v['ultima_mov'] else '—'}</span>
            </div>""", unsafe_allow_html=True)

# ── SLIDE 2: RECRUTADORAS ──────────────────────────────────────────────────────
elif st.session_state.slide == 2:
    col_aprov, col_resto = st.columns(2)

    with col_aprov:
        st.markdown('<div style="font-size:0.95rem;font-weight:800;color:#fbbf24;letter-spacing:.06em;margin-bottom:12px">🏆 CANDIDATOS APROVADOS</div>', unsafe_allow_html=True)
        medalhas = ["🥇","🥈","🥉"]
        for i, (_, r) in enumerate(rec_stats.iterrows()):
            medal = medalhas[i] if i < 3 else ""
            cor = "#fbbf24" if i==0 else "#d1d5db" if i==1 else "#fb923c" if i==2 else "#60a5fa"
            bg = "linear-gradient(90deg,#b45309,#fbbf24)" if i==0 else "linear-gradient(90deg,#374151,#9ca3af)" if i==1 else "linear-gradient(90deg,#7c2d12,#fb923c)" if i==2 else "linear-gradient(90deg,#1e3a5f,#60a5fa)"
            max_a = rec_stats['aprovados'].max() or 1
            pct = (r['aprovados']/max_a)*100
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
                <span style="font-size:1.1rem;width:24px;text-align:center;flex-shrink:0">{medal}</span>
                <div style="width:80px;font-size:0.95rem;font-weight:700;flex-shrink:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{r['recrutador']}</div>
                <div style="flex:1;height:28px;background:#1e293b;border-radius:6px;overflow:hidden">
                    <div style="width:{pct}%;height:100%;background:{bg};border-radius:6px"></div>
                </div>
                <div style="font-size:2rem;font-weight:900;color:{cor};min-width:50px;text-align:right;line-height:1">{int(r['aprovados'])}</div>
            </div>""", unsafe_allow_html=True)

        total_aprov = int(rec_stats['aprovados'].sum())
        st.markdown(f"""
        <div style="padding:10px 16px;background:#1c1005;border-radius:8px;display:flex;justify-content:space-between;align-items:center;border:1px solid #78350f;margin-top:8px">
            <span style="font-size:0.75rem;color:#fde68a;font-weight:600">TOTAL APROVADOS</span>
            <span style="font-size:2rem;font-weight:900;color:#fbbf24">{total_aprov}</span>
        </div>""", unsafe_allow_html=True)

    with col_resto:
        # Encaminhados
        st.markdown('<div style="font-size:0.85rem;font-weight:700;color:#60a5fa;letter-spacing:.06em;margin-bottom:10px">📨 ENCAMINHADOS</div>', unsafe_allow_html=True)
        max_e = rec_stats['enviadas'].max() or 1
        for _, r in rec_stats.iterrows():
            pct = (r['enviadas']/max_e)*100
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:7px">
                <div style="width:72px;font-size:0.8rem;font-weight:600;color:#94a3b8;flex-shrink:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{r['recrutador']}</div>
                <div style="flex:1;height:14px;background:#1e293b;border-radius:3px;overflow:hidden">
                    <div style="width:{pct}%;height:100%;background:#3b82f6;border-radius:3px"></div>
                </div>
                <div style="font-size:1rem;font-weight:800;color:#60a5fa;min-width:32px;text-align:right">{int(r['enviadas'])}</div>
            </div>""", unsafe_allow_html=True)

        st.markdown('<hr style="border-color:#1e293b;margin:12px 0">', unsafe_allow_html=True)

        # Fechadas
        st.markdown('<div style="font-size:0.85rem;font-weight:700;color:#4ade80;letter-spacing:.06em;margin-bottom:10px">✅ VAGAS FECHADAS</div>', unsafe_allow_html=True)
        max_f = rec_stats['fechadas'].max() or 1
        for _, r in rec_stats.iterrows():
            pct = (r['fechadas']/max_f)*100
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:7px">
                <div style="width:72px;font-size:0.8rem;font-weight:600;color:#94a3b8;flex-shrink:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{r['recrutador']}</div>
                <div style="flex:1;height:14px;background:#1e293b;border-radius:3px;overflow:hidden">
                    <div style="width:{pct}%;height:100%;background:#22c55e;border-radius:3px"></div>
                </div>
                <div style="font-size:1rem;font-weight:800;color:#4ade80;min-width:32px;text-align:right">{int(r['fechadas'])}</div>
            </div>""", unsafe_allow_html=True)

# ── BOTTOM BAR ────────────────────────────────────────────────────────────────
ticker = " · ".join([f"⚠ {v['vaga']} ({int(v['dias_aberto'])}d)" for _, v in urgentes.head(6).iterrows()])
st.markdown(f"""
<div style="display:flex;align-items:center;justify-content:space-between;background:#111827;padding:6px 24px;border-top:1px solid #1e293b;margin-top:8px;font-size:0.65rem;color:#475569">
    <span>{ticker}</span>
    <span style="color:#334155">Atualizado: {datetime.now().strftime('%d/%m %H:%M')} · Auto-refresh 5min</span>
</div>""", unsafe_allow_html=True)

# ── AUTO REFRESH ──────────────────────────────────────────────────────────────
time.sleep(0.5)
st.rerun()
