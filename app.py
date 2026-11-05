import streamlit as st
import textwrap
from pathlib import Path
from recommendation.service import recommend
from services.catalog_service import carregar_catalogo_e_embeddings
from services.clip_service import carregar_modelo, extrair_embedding
from ui.recommendation_card import renderizar_card_recomendacao
from ui.input_selector import selecionar_imagem_entrada
from utils.image_utils import pil_to_base64

ROOT_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = ROOT_DIR / 'data' / 'processed'

# Configuração da página Streamlit
st.set_page_config(
    page_title="Outfit IA",
    layout="wide"
)


st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

    /* ── Design Tokens ─────────────────────────────── */
    :root {
        --bg-deep:    #0c0a1a;
        --bg-card:    rgba(22, 18, 48, 0.65);
        --bg-glass:   rgba(255, 255, 255, 0.04);
        --border:     rgba(168, 130, 255, 0.12);
        --border-glow:rgba(168, 130, 255, 0.30);
        --text-primary:   #f0eef8;
        --text-secondary: #9890b8;
        --text-muted:     #6e6592;
        --accent:     #a78bfa;
        --accent-2:   #818cf8;
        --accent-3:   #c084fc;
        --gradient-hero: linear-gradient(135deg, #1e1148 0%, #0f172a 40%, #0c0a1a 100%);
        --gradient-accent: linear-gradient(135deg, #a78bfa, #818cf8, #c084fc);
        --shadow-card: 0 8px 32px rgba(0, 0, 0, 0.35);
        --shadow-glow: 0 0 40px rgba(167, 139, 250, 0.08);
        --radius-lg: 20px;
        --radius-md: 14px;
        --radius-sm: 10px;
    }

    [data-testid="stFileUploader"] button,
    [data-testid="stFileUploader"] input {
        position: relative;
        z-index: 2;
    }

    [data-testid="stFileUploader"] button {
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        width: auto !important;
        min-height: 2.4rem !important;
        margin: 0 !important;
        padding: 0 1rem !important;
        line-height: 1 !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] section > span {
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        width: 100% !important;
    }

    [data-testid="stFileUploader"] section > div {
        width: 100% !important;
        text-align: left !important;
    }

    [data-testid="stFileUploader"] button p {
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        width: auto !important;
        height: auto !important;
        flex: 0 0 auto !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1 !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] button span {
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    [data-testid="stFileUploader"] button svg,
    [data-testid="stFileUploader"] button [data-testid="stIconMaterial"],
    [data-testid="stFileUploader"] button .material-symbols-rounded,
    [data-testid="stFileUploader"] button .material-icons {
        display: none !important;
    }

    /* ── Global ─────────────────────────────────────── */
    *, *::before, *::after {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    .stApp {
        background: var(--bg-deep);
    }

    [data-testid="stHeader"] {
        background: rgba(12, 10, 26, 0.85);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border-bottom: 1px solid var(--border);
    }

    [data-testid="stBaseButton-headerNoPadding"] [data-testid="stIconMaterial"] {
        display: inline-flex !important;
        align-items: center;
        justify-content: center;
        width: 1.25rem;
        height: 1.25rem;
        overflow: hidden;
        font-size: 0 !important;
    }

    [data-testid="stBaseButton-headerNoPadding"] [data-testid="stIconMaterial"]::after {
        color: var(--text-secondary);
        content: "‹";
        font-family: Arial, sans-serif !important;
        font-size: 1.45rem;
        line-height: 1;
    }

    /* ── Sidebar ────────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #14112a 0%, #0e0b20 100%);
        border-right: 1px solid var(--border);
    }

    [data-testid="stSidebar"]::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 120px;
        background: linear-gradient(180deg, rgba(167,139,250,0.08), transparent);
        pointer-events: none;
    }

    [data-testid="stSidebar"] * {
        color: var(--text-primary) !important;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-weight: 800;
        letter-spacing: -0.04em;
        font-size: 1.45rem;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        color: var(--text-secondary) !important;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        margin-top: 0.5rem;
    }

    [data-testid="stSidebar"] hr {
        border-color: var(--border);
        margin: 1.2rem 0;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        transition: border-color 0.2s ease;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div:hover {
        border-color: var(--border-glow) !important;
    }

    [data-testid="stSidebar"] [data-baseweb="radio"] label {
        color: var(--text-secondary) !important;
    }

    [data-testid="stSidebar"] .stCaption p {
        color: var(--text-muted) !important;
    }

    /* ── Hero Section ───────────────────────────────── */
    .hero {
        position: relative;
        overflow: hidden;
        padding: 3.8rem 3.5rem 3.4rem;
        margin: 0.5rem 0 2.2rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        color: white;
        background: var(--gradient-hero);
        box-shadow: var(--shadow-glow), var(--shadow-card);
    }

    .hero::before {
        content: "";
        position: absolute;
        top: -30%;
        right: -10%;
        width: 500px;
        height: 500px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(167,139,250,0.12) 0%, transparent 70%);
        pointer-events: none;
        animation: float-orb 8s ease-in-out infinite alternate;
    }

    .hero::after {
        content: "";
        position: absolute;
        bottom: -40%;
        left: -5%;
        width: 350px;
        height: 350px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(192,132,252,0.08) 0%, transparent 70%);
        pointer-events: none;
        animation: float-orb 10s ease-in-out 2s infinite alternate-reverse;
    }

    @keyframes float-orb {
        0%   { transform: translate(0, 0) scale(1); }
        100% { transform: translate(30px, -20px) scale(1.1); }
    }

    .hero-grid {
        position: absolute;
        inset: 0;
        background-image:
            linear-gradient(rgba(167,139,250,0.04) 1px, transparent 1px),
            linear-gradient(90deg, rgba(167,139,250,0.04) 1px, transparent 1px);
        background-size: 44px 44px;
        pointer-events: none;
        mask-image: radial-gradient(ellipse 60% 60% at 50% 50%, black, transparent);
        -webkit-mask-image: radial-gradient(ellipse 60% 60% at 50% 50%, black, transparent);
    }

    .hero-kicker {
        position: relative;
        z-index: 2;
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0 0 1.2rem;
        padding: 0.4rem 0.9rem;
        border: 1px solid rgba(167,139,250,0.25);
        border-radius: 50px;
        background: rgba(167,139,250,0.08);
        color: var(--accent);
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
    }

    .hero-kicker::before {
        content: "";
        display: inline-block;
        width: 6px; height: 6px;
        border-radius: 50%;
        background: var(--accent);
        box-shadow: 0 0 8px var(--accent);
        animation: pulse-dot 2s ease-in-out infinite;
    }

    @keyframes pulse-dot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50%      { opacity: 0.5; transform: scale(0.8); }
    }

    .hero h1 {
        position: relative;
        z-index: 2;
        margin: 0;
        max-width: 700px;
        font-size: clamp(2.4rem, 5vw, 4.5rem);
        font-weight: 850;
        line-height: 1.0;
        letter-spacing: -0.055em;
        color: #ffffff;
    }

    .hero h1 .gradient-text {
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero p.hero-desc {
        position: relative;
        z-index: 2;
        max-width: 550px;
        margin: 1.4rem 0 0;
        color: var(--text-secondary);
        font-size: 1.05rem;
        line-height: 1.7;
        font-weight: 400;
    }

    .hero-stats {
        position: relative;
        z-index: 2;
        display: flex;
        gap: 2rem;
        margin-top: 2rem;
        padding-top: 1.6rem;
        border-top: 1px solid rgba(167,139,250,0.12);
    }

    .hero-stat {
        display: flex;
        flex-direction: column;
        gap: 0.15rem;
    }

    .hero-stat-value {
        font-size: 1.5rem;
        font-weight: 800;
        letter-spacing: -0.03em;
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero-stat-label {
        font-size: 0.72rem;
        color: var(--text-muted);
        font-weight: 500;
        letter-spacing: 0.02em;
    }

    /* ── Workspace Label ────────────────────────────── */
    .workspace-label {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        margin: 0 0 1.2rem;
        color: var(--text-muted);
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
    }

    .workspace-label::before {
        content: "";
        display: inline-block;
        width: 18px; height: 2px;
        background: var(--gradient-accent);
        border-radius: 2px;
    }

    /* ── Glass Panels ───────────────────────────────── */
    .panel {
        min-height: 100%;
        padding: 1.8rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        background: var(--bg-card);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        box-shadow: var(--shadow-card);
        transition: border-color 0.3s ease;
    }

    .panel:hover {
        border-color: var(--border-glow);
    }

    .panel-title {
        margin: 0 0 0.25rem;
        color: var(--text-primary);
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: -0.025em;
    }

    .panel-subtitle {
        margin: 0 0 1.4rem;
        color: var(--text-secondary);
        font-size: 0.88rem;
        line-height: 1.5;
        font-weight: 400;
    }

    /* ── Recommendation Cards ───────────────────────── */
    .recommendation-card {
        min-height: 100%;
        padding: 1.25rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-md);
        background: rgba(22, 18, 48, 0.5);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
        transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1),
                    box-shadow 250ms cubic-bezier(0.22, 1, 0.36, 1),
                    border-color 250ms ease;
    }

    .recommendation-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.35), var(--shadow-glow);
        border-color: var(--border-glow);
    }

    .recommendation-card h3 {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        margin: 0 0 0.9rem;
        padding: 0.3rem 0.65rem;
        border-radius: 6px;
        font-size: 0.62rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--accent);
        background: rgba(167,139,250,0.1);
        border: 1px solid rgba(167,139,250,0.15);
    }

    .recommendation-card strong {
        color: var(--text-primary);
        display: block;
        min-height: 2.8rem;
        line-height: 1.4;
        font-weight: 600;
        font-size: 0.95rem;
    }

    .recommendation-card .item-meta {
        margin: 0.5rem 0;
        color: var(--text-secondary);
        font-size: 0.82rem;
        font-weight: 400;
    }

    /* ── Metrics Badge ──────────────────────────────── */
    .metric {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        margin: 0.7rem 0 0.9rem;
        padding: 0.4rem 0.75rem;
        border-radius: 50px;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.02em;
        background: rgba(167,139,250,0.1);
        color: var(--accent);
        border: 1px solid rgba(167,139,250,0.18);
    }

    .metric::before {
        content: "";
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: currentColor;
    }

    /* ── File Uploader ──────────────────────────────── */
    [data-testid="stFileUploader"] section {
        position: relative;
        z-index: 1;
        isolation: isolate;
        padding: 14px !important;
        border: 2px dashed rgba(167,139,250,0.25) !important;
        border-radius: var(--radius-md) !important;
        background: rgba(167,139,250,0.03) !important;
        transition: border-color 0.3s ease, background 0.3s ease;
    }

    [data-testid="stFileUploader"] section:hover {
        border-color: rgba(167,139,250,0.45) !important;
        background: rgba(167,139,250,0.06) !important;
    }

    /* ── Images ─────────────────────────────────────── */
    [data-testid="stImage"] img {
        border-radius: var(--radius-md);
        border: 1px solid var(--border);
        transition: transform 0.3s ease;
    }

    [data-testid="stImage"] img:hover {
        transform: scale(1.02);
    }

    /* ── Alert (Success) ────────────────────────────── */
    .stAlert {
        border-radius: var(--radius-sm) !important;
        border: 1px solid rgba(167,139,250,0.18) !important;
        background: rgba(167,139,250,0.06) !important;
    }

    /* ── Links ──────────────────────────────────────── */
    .stMarkdown a {
        color: var(--accent) !important;
        font-weight: 600;
        text-decoration: none;
        transition: color 0.2s ease;
        position: relative;
    }

    .stMarkdown a::after {
        content: "";
        position: absolute;
        bottom: -2px; left: 0;
        width: 0; height: 2px;
        background: var(--gradient-accent);
        border-radius: 2px;
        transition: width 0.3s ease;
    }

    .stMarkdown a:hover::after {
        width: 100%;
    }

    .stMarkdown a:hover {
        color: var(--accent-3) !important;
    }

    /* ── Buttons ────────────────────────────────────── */
    .stButton > button {
        border-radius: var(--radius-sm) !important;
        border: 1px solid var(--accent) !important;
        background: rgba(167,139,250,0.08) !important;
        color: var(--accent) !important;
        font-weight: 650;
        transition: all 250ms cubic-bezier(0.22, 1, 0.36, 1);
    }

    .stButton > button:hover {
        background: rgba(167,139,250,0.18) !important;
        border-color: var(--accent-3) !important;
        box-shadow: 0 0 24px rgba(167,139,250,0.15);
        transform: translateY(-1px);
    }

    /* ── Spinner ────────────────────────────────────── */
    .stSpinner > div {
        border-top-color: var(--accent) !important;
    }

    /* ── Empty State ────────────────────────────────── */
    .empty-state {
        text-align: center;
        padding: 4rem 2rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        background: var(--bg-card);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        box-shadow: var(--shadow-card);
    }

    .empty-state-icon {
        font-size: 3rem;
        margin-bottom: 1.2rem;
        display: block;
        animation: float-icon 3s ease-in-out infinite;
    }

    @keyframes float-icon {
        0%, 100% { transform: translateY(0); }
        50%      { transform: translateY(-8px); }
    }

    .empty-state .panel-title {
        font-size: 1.5rem;
        font-weight: 700;
    }

    .empty-state .panel-subtitle {
        max-width: 380px;
        margin-left: auto;
        margin-right: auto;
    }

    /* ── Scrollbar ──────────────────────────────────── */
    ::-webkit-scrollbar {
        width: 6px; height: 6px;
    }
    ::-webkit-scrollbar-track {
        background: transparent;
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(167,139,250,0.18);
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(167,139,250,0.35);
    }

    /* ── Embedded Images (base64) ─────────────────────── */
    .panel-img, .card-img {
        width: 100%;
        border-radius: var(--radius-md);
        border: 1px solid var(--border);
        object-fit: cover;
        transition: transform 0.3s ease, box-shadow 0.3s ease;
        margin-top: 0.5rem;
    }

    .panel-img:hover, .card-img:hover {
        transform: scale(1.02);
        box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    }

    .card-img {
        border-radius: var(--radius-sm);
        margin: 0.8rem 0;
        aspect-ratio: 3/4;
    }

    /* ── Product Link ──────────────────────────────────── */
    .product-link {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        margin-top: 0.6rem;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        background: rgba(167,139,250,0.08);
        border: 1px solid rgba(167,139,250,0.18);
        color: var(--accent) !important;
        font-size: 0.78rem;
        font-weight: 600;
        text-decoration: none !important;
        transition: all 0.25s ease;
    }

    .product-link:hover {
        background: rgba(167,139,250,0.18);
        border-color: var(--accent);
        transform: translateX(3px);
        color: var(--accent-3) !important;
    }

    /* ── Status Badge ──────────────────────────────────── */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        padding: 0.45rem 0.9rem;
        border-radius: 50px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-bottom: 1rem;
        background: rgba(74,222,128,0.08);
        border: 1px solid rgba(74,222,128,0.2);
        color: #4ade80;
    }

    .status-badge::before {
        content: "";
        width: 7px; height: 7px;
        border-radius: 50%;
        background: #4ade80;
        box-shadow: 0 0 6px #4ade80;
    }

    footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<section class="hero">
    <div class="hero-grid"></div>
    <span class="hero-kicker">Outfit IA · Curadoria visual inteligente</span>
    <h1>Vista sua melhor<br><span class="gradient-text">versão.</span></h1>
    <p class="hero-desc">Descubra combinações precisas a partir de uma única peça. Uma experiência de curadoria visual potenciada por inteligência artificial, feita para o seu estilo.</p>
    <div class="hero-stats">
        <div class="hero-stat">
            <span class="hero-stat-value">CLIP</span>
            <span class="hero-stat-label">Modelo de visão</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Real-time</span>
            <span class="hero-stat-label">Recomendações instantâneas</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Vetorial</span>
            <span class="hero-stat-label">Busca semântica</span>
        </div>
    </div>
