import gc
import time
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

from config import PROCESSED_DIR
from recommendation.service import (
    METODO_RECOMENDACAO,
    PROMPTS_ESTILO,
    categorias_complementares,
    cores_compativeis,
    normalizar_cor,
    selecionar_item_diverso,
)
from services.clip_service import (
    carregar_catalogo_e_embeddings,
    carregar_modelo,
    classificar_imagem_geral,
    configurar_clip,
    extrair_embedding_imagem,
    extrair_embedding_texto,
    fundir_embeddings,
)
from services.feedback_service import (
    autenticar_admin,
    carregar_avaliacoes,
    registrar_avaliacao,
    resumo_avaliacoes,
)
from ui.styles import CSS_PRINCIPAL, HERO_HTML
from utils.image_utils import (
    descarregar_imagem_url,
    pil_to_base64,
    recortar_peca_inteligente,
)

# Configuração da página Streamlit
st.set_page_config(
    page_title="Outfit IA",
    layout="wide"
)

st.markdown(CSS_PRINCIPAL, unsafe_allow_html=True)
st.markdown(HERO_HTML, unsafe_allow_html=True)

# 1. Carregar Modelo CLIP e Dados (Com Cache para alta performance)
try:
    model, processor, device = carregar_modelo()
    configurar_clip(model, processor, device)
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

entrada_assinatura = (
    opcao_entrada,
    genero_selecionado,
    locals().get("item_escolhido_nome", None),
    getattr(locals().get("foto_camera"), "name", None),
    getattr(locals().get("foto_camera"), "size", None),
    categoria_entrada,
    estilo_combinacao,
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
            vetor_img = extrair_embedding_imagem(imagem_processada)
            tempo_clip = time.perf_counter() - start_clip

            # 1.1 Validação: a imagem parece ser uma peça de roupa?
            rotulo_entrada, margem_validacao = classificar_imagem_geral(vetor_img)
            if rotulo_entrada != "roupa":
                st.warning(
                    "Não foi possível gerar recomendações: a imagem enviada "
                    "não parece ser uma peça de roupa. Envie a foto de uma peça "
                    "do guarda-roupa (blusa, calça, tênis, casaco etc.)."
                )
                st.session_state["gerar_combinacoes"] = False
                st.stop()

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

            # Libera memória de tensores temporários após o cálculo
            del vetor_img, vetor_txt, vetor_query, scores
            gc.collect()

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

            cards_categorias = []  # lista de (cat_comp, top_items_df)
            cores_usadas = set()
            compatibilidades = []
            for cat_comp in categorias_complementares(cat_detetada):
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
                    cor_referencia=cor_referencia,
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
                            METODO_RECOMENDACAO,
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
