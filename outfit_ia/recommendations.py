import time
import unicodedata

import numpy as np
import pandas as pd

from .clip import extrair_embedding, extrair_embedding_texto, imagem_e_de_roupa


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

PROMPTS_ESTILO = {
    "Combinação Segura": (
        "classic minimalist timeless clothing piece in clean neutral colors like "
        "white, black, gray, beige or navy, elegant subtle aesthetic"
    ),
    "Combinação Ousada": (
        "modern fashion contrast clothing piece with stylish distinctive colors "
        "and textures, bold trendy aesthetic"
    ),
}


class ImagemNaoCompativelError(ValueError):
    """Indica que a imagem enviada não parece mostrar uma peça de vestuário."""


def fundir_embeddings(vetor_img, vetor_txt, peso_img=0.75):
    """Combina os embeddings de imagem e texto e normaliza o resultado."""
    vetor_fuso = (peso_img * vetor_img) + ((1.0 - peso_img) * vetor_txt)
    norma = np.linalg.norm(vetor_fuso)
    if norma > 0:
        vetor_fuso = vetor_fuso / norma
    return vetor_fuso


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
    return df[
        cores_normalizadas.apply(
            lambda cor: any(termo in cor for termo in cores)
        )
    ]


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
    return float(
        any(normalizar_cor(termo) in cor_normalizada for termo in cores_alvo)
    )


def score_estilo(cor_produto, estilo):
    """Pontua cores neutras para combinações seguras e mantém peso neutro nas ousadas."""
    cor_normalizada = normalizar_cor(cor_produto)
    neutras = ("preto", "branco", "cinza", "bege", "off white", "marrom")
    if estilo == "Combinação Segura":
        return 1.0 if any(termo in cor_normalizada for termo in neutras) else 0.4
    return 0.8


def selecionar_item_diverso(df_cat, cores_alvo, estilo, cores_usadas):
    """Combina CLIP, cor e estilo, evitando repetir cores já escolhidas."""
    candidatos = df_cat.copy()
    candidatos["score_visual"] = normalizar_scores(candidatos["score"])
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
        lambda row: row["score_final"]
        - (0.12 if normalizar_cor(row["color"]) in cores_usadas else 0),
        axis=1,
    ).clip(lower=0.0)
    return candidatos.sort_values("score_diversidade", ascending=False).head(5)


def recomendar_look(
    imagem,
    genero,
    categoria_entrada,
    estilo,
    catalogo,
    embeddings_catalogo,
):
    """Calcula a categoria de referência e os melhores itens complementares."""
    tempo_total_inicio = time.perf_counter()

    start_clip = time.perf_counter()
    vetor_img = extrair_embedding(imagem)
    tempo_clip = time.perf_counter() - start_clip

    tempo_texto = 0.0
    tempo_fusao = 0.0
    start_validacao = time.perf_counter()
    imagem_compativel = imagem_e_de_roupa(vetor_img)
    tempo_texto += time.perf_counter() - start_validacao
    if not imagem_compativel:
        raise ImagemNaoCompativelError(
            "A imagem não parece mostrar uma peça de roupa ou calçado."
        )

    if estilo in PROMPTS_ESTILO:
        start_texto = time.perf_counter()
        vetor_txt = extrair_embedding_texto(PROMPTS_ESTILO[estilo])
        tempo_texto += time.perf_counter() - start_texto

        start_fusao = time.perf_counter()
        vetor_query = fundir_embeddings(vetor_img, vetor_txt, peso_img=0.75)
        tempo_fusao = time.perf_counter() - start_fusao
    else:
        vetor_query = vetor_img

    start_similaridade = time.perf_counter()
    scores = np.dot(embeddings_catalogo, vetor_query)
    tempo_similaridade = time.perf_counter() - start_similaridade
    tempo_total = time.perf_counter() - tempo_total_inicio

    tempos = {
        "tempo_clip": tempo_clip,
        "tempo_texto": tempo_texto,
        "tempo_fusao": tempo_fusao,
        "tempo_similaridade": tempo_similaridade,
        "tempo_total": tempo_total,
    }

    catalogo_com_scores = catalogo.copy()
    catalogo_com_scores["score"] = scores
    catalogo_filtrado = catalogo_com_scores[
        catalogo_com_scores["genero"] == genero
    ]

    if categoria_entrada:
        categoria_detectada = categoria_entrada
        catalogo_referencia = catalogo_filtrado[
            catalogo_filtrado["categoria_macro"] == categoria_detectada
        ]
    else:
        indice_top = catalogo_filtrado["score"].idxmax()
        categoria_detectada = catalogo_filtrado.loc[
            indice_top, "categoria_macro"
        ]
        catalogo_referencia = catalogo_filtrado

    referencia = (
        catalogo_referencia.sort_values(by="score", ascending=False).iloc[0]
        if not catalogo_referencia.empty
        else catalogo_filtrado.sort_values(by="score", ascending=False).iloc[0]
    )
    cor_referencia = referencia["color"]
    cores_alvo = cores_compativeis(cor_referencia, estilo) if estilo else []

    if categoria_detectada == "Parte de Cima":
        categorias_complementares = ["Parte de Baixo", "Casacos e Jaquetas"]
    elif categoria_detectada == "Parte de Baixo":
        categorias_complementares = ["Parte de Cima", "Casacos e Jaquetas"]
    elif categoria_detectada == "Calçados":
        categorias_complementares = [
            "Parte de Cima",
            "Parte de Baixo",
            "Casacos e Jaquetas",
        ]
    else:
        categorias_complementares = ["Parte de Cima", "Parte de Baixo"]

    if categoria_detectada != "Calçados":
        categorias_complementares.append("Tênis")

    cards_categorias = []
    cores_usadas = set()
    compatibilidades = []
    for categoria in categorias_complementares:
        if categoria == "Tênis":
            catalogo_categoria = catalogo_filtrado[
                catalogo_filtrado["subcategoria"] == categoria
            ]
        else:
            catalogo_categoria = catalogo_filtrado[
                catalogo_filtrado["categoria_macro"] == categoria
            ]

        if catalogo_categoria.empty:
            continue
        top_items = selecionar_item_diverso(
            catalogo_categoria,
            cores_alvo,
            estilo,
            cores_usadas,
        )
        melhor_item = top_items.iloc[0]
        cores_usadas.add(normalizar_cor(melhor_item["color"]))
        compatibilidades.append(float(melhor_item["score_diversidade"]))
        cards_categorias.append(
            (categoria, top_items.reset_index(drop=True))
        )

    compatibilidade_media = (
        float(np.mean(compatibilidades)) if compatibilidades else None
    )
    return (
        categoria_detectada,
        cor_referencia,
        cards_categorias,
        compatibilidade_media,
        tempos,
    )
