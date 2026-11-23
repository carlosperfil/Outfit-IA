import streamlit as st
import pandas as pd
import numpy as np
import torch
import requests
import io
import base64
import hmac
import sqlite3
import textwrap
import unicodedata
import time
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image
from rembg import new_session, remove
try:
    from supabase import Client, create_client
    TEM_SUPABASE_LIB = True
except ImportError:
    Client = None
    create_client = None
    TEM_SUPABASE_LIB = False
from transformers import CLIPProcessor, CLIPModel

ROOT_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = ROOT_DIR / 'data' / 'processed'
FEEDBACK_DB = ROOT_DIR / 'data' / 'feedback.db'

# Configuração da página Streamlit
st.set_page_config(
    page_title="Outfit IA",
    layout="wide"
)


# ── Helpers de imagem ───────────────────────────────────
def pil_to_base64(img, max_width=480):
    """Converte PIL Image para data URI base64 (JPEG), redimensionando para performance."""
    img_copy = img.copy()
    ratio = max_width / img_copy.width
    new_size = (max_width, int(img_copy.height * ratio))
    img_copy = img_copy.resize(new_size, Image.LANCZOS)
    buf = io.BytesIO()
    img_copy.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64}"


def recortar_peca(img, categoria=None):
    """Recorta a região da peça escolhida para ser usada pelo CLIP."""
    w, h = img.size

    if categoria == 'Parte de Cima':
        top, bottom = 0, int(h * 0.55)
    elif categoria == 'Parte de Baixo':
        top, bottom = int(h * 0.45), h
    else:
        return img

    return img.crop((0, top, w, bottom))


@st.cache_resource
def carregar_segmentador():
    return new_session("u2net")


def recortar_peca_inteligente(img, categoria=None):
    """Remove o fundo e recorta a peça antes da análise do CLIP."""
    try:
        imagem_sem_fundo = remove(img, session=carregar_segmentador())
        caixa = imagem_sem_fundo.getbbox()
        if caixa is None:
            raise ValueError("não foi possível identificar a área da peça")
        imagem_recortada = imagem_sem_fundo.crop(caixa).convert("RGB")
        return recortar_peca(imagem_recortada, categoria)
    except (OSError, RuntimeError, ValueError) as exc:
        st.warning(
            f"Não foi possível aplicar o recorte inteligente ({exc}). "
            "A análise continuará com o recorte padrão."
        )
        return recortar_peca(img, categoria)


PALETAS_ESTILO = {
    "Combinação Segura": {
        "padrao": ["branco", "cinza", "off white", "preto"],
        "azul": ["branco", "cinza", "off white", "bege claro"],
    },
    "Combinação Ousada": {
        "padrao": ["bege", "marrom", "laranja", "verde militar", "vinho"],
        "azul": ["bege", "marrom", "laranja", "verde militar", "vinho"],
    },
}


def normalizar_cor(cor):
    """Normaliza nomes de cores para comparação com os dados do catálogo."""
    texto = unicodedata.normalize("NFKD", str(cor))
    return "".join(char for char in texto if not unicodedata.combining(char)).lower()


def cores_compativeis(cor_referencia, estilo):
    """Retorna termos de cor do catálogo compatíveis com o estilo escolhido."""
    cor_normalizada = normalizar_cor(cor_referencia)
    paleta = PALETAS_ESTILO[estilo]
    return paleta["azul"] if "azul" in cor_normalizada else paleta["padrao"]


def filtrar_por_paleta(df, cores):
    """Filtra produtos cuja cor contém um dos termos da paleta."""
    cores_normalizadas = df["color"].map(normalizar_cor)
    return df[cores_normalizadas.apply(
        lambda cor: any(termo in cor for termo in cores)
    )]


def normalizar_scores(serie):
    """Normaliza scores de uma categoria para o intervalo entre 0 e 1."""
    minimo = serie.min()
    maximo = serie.max()
    if maximo == minimo:
        return pd.Series(1.0, index=serie.index)
    return (serie - minimo) / (maximo - minimo)


def score_cor(cor_produto, cores_alvo):
    """Pontua a presença da cor do produto na paleta escolhida."""
    cor_normalizada = normalizar_cor(cor_produto)
    return float(any(normalizar_cor(termo) in cor_normalizada for termo in cores_alvo))


def score_estilo(cor_produto, estilo):
    """Pontua cores neutras para combinações seguras e contrastantes para ousadas."""
    cor_normalizada = normalizar_cor(cor_produto)
    neutras = ("preto", "branco", "cinza", "bege", "off white", "marrom")
    contrastantes = ("laranja", "vinho", "verde", "azul", "vermelho", "roxo")
    if estilo == "Combinação Segura":
        termos = neutras
        return 1.0 if any(termo in cor_normalizada for termo in termos) else 0.4
    else:
        # Combinação Ousada: não penalizar tanto — peso neutro para todas as cores
        # O teste A/B mostrou que a lógica de contrastantes estava piorando a percepção
        return 0.8


def selecionar_item_diverso(df_cat, cores_alvo, estilo, cores_usadas, modo="completo"):
    """Combina CLIP, cor e estilo e evita repetir cores já escolhidas."""
    candidatos = df_cat.copy()
    candidatos["score_visual"] = normalizar_scores(candidatos["score"])

    if modo == "baseline":
        # Teste A/B: apenas similaridade visual do CLIP (cosseno puro),
        # sem regras de cor, estilo ou penalidade de diversidade.
        candidatos["score_diversidade"] = candidatos["score_visual"]
        return candidatos.sort_values("score_diversidade", ascending=False).head(5)

    candidatos["score_cor"] = candidatos["color"].apply(
        lambda cor: score_cor(cor, cores_alvo)
    )
    candidatos["score_estilo"] = candidatos["color"].apply(
        lambda cor: score_estilo(cor, estilo)
    )
    candidatos["score_final"] = (
        candidatos["score_visual"] * 0.60
        + candidatos["score_cor"] * 0.25
        + candidatos["score_estilo"] * 0.15
    )
    candidatos["score_diversidade"] = candidatos.apply(
        lambda row: row["score_final"] - (
            0.12 if normalizar_cor(row["color"]) in cores_usadas else 0
        ),
        axis=1,
    ).clip(lower=0.0)
    return candidatos.sort_values("score_diversidade", ascending=False).head(5)


