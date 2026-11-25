import unicodedata

import pandas as pd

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

# Versão do método de recomendação registrada nas avaliações (para comparar experimentos)
METODO_RECOMENDACAO = "harmonia_matiz_v2"

PROMPTS_ESTILO = {
    "Combinação Segura": "classic minimalist timeless clothing piece in clean neutral colors like white, black, gray, beige or navy, elegant subtle aesthetic",
    "Combinação Ousada": "modern fashion contrast clothing piece with stylish distinctive colors and textures, bold trendy aesthetic",
}


def normalizar_cor(cor):
    """Normaliza nomes de cores para comparação com os dados do catálogo."""
    texto = unicodedata.normalize("NFKD", str(cor))
    return "".join(char for char in texto if not unicodedata.combining(char)).lower()


# ── Harmonia de cor por matiz (experimento: Combinação Ousada) ──
# Mapeia termos de cor do catálogo para matiz aproximado em graus (0-360).
# Termos mais específicos devem vir antes dos genéricos.
MATIZ_POR_TERMO = [
    ("multicor", "multi"),
    ("jeans", 220),
    ("azul marinho", 220), ("azul acinzentado", 210), ("azul escuro", 215),
    ("azul medio", 210), ("azul claro", 205), ("azul", 210),
    ("verde militar", 110), ("verde petroleo", 170), ("verde musgo", 95),
    ("verde acinzentado", 135), ("verde claro", 130), ("verde escuro", 130),
    ("verde", 130),
    ("bordo", 350), ("vinho", 340), ("vermelho", 5),
    ("rose", 330), ("rosa", 330), ("roxo", 275),
    ("laranja", 28), ("amarelo", 55), ("dourado", 48),
    ("marrom avermelhado", 12), ("caramelo", 32), ("marrom", 25),
    ("bege", 42),
]
TERMOS_NEUTROS = ("preto", "branco", "cinza", "off white", "prata", "grafite")
TERMOS_TERROSOS = ("bege", "marrom", "caramelo", "dourado", "mostarda")


def matiz_da_cor(cor):
    """Retorna o matiz (0-360) aproximado da cor, 'multi' ou None se neutra/indefinida."""
    cor_n = normalizar_cor(cor)
    if not cor_n or "nao informada" in cor_n or cor_n in ("escuro", "claro", "medio"):
        return None
    for termo, matiz in MATIZ_POR_TERMO:
        if termo in cor_n:
            return matiz
    if any(termo in cor_n for termo in TERMOS_NEUTROS):
        return None
    return None


def distancia_matil(matiz_a, matiz_b):
    """Distância circular mínima entre dois matizes em graus."""
    delta = abs(matiz_a - matiz_b) % 360
    return min(delta, 360 - delta)


def score_cor_harmonico(cor_produto, matiz_referencia):
    """Pontua harmonia de matiz: complementares e triádicos da cor de referência."""
    matiz = matiz_da_cor(cor_produto)
    if matiz == "multi":
        return 1.0
    if matiz_referencia is None:
        # Referência neutra: qualquer cor cromática já gera contraste
        return 0.8 if matiz is not None else 0.6
    if matiz is None:
        return 0.6  # neutros apoiam o contraste sem competir com ele
    alvos = [(matiz_referencia + offset) % 360 for offset in (180, 120, 240)]
    menor_distancia = min(distancia_matil(matiz, alvo) for alvo in alvos)
    return max(0.0, 1.0 - menor_distancia / 90.0)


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
    if estilo == "Combinação Segura":
        termos = neutras
        return 1.0 if any(termo in cor_normalizada for termo in termos) else 0.4
    else:
        # Combinação Ousada: premia cores cromáticas; neutros e terrosos recebem menos
        matiz = matiz_da_cor(cor_produto)
        if matiz is None:
            return 0.5
        if any(termo in cor_normalizada for termo in TERMOS_TERROSOS):
            return 0.7
        return 1.0


def selecionar_item_diverso(df_cat, cores_alvo, estilo, cores_usadas, cor_referencia=None):
    """Combina CLIP, cor e estilo e evita repetir cores já escolhidas."""
    candidatos = df_cat.copy()
    candidatos["score_visual"] = normalizar_scores(candidatos["score"])
    if estilo == "Combinação Ousada" and cor_referencia:
        matiz_ref = matiz_da_cor(cor_referencia)
        if matiz_ref == "multi":
            matiz_ref = None
        candidatos["score_cor"] = candidatos["color"].apply(
            lambda cor: score_cor_harmonico(cor, matiz_ref)
        )
    else:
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


def categorias_complementares(cat_detetada):
    """Retorna as categorias do catálogo complementares à peça de referência."""
    if cat_detetada == 'Parte de Cima':
        categorias = ['Parte de Baixo', 'Casacos e Jaquetas']
    elif cat_detetada == 'Parte de Baixo':
        categorias = ['Parte de Cima', 'Casacos e Jaquetas']
    elif cat_detetada == 'Calçados':
        categorias = ['Parte de Cima', 'Parte de Baixo', 'Casacos e Jaquetas']
    else:
        categorias = ['Parte de Cima', 'Parte de Baixo']

    if cat_detetada != 'Calçados':
        categorias.append('Tênis')
    return categorias
