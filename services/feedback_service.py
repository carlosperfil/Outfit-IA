import hmac
import sqlite3
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from config import FEEDBACK_DB

try:
    from supabase import Client, create_client
    TEM_SUPABASE_LIB = True
except ImportError:
    Client = None
    create_client = None
    TEM_SUPABASE_LIB = False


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
        if 'metodo' not in colunas_existentes:
            conexao.execute("ALTER TABLE avaliacoes ADD COLUMN metodo TEXT")


# ── Banco de Dados (Supabase primário + SQLite secundário) ──
def _salvar_sqlite(dados):
    """Grava a avaliação no banco SQLite local secundário."""
    preparar_banco_feedback()
    with sqlite3.connect(FEEDBACK_DB) as conexao:
        conexao.execute(
            """
            INSERT INTO avaliacoes
                (criado_em, nota, comentario, estilo, categoria, compatibilidade_media,
                 tempo_clip, tempo_texto, tempo_fusao, tempo_similaridade, tempo_total, metodo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                dados.get("metodo"),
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
                       tempo_similaridade=None, tempo_total=None, metodo=None):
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
        "tempo_clip": float(tempo_clip) if tempo_clip is not None else None,
        "tempo_texto": float(tempo_texto) if tempo_texto is not None else None,
        "tempo_fusao": float(tempo_fusao) if tempo_fusao is not None else None,
        "tempo_similaridade": float(tempo_similaridade) if tempo_similaridade is not None else None,
        "tempo_total": float(tempo_total) if tempo_total is not None else None,
        "metodo": metodo,
    }

    cliente = cliente_supabase()
    if cliente is not None:
        try:
            cliente.table("avaliacoes").insert(dados).execute()
            return "supabase", None
        except Exception as exc:
            # Se a coluna 'metodo' ainda não existir na tabela remota, tenta sem ela
            if dados.get("metodo") is not None:
                dados_sem_metodo = {k: v for k, v in dados.items() if k != "metodo"}
                try:
                    cliente.table("avaliacoes").insert(dados_sem_metodo).execute()
                    return "supabase", None
                except Exception:
                    pass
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
                    "compatibilidade_media, tempo_clip, tempo_texto, tempo_fusao, "
                    "tempo_similaridade, tempo_total, metodo"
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
                   compatibilidade_media, tempo_clip, tempo_texto, tempo_fusao,
                   tempo_similaridade, tempo_total, metodo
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