def preparar_banco_feedback():
    """Cria a tabela de avaliações caso ainda não exista."""
    FEEDBACK_DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(FEEDBACK_DB) as conexao:
        conexao.execute(
            """
            CREATE TABLE IF NOT EXISTS avaliacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em TEXT NOT NULL,
                nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
                comentario TEXT,
                estilo TEXT,
                categoria TEXT,
                compatibilidade_media REAL,
                tempo_clip REAL,
                tempo_texto REAL,
                tempo_fusao REAL,
                tempo_similaridade REAL,
                tempo_total REAL
            )
            """
        )
        # Adicionar colunas novas se não existirem (para tabelas antigas)
        cursor = conexao.execute("PRAGMA table_info(avaliacoes)")
        colunas_existentes = {row[1] for row in cursor.fetchall()}
        for coluna in ['tempo_clip', 'tempo_texto', 'tempo_fusao', 'tempo_similaridade', 'tempo_total']:
            if coluna not in colunas_existentes:
                conexao.execute(f"ALTER TABLE avaliacoes ADD COLUMN {coluna} REAL")


# ── Banco de Dados (Supabase primário + SQLite secundário) ──
def _salvar_sqlite(dados):
    """Grava a avaliação no banco SQLite local secundário."""
    preparar_banco_feedback()
    with sqlite3.connect(FEEDBACK_DB) as conexao:
        conexao.execute(
            """
            INSERT INTO avaliacoes
                (criado_em, nota, comentario, estilo, categoria, compatibilidade_media,
                 tempo_clip, tempo_texto, tempo_fusao, tempo_similaridade, tempo_total)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dados["criado_em"],
                dados["nota"],
                dados["comentario"],
                dados["estilo"],
                dados["categoria"],
                dados["compatibilidade_media"],
                dados.get("tempo_clip"),
                dados.get("tempo_texto"),
                dados.get("tempo_fusao"),
                dados.get("tempo_similaridade"),
                dados.get("tempo_total"),
            ),
        )


@st.cache_resource
def cliente_supabase():
    """Cria e retorna o cliente Supabase se a biblioteca estiver instalada e as credenciais forem válidas."""
    if not TEM_SUPABASE_LIB or create_client is None:
        return None

    supabase_url = str(st.secrets.get("SUPABASE_URL", "")).strip().rstrip("/")
    if supabase_url.endswith("/rest/v1"):
        supabase_url = supabase_url[:-8].rstrip("/")
    supabase_key = str(st.secrets.get("SUPABASE_KEY", "")).strip()
    placeholders = {
        "",
        "https://seu-projeto.supabase.co",
        "https://SEU_PROJETO.supabase.co",
        "sua-chave-anon",
        "sua-chave-anon-aqui",
        "SUA_CHAVE_ANON_AQUI",
    }
    if not supabase_url or not supabase_key or supabase_url in placeholders or supabase_key in placeholders:
        return None
    try:
        return create_client(supabase_url, supabase_key)
    except Exception:
        return None


def usar_supabase():
    return cliente_supabase() is not None


def registrar_avaliacao(nota, comentario, estilo, categoria, compatibilidade_media,
                       tempo_clip=None, tempo_texto=None, tempo_fusao=None,
                       tempo_similaridade=None, tempo_total=None):
    """
    Persiste uma avaliação do look.
    Usa o Supabase como banco primário e faz fallback automático para SQLite se houver falha.
    Retorna uma tupla: (origem, aviso) onde origem é 'supabase', 'sqlite_fallback' ou 'sqlite'.
    """
    dados = {
        "criado_em": datetime.now(timezone.utc).isoformat(),
        "nota": int(nota),
        "comentario": comentario.strip() if comentario and comentario.strip() else None,
        "estilo": estilo,
        "categoria": categoria,
        "compatibilidade_media": float(compatibilidade_media) if compatibilidade_media is not None else None,
        "modo": modo if modo else None,
        "tempo_clip": float(tempo_clip) if tempo_clip is not None else None,
        "tempo_texto": float(tempo_texto) if tempo_texto is not None else None,
        "tempo_fusao": float(tempo_fusao) if tempo_fusao is not None else None,
        "tempo_similaridade": float(tempo_similaridade) if tempo_similaridade is not None else None,
        "tempo_total": float(tempo_total) if tempo_total is not None else None,
    }

    cliente = cliente_supabase()
    if cliente is not None:
        try:
            cliente.table("avaliacoes").insert(dados).execute()
            return "supabase", None
        except Exception as exc:
            # Fallback seguro para o banco local SQLite
            _salvar_sqlite(dados)
            return (
                "sqlite_fallback",
                f"Não foi possível salvar no Supabase ({exc}). A avaliação foi salva localmente no SQLite secundário.",
            )

    _salvar_sqlite(dados)
    return "sqlite", None


def resumo_avaliacoes():
    """Retorna (quantidade, media, fonte_dados) das avaliações cadastradas."""
    cliente = cliente_supabase()
    if cliente is not None:
        try:
            resposta = cliente.table("avaliacoes").select("nota").execute()
            if resposta.data is not None:
                notas = [item["nota"] for item in resposta.data if item.get("nota") is not None]
                total = len(notas)
                media = (sum(notas) / total) if total > 0 else None
                return total, media, "Supabase (Nuvem)"
        except Exception:
            pass

    preparar_banco_feedback()
    with sqlite3.connect(FEEDBACK_DB) as conexao:
        total, media = conexao.execute(
            "SELECT COUNT(*), AVG(nota) FROM avaliacoes"
        ).fetchone()
        return total, media, "SQLite (Local)"


def carregar_avaliacoes():
    """Carrega as avaliações para o painel administrativo, indicando a fonte de dados."""
    cliente = cliente_supabase()
    if cliente is not None:
        try:
            resposta = (
                cliente.table("avaliacoes")
                .select(
                    "criado_em, nota, comentario, estilo, categoria, "
                    "compatibilidade_media, modo, tempo_clip, tempo_texto, tempo_fusao, "
                    "tempo_similaridade, tempo_total"
                )
                .order("criado_em", desc=True)
                .execute()
            )
            if resposta.data is not None:
                return pd.DataFrame(resposta.data), "Supabase (Nuvem)"
        except Exception:
            pass

    preparar_banco_feedback()
    with sqlite3.connect(FEEDBACK_DB) as conexao:
        df = pd.read_sql_query(
            """
            SELECT criado_em, nota, comentario, estilo, categoria,
                   compatibilidade_media, modo, tempo_clip, tempo_texto, tempo_fusao,
                   tempo_similaridade, tempo_total
            FROM avaliacoes
            ORDER BY criado_em DESC
            """,
            conexao,
        )
        return df, "SQLite (Local)"


def autenticar_admin(senha):
    """Valida a senha administrativa configurada nos secrets do Streamlit."""
    senha_configurada = st.secrets.get("ADMIN_PASSWORD", "")
    return bool(senha_configurada) and hmac.compare_digest(
        str(senha),
        str(senha_configurada),
    )

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

    /* ── Design Tokens ─────────────────────────────── */
    :root {
        --bg-deep:    #f5f1eb;
        --bg-card:    rgba(255, 255, 255, 0.88);
        --bg-glass:   rgba(255, 255, 255, 0.72);
        --border:     rgba(117, 111, 105, 0.2);
        --border-glow:rgba(184, 107, 75, 0.45);
        --text-primary:   #242222;
        --text-secondary: #756f69;
        --text-muted:     #756f69;
        --accent:     #b86b4b;
        --accent-2:   #8a9275;
        --accent-3:   #9b5539;
        --gradient-hero: linear-gradient(135deg, #fffaf5 0%, #f5f1eb 52%, #e8eee1 100%);
        --gradient-accent: linear-gradient(135deg, #b86b4b, #9b5539, #8a9275);
        --shadow-card: 0 8px 32px rgba(36, 34, 34, 0.12);
        --shadow-glow: 0 0 40px rgba(184, 107, 75, 0.12);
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
        position: absolute !important;
        inset: 0 !important;
        width: 100% !important;
        height: 100% !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        opacity: 0 !important;
        cursor: pointer !important;
    }

    [data-testid="stFileUploader"] section > label {
        display: block !important;
        min-height: 0 !important;
        margin: 0 0 0.55rem !important;
        color: var(--text-primary) !important;
        font-size: 0.78rem !important;
        font-weight: 600 !important;
    }

    [data-testid="stFileUploader"] section > span {
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        width: 100% !important;
    }

    [data-testid="stFileUploader"] section > div {
        width: 100% !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] section > div > div {
        position: relative !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 0.35rem !important;
        min-height: 6rem !important;
        width: 100% !important;
        margin: 0 auto !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] section > div > div::before {
        content: "↑";
        color: var(--accent);
        font-size: 1.35rem;
        font-weight: 400;
        line-height: 1;
    }

    [data-testid="stFileUploader"] section > div > div::after {
        content: "Escolher uma imagem\A JPG ou PNG, até 200 MB";
        white-space: pre;
        color: var(--text-primary);
        font-size: 0.75rem;
        font-weight: 500;
        line-height: 1.7;
    }

    [data-testid="stFileUploader"] section > div > div > span,
    [data-testid="stFileUploader"] section > div > div > small {
        display: none !important;
    }

    [data-testid="stFileUploader"] button p {
        display: none !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    [data-testid="stFileUploader"] button span {
        display: none !important;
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

    [data-testid="stIconMaterial"],
    .material-symbols-rounded,
    .material-icons {
        font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
    }

    .stApp {
        background: var(--bg-deep);
    }

    [data-testid="stHeader"] {
        background: rgba(245, 241, 235, 0.9);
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
        background: linear-gradient(180deg, #fffaf5 0%, #f5f1eb 100%);
        border-right: 1px solid var(--border);
    }

    [data-testid="stSidebar"] > div:first-child {
        margin: 0.75rem;
        padding: 1.15rem;
        border: 1px solid rgba(138,146,117,0.28);
        border-radius: var(--radius-lg);
        background: #f5f1eb;
        box-shadow: 0 8px 24px rgba(36,34,34,0.08);
    }

    [data-testid="stSidebar"]::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 120px;
        background: linear-gradient(180deg, rgba(184,107,75,0.1), transparent);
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

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        letter-spacing: 0.16em;
    }

    [data-testid="stSidebar"] hr {
        border-color: var(--border);
        margin: 1.2rem 0;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: rgba(255,255,255,0.78) !important;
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

    /* ── Espaçamento e estilo da Área Administrativa na base da Sidebar ── */
    .sidebar-admin-spacer {
        margin-top: clamp(3.5rem, 18vh, 9rem);
        border-top: 1px solid var(--border);
        margin-bottom: 0.85rem;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] {
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        background: rgba(255, 255, 255, 0.45) !important;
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
        background: radial-gradient(circle, rgba(184,107,75,0.14) 0%, transparent 70%);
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
        background: radial-gradient(circle, rgba(138,146,117,0.12) 0%, transparent 70%);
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
            linear-gradient(rgba(184,107,75,0.08) 1px, transparent 1px),
            linear-gradient(90deg, rgba(184,107,75,0.08) 1px, transparent 1px);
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
        border: 1px solid rgba(184,107,75,0.3);
        border-radius: 50px;
        background: rgba(184,107,75,0.1);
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
        color: var(--text-primary);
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
        border-top: 1px solid rgba(184,107,75,0.18);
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
        margin: 0 0.4rem 1rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-md);
        background: rgba(255, 255, 255, 0.72);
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

    .recommendation-panel {
        margin-bottom: 1.25rem;
    }

    .input-panel {
        margin-bottom: 1.25rem;
    }

    .feedback-panel {
        margin-bottom: 1.25rem;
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
        background: rgba(184,107,75,0.1);
        border: 1px solid rgba(184,107,75,0.18);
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
        background: rgba(184,107,75,0.1);
        color: var(--accent);
        border: 1px solid rgba(184,107,75,0.22);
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
        border: 2px dashed rgba(184,107,75,0.3) !important;
        border-radius: var(--radius-md) !important;
        background: rgba(184,107,75,0.04) !important;
        transition: border-color 0.3s ease, background 0.3s ease;
    }

    [data-testid="stFileUploader"] section:hover {
        border-color: rgba(184,107,75,0.55) !important;
        background: rgba(184,107,75,0.08) !important;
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
        border: 1px solid rgba(184,107,75,0.22) !important;
        background: rgba(184,107,75,0.08) !important;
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
        background: rgba(184,107,75,0.1) !important;
        color: var(--accent) !important;
        font-weight: 650;
        transition: all 250ms cubic-bezier(0.22, 1, 0.36, 1);
    }

    .stButton > button:hover {
        background: rgba(184,107,75,0.2) !important;
        border-color: var(--accent-3) !important;
        box-shadow: 0 0 24px rgba(184,107,75,0.18);
        transform: translateY(-1px);
    }

    [data-testid="stForm"] [data-testid="stFormSubmitButton"] > button {
        border: 1px solid var(--accent) !important;
        border-radius: var(--radius-sm) !important;
        background: var(--accent) !important;
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    [data-testid="stForm"] [data-testid="stFormSubmitButton"] > button:hover {
        border-color: var(--accent-3) !important;
        background: var(--accent-3) !important;
        color: #ffffff !important;
    }

    [data-testid="stForm"] [data-testid="stRadio"] label {
        color: var(--accent) !important;
        font-size: 1.8rem !important;
    }

    [data-testid="stForm"] [data-testid="stRadio"] label > div:first-child {
        display: none !important;
    }

    [data-testid="InputInstructions"] {
        display: none !important;
    }

    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        border-color: var(--accent) !important;
        background: var(--accent) !important;
        color: #ffffff !important;
        font-weight: 700;
    }

    [data-testid="stSidebar"] .stButton > button:hover {
        background: var(--accent-3) !important;
        border-color: var(--accent-3) !important;
        color: #ffffff !important;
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
        background: rgba(184,107,75,0.2);
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(184,107,75,0.4);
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

    .panel-img {
        height: auto;
        object-fit: contain;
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
        background: rgba(184,107,75,0.1);
        border: 1px solid rgba(184,107,75,0.22);
        color: var(--accent) !important;
        font-size: 0.78rem;
        font-weight: 600;
        text-decoration: none !important;
        transition: all 0.25s ease;
    }

    .product-link:hover {
        background: rgba(184,107,75,0.2);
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
        background: rgba(138,146,117,0.12);
        border: 1px solid rgba(138,146,117,0.3);
        color: #68704f;
    }

    .status-badge::before {
        content: "";
        width: 7px; height: 7px;
        border-radius: 50%;
        background: #8a9275;
        box-shadow: 0 0 6px rgba(138,146,117,0.65);
    }

    .badge-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.55rem;
        margin-bottom: 1rem;
    }

    .badge-row .status-badge {
        margin: 0;
    }

    /* ── Mobile-only layout ─────────────────────────── */
    @media (max-width: 768px) {
        [data-testid="stHeader"] [data-testid="stIconMaterial"] {
            font-family: Arial, sans-serif !important;
            font-size: 0 !important;
        }

        [data-testid="stHeader"] [data-testid="stIconMaterial"]::after {
            content: "☰";
            color: var(--text-secondary);
            font-family: Arial, sans-serif !important;
            font-size: 1.25rem;
            line-height: 1;
        }

        [data-testid="stMainBlockContainer"] .block-container,
        .block-container {
            width: 100%;
            max-width: 100%;
            padding: 1rem 0.85rem 2rem;
        }

        .hero {
            padding: 2rem 1.25rem 1.75rem;
            margin: 0 0 1.25rem;
            border-radius: var(--radius-md);
        }

        .hero h1 {
            font-size: clamp(2.1rem, 11vw, 3.2rem);
        }

        .hero p.hero-desc {
            margin-top: 1rem;
            font-size: 0.92rem;
            line-height: 1.55;
        }

        .hero-stats {
            flex-wrap: wrap;
            gap: 1rem 1.5rem;
            margin-top: 1.4rem;
            padding-top: 1.1rem;
        }

        .hero-stat-value {
            font-size: 1.15rem;
        }

        .hero-stat-label {
            font-size: 0.66rem;
        }

        .panel {
            padding: 1.15rem;
            border-radius: var(--radius-md);
        }

        .panel-title {
            font-size: 1.15rem;
        }

        .panel-subtitle {
            margin-bottom: 1rem;
            font-size: 0.82rem;
        }

        .recommendation-card {
            min-height: 0;
            height: auto;
            padding: 1rem;
            margin: 0 0 1rem;
            overflow: hidden;
        }

        .recommendation-card .card-img {
            display: block;
            width: 100%;
            max-height: 22rem;
            object-fit: contain;
        }

        [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch !important;
            gap: 1rem !important;
        }

        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            width: 100% !important;
            min-width: 100% !important;
            flex: 1 1 100% !important;
            padding: 0 !important;
        }

        .status-badge {
            max-width: 100%;
            margin-right: 0.35rem;
            padding: 0.4rem 0.7rem;
            font-size: 0.68rem;
            white-space: normal;
        }

        [data-testid="stSidebar"] {
            width: min(94vw, 30rem);
        }

        [data-testid="stSidebar"] [data-testid="stFileUploader"] section {
            padding: 0.8rem;
        }
    }

    @media (max-width: 480px) {
        .hero-kicker {
            max-width: 100%;
            font-size: 0.58rem;
            letter-spacing: 0.1em;
        }

        .workspace-label {
            margin-bottom: 0.8rem;
        }

        .panel-img {
            max-height: 20rem;
            object-fit: contain;
        }

        .product-link {
            width: 100%;
            justify-content: center;
        }
    }

    footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<section class="hero">
    <div class="hero-grid"></div>
    <span class="hero-kicker">Outfit IA · Curadoria visual inteligente</span>
    <h1>Vista sua melhor<br><span class="gradient-text">versão.</span></h1>
    <p class="hero-desc">Descubra combinações precisas a partir de uma única peça. Uma experiência de curadoria visual potencializada por inteligência artificial, feita para o seu estilo.</p>
    <div class="hero-stats">
        <div class="hero-stat">
            <span class="hero-stat-value">CLIP</span>
            <span class="hero-stat-label">Modelo de visão</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Tempo real</span>
            <span class="hero-stat-label">Recomendações instantâneas</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Vetorial</span>
            <span class="hero-stat-label">Busca semântica</span>
        </div>
    </div>
</section>
""", unsafe_allow_html=True)