</section>
""", unsafe_allow_html=True)

model, processor, device = carregar_modelo()
df_catalogo, embeddings_catalogo = carregar_catalogo_e_embeddings(PROCESSED_DIR)

# --- PAINEL LATERAL (Filtros e Entrada) ---
imagem_entrada, _, genero_selecionado, max_recommendations = (
    selecionar_imagem_entrada(
        df_catalogo
    )
)

# --- ÁREA PRINCIPAL DA APLICAÇÃO ---
if imagem_entrada is not None:
    st.markdown('<p class="workspace-label">Sua seleção</p>', unsafe_allow_html=True)
    col_input, col_recom = st.columns([1, 2])

    # ── Painel da peça de entrada (bloco HTML único) ──
    with col_input:
        b64_input = pil_to_base64(imagem_entrada, max_width=500)
        st.markdown(textwrap.dedent(f'''
            <div class="panel">
                <p class="panel-title">Sua peça</p>
                <p class="panel-subtitle">Imagem usada como referência</p>
                <img src="{b64_input}" class="panel-img" alt="Peça selecionada" />
            </div>
        '''), unsafe_allow_html=True)

    # ── Painel de recomendações ──
    with col_recom:
        with st.spinner("Calculando similaridade vetorial e compondo o look..."):
            resultado = recommend(
                query_embedding=extrair_embedding(
                    imagem_entrada,
                    model,
                    processor,
                    device,
                ),
                catalog=df_catalogo,
                catalog_embeddings=embeddings_catalogo,
                gender=genero_selecionado,
                max_recommendations_per_category=max_recommendations,
            )

            st.markdown(
                f'<div class="panel">'
                f'<p class="panel-title">Look recomendado</p>'
                f'<p class="panel-subtitle">Combinações selecionadas para você</p>'
                f'<span class="status-badge">Categoria: {resultado.detected_category}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if resultado.recommendations:
                categorias = []
                
                for recomendation in resultado.recommendations:
                    if recomendation.category not in categorias:
                        categorias.append(recomendation.category)
                     
                colunas_categorias = st.columns(len(categorias))
                
                for coluna, categoria in zip(colunas_categorias, categorias):
                    recommendations_categoria = [
                        recomendation
                        for recomendation in resultado.recommendations
                        if recomendation.category == categoria
                    ]
                    with coluna:
                        st.markdown(f"### {categoria}")
                        for recomendation in recommendations_categoria:
                            st.markdown(
                                renderizar_card_recomendacao(recomendation),
                                unsafe_allow_html=True,
                            )   
            else:
                st.info("Não encontramos peças complementares no catálogo.")
else:
    st.markdown("""
    <div class="empty-state">
        <p class="panel-title">Pronto para encontrar seu look?</p>
        <p class="panel-subtitle">Escolha uma opção na barra lateral para começar a explorar combinações inteligentes.</p>
    </div>
    """, unsafe_allow_html=True)