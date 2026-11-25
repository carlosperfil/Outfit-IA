from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st


ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"


@st.cache_data
def carregar_catalogo_e_embeddings(csv_mtime, npy_mtime):
    catalogo = pd.read_csv(PROCESSED_DIR / "catalogo_renner_consolidado.csv")
    embeddings = np.load(PROCESSED_DIR / "embeddings_catalogo.npy")
    return catalogo, embeddings


def carregar_catalogo():
    """Carrega o catálogo e verifica se está alinhado aos embeddings."""
    csv_path = PROCESSED_DIR / "catalogo_renner_consolidado.csv"
    npy_path = PROCESSED_DIR / "embeddings_catalogo.npy"
    arquivos_ausentes = [str(path) for path in (csv_path, npy_path) if not path.exists()]
    if arquivos_ausentes:
        raise FileNotFoundError(
            "Arquivos processados ausentes: " + ", ".join(arquivos_ausentes)
        )

    catalogo, embeddings = carregar_catalogo_e_embeddings(
        csv_path.stat().st_mtime,
        npy_path.stat().st_mtime,
    )
    if (
        embeddings.ndim != 2
        or embeddings.shape[1] != 512
        or len(catalogo) != embeddings.shape[0]
    ):
        raise ValueError(
            "Catálogo e embeddings fora de sincronia: "
            f"{len(catalogo)} produtos vs {embeddings.shape}"
        )

    return catalogo, embeddings