# 1. Carregar Modelo CLIP e Dados (Com Cache para alta performance)
@st.cache_resource
def carregar_modelo():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_id = "openai/clip-vit-base-patch32"
    model = CLIPModel.from_pretrained(model_id).to(device)
    processor = CLIPProcessor.from_pretrained(model_id)
    return model, processor, device

@st.cache_data
def carregar_catalogo_e_embeddings(csv_mtime, npy_mtime):
    df = pd.read_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
    embeddings = np.load(PROCESSED_DIR / 'embeddings_catalogo.npy')
    return df, embeddings

try:
    model, processor, device = carregar_modelo()
    _csv_path = PROCESSED_DIR / 'catalogo_renner_consolidado.csv'
    _npy_path = PROCESSED_DIR / 'embeddings_catalogo.npy'
    arquivos_ausentes = [str(p) for p in (_csv_path, _npy_path) if not p.exists()]
    if arquivos_ausentes:
        raise FileNotFoundError("Arquivos processados ausentes: " + ", ".join(arquivos_ausentes))
    df_catalogo, embeddings_catalogo = carregar_catalogo_e_embeddings(
        _csv_path.stat().st_mtime,
        _npy_path.stat().st_mtime,
    )
    if (
        embeddings_catalogo.ndim != 2
        or embeddings_catalogo.shape[1] != 512
        or len(df_catalogo) != embeddings_catalogo.shape[0]
    ):
        raise ValueError(
            "Catálogo e embeddings fora de sincronia: "
            f"{len(df_catalogo)} produtos vs {embeddings_catalogo.shape}"
        )
