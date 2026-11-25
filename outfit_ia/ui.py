import pandas as pd
import streamlit as st
import textwrap
from PIL import Image

from .catalog import carregar_catalogo
from .clip import carregar_modelo
from .feedback import (
    autenticar_admin,
    carregar_avaliacoes,
    registrar_avaliacao,
    resumo_avaliacoes,
)
from .images import (
    descarregar_imagem_url,
    pil_to_base64,
    recortar_peca_inteligente,
)
from .recommendations import ImagemNaoCompativelError, recomendar_look
from .styles import aplicar_estilos


def run_app():
    st.set_page_config(
        page_title="Outfit IA",
        layout="wide"
    )
    aplicar_estilos()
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
    # Carrega o modelo e os dados processados antes de exibir a interface.
    try:
        carregar_modelo()
        df_catalogo, embeddings_catalogo = carregar_catalogo()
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
                try:
                    (
                        cat_detetada,
                        cor_referencia,
                        cards_categorias,
                        compatibilidade_media,
                        tempos,
                    ) = recomendar_look(
                        imagem_processada,
                        genero_selecionado,
                        categoria_entrada,
                        estilo_combinacao,
                        df_catalogo,
                        embeddings_catalogo,
                    )
                except ImagemNaoCompativelError:
                    st.warning(
                        "A imagem não parece mostrar uma peça de roupa ou calçado. "
                        "Envie uma foto de uma peça de vestuário para receber combinações."
                    )
                    return
                st.session_state["ultimos_tempos"] = tempos
                tempo_clip = tempos["tempo_clip"]
                tempo_texto = tempos["tempo_texto"]
                tempo_fusao = tempos["tempo_fusao"]
                tempo_similaridade = tempos["tempo_similaridade"]
                tempo_total = tempos["tempo_total"]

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
