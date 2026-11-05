from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st


@st.cache_data
def carregar_catalogo_e_embeddings(
    processed_dir: Path,
) -> tuple[pd.DataFrame, np.ndarray]:
    catalog = pd.read_csv(processed_dir / "catalogo_renner_consolidado.csv")
    embeddings = np.load(processed_dir / "embeddings_catalogo.npy")
    return catalog, embeddings