except Exception as exc:
    st.error("Não foi possível inicializar o Outfit IA.")
    st.markdown(
        "Verifique se os dados processados existem e se o modelo CLIP pôde ser carregado. "
        "Para gerar os dados, rode `python src/02_vetorizar_catalogo.py` a partir da raiz do projeto."
    )
    with st.expander("Detalhes do erro"):
        st.code(str(exc))
    st.stop()

def extrair_embedding(imagem_pil):
    inputs = processor(images=imagem_pil, return_tensors="pt").to(device)
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


PROMPTS_ESTILO = {
    "Combinação Segura": "classic minimalist timeless clothing piece in clean neutral colors like white, black, gray, beige or navy, elegant subtle aesthetic",
    "Combinação Ousada": "modern fashion contrast clothing piece with stylish distinctive colors and textures, bold trendy aesthetic",
}


@st.cache_data
def extrair_embedding_texto(texto):
    """Gera o embedding textual normalizado (L2) usando o text encoder do CLIP."""
    inputs = processor(text=[texto], return_tensors="pt", padding=True).to(device)
    with torch.no_grad():
        features = model.get_text_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


def fundir_embeddings(vetor_img, vetor_txt, peso_img=0.75):
    """
    Combina os embeddings de imagem e texto no mesmo espaço latente (Composed Image Retrieval),
    re-normalizando L2 o vetor resultante.
    """
    vetor_fuso = (peso_img * vetor_img) + ((1.0 - peso_img) * vetor_txt)
    norma = np.linalg.norm(vetor_fuso)
    if norma > 0:
        vetor_fuso = vetor_fuso / norma
    return vetor_fuso

@st.cache_resource
def descarregar_imagem_url(url):
    try:
        res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
        if res.status_code == 200:
            return Image.open(io.BytesIO(res.content)).convert('RGB')
    except Exception:
        pass
    return None

# --- PAINEL LATERAL (Filtros e Entrada) ---
st.sidebar.markdown("### CONFIGURAÇÃO")
genero_selecionado = st.sidebar.selectbox("Coleção", ["Masculino", "Feminino"])

opcao_entrada = st.sidebar.radio(
    "Fonte da peça",
    ["Adicionar foto", "Exemplo do Catálogo"],
)

imagem_entrada = None
categoria_entrada = None
imagem_processada = None
estilo_combinacao = None

if opcao_entrada == "Adicionar foto":
    foto_camera = st.sidebar.file_uploader(
        "Envie uma foto",
        type=["jpg", "png", "jpeg"],
    )
    if foto_camera is not None:
        imagem_entrada = Image.open(foto_camera).convert("RGB")

if opcao_entrada == "Exemplo do Catálogo":
    # Sorteia/Seleciona um item de exemplo do catálogo
    items_genero = df_catalogo[df_catalogo['genero'] == genero_selecionado]
    item_escolhido_nome = st.sidebar.selectbox("Selecione um produto de teste:", items_genero['title'].unique())
    item_row = items_genero[items_genero['title'] == item_escolhido_nome].iloc[0]
    categoria_entrada = item_row['categoria_macro']

    st.sidebar.write(f"**Categoria:** {categoria_entrada}")
    img_raw = descarregar_imagem_url(item_row['image'])
    if img_raw:
        imagem_entrada = img_raw
        imagem_processada = imagem_entrada

if imagem_entrada is not None:
    if opcao_entrada == "Adicionar foto":
        categoria_entrada = st.sidebar.radio(
            "Qual peça você deseja combinar?",
            ["Parte de Cima", "Parte de Baixo"],
            key="peca_foco",
        )
        imagem_processada = recortar_peca_inteligente(imagem_entrada, categoria_entrada)
    else:
        imagem_processada = imagem_entrada

    estilo_combinacao = st.sidebar.radio(
        "Qual combinação você prefere?",
        ["Combinação Segura", "Combinação Ousada"],
        key="estilo_combinacao",
    )

# Seletor temporário para teste A/B (PoC) — remover após a validação
modo_teste = st.sidebar.selectbox(
    "Modo de teste",
    ["Atual (completo)", "Baseline (só CLIP)"],
    key="modo_teste",
)
modo = "baseline" if modo_teste.startswith("Baseline") else "completo"

entrada_assinatura = (
    opcao_entrada,
    genero_selecionado,
    locals().get("item_escolhido_nome", None),
    getattr(locals().get("foto_camera"), "name", None),
    getattr(locals().get("foto_camera"), "size", None),
    categoria_entrada,
    estilo_combinacao,
    locals().get("modo", "completo"),
)
if st.session_state.get("entrada_assinatura") != entrada_assinatura:
    st.session_state["entrada_assinatura"] = entrada_assinatura
    st.session_state["gerar_combinacoes"] = False
    st.session_state["avaliacao_enviada"] = False

if st.sidebar.button("Gerar combinações", use_container_width=True):
    st.session_state["gerar_combinacoes"] = True
    st.session_state["avaliacao_enviada"] = False

# Espaço e separador para posicionar a Área Administrativa na base da barra lateral
st.sidebar.markdown('<div class="sidebar-admin-spacer"></div>', unsafe_allow_html=True)

with st.sidebar.expander("Área administrativa"):
    with st.form("formulario_admin"):
        senha_admin = st.text_input("Senha", type="password", key="senha_admin")
        acessar_avaliacoes = st.form_submit_button("Acessar avaliações")

    if acessar_avaliacoes:
        if autenticar_admin(senha_admin):
            st.session_state["admin_autenticado"] = True
        else:
            st.session_state["admin_autenticado"] = False
            st.error("Senha administrativa inválida.")

    if st.session_state.get("admin_autenticado"):
        if st.button("Sair da área administrativa", key="admin_logout"):
            st.session_state["admin_autenticado"] = False
            st.rerun()

deve_exibir_resultado = (
    imagem_entrada is not None
    and st.session_state.get("gerar_combinacoes", False)
)

# --- ÁREA PRINCIPAL DA APLICAÇÃO ---
if deve_exibir_resultado:
    st.markdown('<p class="workspace-label">Sua seleção</p>', unsafe_allow_html=True)
    col_input, col_recom = st.columns([1, 2])

    # ── Painel da peça de entrada (bloco HTML único) ──
    with col_input:
        b64_input = pil_to_base64(imagem_processada, max_width=500)
        st.markdown(textwrap.dedent(f'''
            <div class="panel input-panel">
                <p class="panel-title">Sua peça</p>
                <p class="panel-subtitle">Imagem usada como referência</p>
                <img src="{b64_input}" class="panel-img" alt="Peça selecionada" />
            </div>
        '''), unsafe_allow_html=True)

    # ── Painel de recomendações ──
    with col_recom:
        with st.spinner("Calculando similaridade vetorial e compondo o look..."):
            # Lógica de Recomendação com Fusão Multimodal (CIR)
            # Medições de tempo
            tempo_total_inicio = time.perf_counter()

            # 1. Extração de embedding da imagem
            start_clip = time.perf_counter()
            vetor_img = extrair_embedding(imagem_processada)
            tempo_clip = time.perf_counter() - start_clip

            # 2. Extração de embedding textual (se aplicável)
            tempo_texto = 0.0
            tempo_fusao = 0.0
            if estilo_combinacao in PROMPTS_ESTILO:
                start_texto = time.perf_counter()
                vetor_txt = extrair_embedding_texto(PROMPTS_ESTILO[estilo_combinacao])
                tempo_texto = time.perf_counter() - start_texto

                # 3. Fusão de embeddings
                start_fusao = time.perf_counter()
                vetor_query = fundir_embeddings(vetor_img, vetor_txt, peso_img=0.75)
                tempo_fusao = time.perf_counter() - start_fusao
            else:
                vetor_query = vetor_img

            # 4. Cálculo de similaridade
            start_similaridade = time.perf_counter()
            scores = np.dot(embeddings_catalogo, vetor_query)
            tempo_similaridade = time.perf_counter() - start_similaridade

            tempo_total = time.perf_counter() - tempo_total_inicio

            # Salvar tempos no session state para uso no painel admin
            st.session_state["ultimos_tempos"] = {
                "tempo_clip": tempo_clip,
                "tempo_texto": tempo_texto,
                "tempo_fusao": tempo_fusao,
                "tempo_similaridade": tempo_similaridade,
                "tempo_total": tempo_total,
            }

            df_temp = df_catalogo.copy()
            df_temp['score'] = scores
            df_filtrado = df_temp[df_temp['genero'] == genero_selecionado]

            # Identificar a categoria do produto enviado
            if categoria_entrada:
                cat_detetada = categoria_entrada
                df_referencia = df_filtrado[
                    df_filtrado['categoria_macro'] == cat_detetada
                ]
            else:
                idx_top = df_filtrado['score'].idxmax()
                cat_detetada = df_filtrado.loc[idx_top, 'categoria_macro']
                df_referencia = df_filtrado

            referencia = df_referencia.sort_values(
                by='score', ascending=False
            ).iloc[0] if not df_referencia.empty else df_filtrado.sort_values(
                by='score', ascending=False
            ).iloc[0]
            cor_referencia = referencia['color']
            cores_alvo = (
                cores_compativeis(cor_referencia, estilo_combinacao)
                if estilo_combinacao
                else []
            )

            # Definir categorias complementares
            if cat_detetada == 'Parte de Cima':
                cats_complementares = ['Parte de Baixo', 'Casacos e Jaquetas']
            elif cat_detetada == 'Parte de Baixo':
                cats_complementares = ['Parte de Cima', 'Casacos e Jaquetas']
            elif cat_detetada == 'Calçados':
                cats_complementares = ['Parte de Cima', 'Parte de Baixo', 'Casacos e Jaquetas']
            else:
                cats_complementares = ['Parte de Cima', 'Parte de Baixo']

            if cat_detetada != 'Calçados':
                cats_complementares.append('Tênis')

            cards_categorias = []  # lista de (cat_comp, top_items_df)
            cores_usadas = set()
            compatibilidades = []
            for cat_comp in cats_complementares:
                if cat_comp == 'Tênis':
                    df_cat = df_filtrado[df_filtrado['subcategoria'] == cat_comp]
                else:
                    df_cat = df_filtrado[df_filtrado['categoria_macro'] == cat_comp]

                if df_cat.empty:
                    continue
                top_items = selecionar_item_diverso(
                    df_cat,
                    cores_alvo,
                    estilo_combinacao,
                    cores_usadas,
                    modo=modo,
                )
                melhor_item = top_items.iloc[0]
                cores_usadas.add(normalizar_cor(melhor_item["color"]))
                compatibilidades.append(float(melhor_item["score_diversidade"]))
                cards_categorias.append((cat_comp, top_items.reset_index(drop=True)))

            badges_estilo = (
                f'<span class="status-badge">Estilo: {estilo_combinacao}</span>'
                f'<span class="status-badge">Referência: {cor_referencia}</span>'
                if estilo_combinacao
                else ''
            )

            st.markdown(
                f'<div class="panel recommendation-panel">'
                f'<p class="panel-title">Look recomendado</p>'
                f'<p class="panel-subtitle">Combinações selecionadas para você</p>'
                f'<div class="badge-row">'
                f'<span class="status-badge">Categoria: {cat_detetada}</span>'
                f'{badges_estilo}'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            colunas_cards = st.columns(len(cards_categorias))
            for col_idx, (coluna, (cat_comp, top_items)) in enumerate(
                zip(colunas_cards, cards_categorias)
            ):
                with coluna:
                    alt_key = f"alt_{cat_comp}"
                    if alt_key not in st.session_state:
                        st.session_state[alt_key] = 0
                    idx_atual = st.session_state[alt_key] % len(top_items)
                    item = top_items.iloc[idx_atual]

                    img_sug = descarregar_imagem_url(item['image'])
                    img_tag = ""
                    if img_sug:
                        b64_sug = pil_to_base64(img_sug, max_width=400)
                        img_tag = f'<img src="{b64_sug}" class="card-img" alt="{item["title"]}" />'

                    preco = item['preco_limpo']
                    preco_texto = f"R$ {preco:.2f}" if pd.notna(preco) else "Preço não informado"
                    has_alt = len(top_items) > 1
                    link_produto = item.get("item_page_link")
                    link_html = ""
                    if isinstance(link_produto, str) and link_produto.startswith("http"):
                        link_html = (
                            f'<br/><a href="{link_produto}" target="_blank" '
                            'class="product-link">Ver na loja</a>'
                        )
                    st.markdown(
                        textwrap.dedent(
                            f"""\
                            <div class="recommendation-card">
                            <h3>{cat_comp}</h3>
                            <strong>{item['title']}</strong>
                            <p class="item-meta">{preco_texto}  |  {item['color']}</p>
                            <span class="metric">Compatibilidade {item['score_diversidade']:.0%}</span>
                            {img_tag}{link_html}
                            </div>"""
                        ).strip(),
                        unsafe_allow_html=True,
                    )
                    if has_alt:
                        if st.button("Ver alternativa", key=f"btn_alt_{col_idx}"):
                            st.session_state[alt_key] = idx_atual + 1
                            st.session_state["avaliacao_enviada"] = False
                            st.rerun()

            compatibilidade_media = float(np.mean(compatibilidades)) if compatibilidades else None
            st.markdown(
                '<div class="panel feedback-panel">'
                '<p class="panel-title">Avalie esta combinação</p>'
                '<p class="panel-subtitle">Sua opinião ajuda a medir a satisfação e melhorar as recomendações.</p>'
                '</div>',
                unsafe_allow_html=True,
            )

            if st.session_state.get("avaliacao_enviada", False):
                st.success("Obrigado! Sua avaliação para esta combinação foi registrada.")
            else:
                with st.form("formulario_avaliacao"):
                    nota = st.radio(
                        "Avalie este look",
                        [1, 2, 3, 4, 5],
                        format_func=lambda valor: "★" * valor,
                        horizontal=True,
                    )
                    comentario = st.text_area(
                        "Comentário (opcional)",
                        placeholder="Conte rapidamente o que achou da combinação.",
                    )
                    enviar_avaliacao = st.form_submit_button("Enviar avaliação")

                if enviar_avaliacao:
                    try:
                        origem, aviso = registrar_avaliacao(
                            nota,
                            comentario,
                            estilo_combinacao,
                            cat_detetada,
                            compatibilidade_media,
                            tempo_clip,
                            tempo_texto,
                            tempo_fusao,
                            tempo_similaridade,
                            tempo_total,
                            modo=modo,
                        )
                        st.session_state["avaliacao_enviada"] = True
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Não foi possível salvar sua avaliação: {exc}")

            if st.session_state.get("avaliacao_enviada"):
                quantidade_avaliacoes, media_avaliacoes, _ = resumo_avaliacoes()
                if quantidade_avaliacoes:
                    st.caption(
                        f"Satisfação média: {media_avaliacoes:.1f}/5 "
                        f"({quantidade_avaliacoes} avaliação(ões))"
                    )

else:
    st.markdown("""
    <div class="empty-state">
        <p class="panel-title">Pronto para encontrar seu look?</p>
        <p class="panel-subtitle">Escolha uma opção na barra lateral para começar a explorar combinações inteligentes.</p>
    </div>
    """, unsafe_allow_html=True)

if st.session_state.get("admin_autenticado"):
    avaliacoes, fonte_admin = carregar_avaliacoes()
    st.markdown(
        f'<div class="panel feedback-panel">'
        f'<p class="panel-title">Avaliações coletadas</p>'
        f'<p class="panel-subtitle">Acesso administrativo aos dados de satisfação ({fonte_admin}).</p>'
        f'</div>',
        unsafe_allow_html=True,
    )
    if avaliacoes.empty:
        st.info(f"Ainda não há avaliações registradas ({fonte_admin}).")
    else:
        media_admin = avaliacoes["nota"].mean()
        col_media, col_total, col_fonte = st.columns(3)
        col_media.metric("Satisfação média", f"{media_admin:.1f}/5")
        col_total.metric("Total de avaliações", len(avaliacoes))
        col_fonte.metric("Banco de dados", fonte_admin)
        st.dataframe(avaliacoes, use_container_width=True, hide_index=True)

        # Comparação A/B por modo de teste (PoC)
        if "modo" in avaliacoes.columns:
            st.markdown("### Comparação por modo de teste")
            resumo_modo = (
                avaliacoes.assign(modo=avaliacoes["modo"].fillna("desconhecido"))
                .groupby("modo")
                .agg(media_nota=("nota", "mean"), total=("nota", "count"))
                .round(2)
            )
            st.dataframe(resumo_modo, use_container_width=True)

        # Métricas de performance (última geração)
        st.markdown("### Performance da Última Geração")
        if st.session_state.get("ultimos_tempos"):
            tempos = st.session_state["ultimos_tempos"]
            colunas_ultima = st.columns(5)
            colunas_ultima[0].metric("CLIP (ms)", f"{tempos['tempo_clip']*1000:.1f}")
            colunas_ultima[1].metric("Texto (ms)", f"{tempos['tempo_texto']*1000:.1f}")
            colunas_ultima[2].metric("Fusão (ms)", f"{tempos['tempo_fusao']*1000:.1f}")
            colunas_ultima[3].metric("Similaridade (ms)", f"{tempos['tempo_similaridade']*1000:.1f}")
            colunas_ultima[4].metric("Total (ms)", f"{tempos['tempo_total']*1000:.1f}")
        else:
            st.info("Nenhuma geração realizada nesta sessão.")

        # Métricas de performance (média histórica)
        st.markdown("### Performance Média (Histórico)")
        colunas_perf = st.columns(5)
        colunas_perf[0].metric("CLIP (ms)", f"{avaliacoes['tempo_clip'].mean()*1000:.1f}")
        colunas_perf[1].metric("Texto (ms)", f"{avaliacoes['tempo_texto'].mean()*1000:.1f}")
        colunas_perf[2].metric("Fusão (ms)", f"{avaliacoes['tempo_fusao'].mean()*1000:.1f}")
        colunas_perf[3].metric("Similaridade (ms)", f"{avaliacoes['tempo_similaridade'].mean()*1000:.1f}")
        colunas_perf[4].metric("Total (ms)", f"{avaliacoes['tempo_total'].mean()*1000:.1f}")
        csv_avaliacoes = avaliacoes.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Baixar avaliações em CSV",
            data=csv_avaliacoes,
            file_name="avaliacoes_outfit_ia.csv",
            mime="text/csv",
            key="baixar_avaliacoes",
        )