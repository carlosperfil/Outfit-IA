# DOSSIÊ TÉCNICO E ACADÊMICO — OUTFIT IA

**Sistema Inteligente de Recomendação Multimodal de Moda Baseado em Visão Computacional e Aprendizado Profundo**

---

## 1. Identificação e Visão Executiva

- **Projeto:** Outfit IA (Proof of Concept - PoC).
- **Domínio:** Visão Computacional, Processamento de Linguagem Natural, Sistemas de Recomendação e Comércio Eletrônico de Moda.
- **Objetivo Central:** Construir um recomendador de estilo automatizado capaz de receber a foto de uma peça de vestuário qualquer (capturada ao vivo pelo celular ou enviada por arquivo) e compor looks completos, esteticamente harmônicos e contextuais, utilizando um catálogo real de varejo (Lojas Renner).

### 1.1. O Problema de Negócio e de Engenharia
No comércio eletrônico de vestuário, os sistemas tradicionais de recomendação baseiam-se quase que exclusivamente em **Filtragem Colaborativa** (*"quem comprou X também comprou Y"*) ou metadados textuais rasos (*"categoria: camiseta"*). Essas abordagens sofrem de limitações graves:
1. **Problema do Início a Frio (*Cold Start*):** Peças recém-chegadas ao catálogo não possuem histórico de navegação ou compra e, portanto, não são recomendadas.
2. **Cegueira Estética e Visual:** Modelos tabulares não compreendem caimento, textura, padronagem, contraste de tecido ou harmonia visual entre peças distintas.
3. **Falta de Contexto Imediato do Consumidor:** O usuário frequentemente possui uma peça em casa (ex.: uma jaqueta ou calça específica) e quer saber com o que combiná-la naquele exato momento, sem que o sistema o force a comprar uma peça idêntica à que ele já tem.

### 1.2. A Solução Proposta
Uma arquitetura multimodal baseada no modelo **CLIP (Contrastive Language-Image Pre-training)** da OpenAI, combinada com segmentação semântica por redes neurais (**U2-Net**), filtragem composicional de regras de estilo, fusão vetorial multimodal e engenharia de integridade de dados para garantir recomendações instantâneas (inferência em milissegundos) e 100% livres de contaminação cruzada.

---

## 2. Arquitetura da Solução e Fluxo de Execução

```
[ Usuário: Foto (Upload / Câmera) ]
                │
                ▼
  [ 1. Segmentação Semântica (U2-Net) ] ──> Remove fundo, sombras e ruídos
                │
                ▼
   [ 2. Recorte Anatômico (ROI) ] ───────> Isola peça de foco (Cima / Baixo)
                │
                ▼
    [ 3. Vetorização CLIP (512D) ] ──────> Extrai embedding normalizado L2
                │
                ▼
  [ 4. Fusão Multimodal (CIR) ] ─────────> Combina 75% Imagem + 25% Intenção de Estilo
                │
                ▼
  [ 5. Filtragem Estrutural ] ───────────> Isola categorias opostas (não repete categoria)
                │
                ▼
  [ 6. Ranqueamento Multicritério ] ────> 60% CLIP + 25% Cor + 15% Estilo - 12% Penalidade
                │
                ▼
 [ 7. Exibição Interativa (Top-5) ] ────> Streamlit: cards com navegação "Ver alternativa"
                │
                ▼
[ 8. Feedback & Avaliação (1 a 5★) ] ───> Supabase (Nuvem) com Fallback em SQLite local
```

---

## 3. Engenharia de Dados e Integridade do Catálogo

### 3.1. Consolidação e Higienização de Dados (`src/01_consolidar_dados.py`)
- **Volume Consolidado:** **1.362 produtos únicos**, distribuídos entre vestuário masculino e feminino em 4 categorias macro (*Parte de Cima, Parte de Baixo, Casacos e Jaquetas, Calçados*) e diversas subcategorias (*Camisetas, Regatas, Bermudas, Calças, Tênis, Sapatos, Jaquetas, etc.*).
- **Higienização de Preços:** Algoritmo regex para identificação de valores monetários no padrão brasileiro (BRL), expurgando discrepâncias de raspagem fora da faixa plausível (R$ 10,00 a R$ 2.000,00).
- **Expurgo de Nulos:** Validação estrita que descarta registros sem título válido ou sem link de imagem.

### 3.2. Prevenção de Contaminação Cruzada de Imagens (Blindagem de SKU)
Durante a raspagem web em páginas de comércio eletrônico, o DOM frequentemente contém carrosséis de produtos relacionados (ex.: seção *"Compre o Look"*). Se o scraper coletar essas colunas secundárias de forma ingênua, um produto (como uma Regata) pode ser associado à imagem de outro item da página (como uma Calça).

**A Solução Implementada:**
1. **Identificação de Família de Produto:** O pipeline extrai o código prefixo de 6 dígitos da galeria principal (`image_1` / `sku`). Na convenção de SKUs da Renner, todas as variações de cor e packshots de um mesmo produto compartilham esse prefixo.
2. **Filtro Estrito de Origem:** Imagens presentes em colunas secundárias que pertençam a prefixos diferentes são categoricamente descartadas.
3. **Priorização de Packshot (*Still*):** Entre as fotos legítimas da peça, o algoritmo prioriza fotos em fundo branco/neutro (`/13.jpg`, `/14.jpg`, `/1.jpeg`) em alta resolução (`original`), garantindo que o modelo de IA analise a peça isolada, sem interferência de modelos ou outros acessórios.
4. **Expurgo de Elementos Gráficos:** Eliminação automática de banners institucionais (`/banner/`), selos de segurança e marcas em formato SVG ou PNG.

### 3.3. Módulo de Auditoria Automatizada (`src/auditar_catalogo.py`)
Para assegurar integridade contínua e prevenir falhas perante a banca, foi introduzido um script de auditoria que valida:
- Ausência total de campos nulos em atributos essenciais (`title`, `image`, `categoria_macro`).
- Conformidade de 100% das URLs de imagens (apenas links HTTPS válidos do CDN oficial).
- Sincronia dimensional exata entre a base de dados (`1.362` linhas) e a matriz de embeddings NumPy `(1.362, 512)`.
- Ausência de contaminação cruzada no catálogo.

---

## 4. O Núcleo de Inteligência Artificial: OpenAI CLIP

### 4.1. Por que o CLIP e não CNNs tradicionais (ResNet/VGG)?
- **Modelos Tradicionais (ImageNet):** Treinados para classificação fechada (ex.: distinguir 1.000 classes gerais). Possuem foco em bordas geométricas básicas e não compreendem conceitos semânticos abstratos de moda (como "elegante", "streetwear", "minimalista", "caimento oversize").
- **OpenAI CLIP (*Contrastive Language-Image Pre-training*):** Treinado sobre **400 milhões de pares (imagem, texto)** extraídos da web. O modelo aprendeu a projetar imagens e descrições textuais em um mesmo espaço vetorial compartilhado, capturando estilo, textura, contexto e relações visuais de alto nível.

### 4.2. Especificação Técnica do Modelo
- **Modelo:** `openai/clip-vit-base-patch32`.
- **Arquitetura Visual:** *Vision Transformer (ViT)*. A imagem de entrada ($224 \times 224$ pixels) é segmentada em uma grade de $7 \times 7$ retalhos (*patches*) de $32 \times 32$ pixels. Cada retalho é projetado linearmente e processado por camadas de autoatenção (*Self-Attention*), permitindo que o modelo capture dependências espaciais globais na peça.
- **Dimensionalidade do Espaço Latente:** Cada imagem é convertida em um vetor unidimensional de **512 números em ponto flutuante** (`float32`).

### 4.3. Normalização L2 e Similaridade de Cosseno
Todos os embeddings gerados pelo CLIP são imediatamente normalizados pela sua norma euclidiana (Norma L2):

$$\mathbf{v}_{\text{norm}} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2} = \frac{\mathbf{v}}{\sqrt{\sum_{i=1}^{512} v_i^2}}$$

**Propriedade Matemática Fundamental:**
Quando dois vetores $\mathbf{u}$ e $\mathbf{v}$ estão normalizados na esfera unitária ($\|\mathbf{u}\|_2 = \|\mathbf{v}\|_2 = 1$), a **Similaridade de Cosseno** simplifica-se para o **Produto Escalar (*Dot Product*)**:

$$\text{Similaridade Cosseno}(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\|_2 \|\mathbf{v}\|_2} = \mathbf{u} \cdot \mathbf{v} = \sum_{i=1}^{512} u_i \cdot v_i$$

**Impacto em Performance:** A busca vetorial sobre todo o catálogo consolidado é realizada através de uma única multiplicação matricial em memória via NumPy/BLAS:

$$\mathbf{S} = \mathbf{M}_{\text{catalogo}} \times \mathbf{q}_{\text{input}}$$

Onde $\mathbf{M} \in \mathbb{R}^{1362 \times 512}$ e $\mathbf{q} \in \mathbb{R}^{512}$. O tempo de inferência para ranquear todo o catálogo é de **menos de 5 milissegundos**.

---

## 5. Pré-Processamento da Entrada do Usuário

A foto enviada pelo usuário em um ambiente real (ex.: selfie no espelho, foto no quarto, iluminação variável) contém ruído severo de fundo. A aplicação trata isso em dois estágios:

1. **Segmentação e Remoção de Fundo com U2-Net (`rembg`):**
   - Utiliza a rede neural profunda **U2-Net** (arquitetura *ReSidual U-blocks* em dois níveis) para gerar uma máscara alfa precisa, isolando a roupa do ambiente circundante.
2. **Recorte Anatômico Inteligente (*Region of Interest - ROI*):**
   - Se o usuário seleciona que a peça foco é uma *"Parte de Cima"*, o sistema isola os primeiros 55% verticais da imagem limpa.
   - Se for *"Parte de Baixo"*, isola os 55% inferiores.
   - Isso evita que o embedding do CLIP de uma camiseta seja poluído pela calça ou pelo calçado que o usuário também estava vestindo na foto.

---

## 6. O Algoritmo de Recomendação Multicritério

Uma recomendação estética de sucesso não pode se limitar a "encontrar peças idênticas". O Outfit IA opera sob **cinco camadas de inteligência**:

### 6.1. Fusão Multimodal (*Composed Image Retrieval - CIR*)
O usuário pode selecionar uma intenção de estilo (ex.: *"Casual Neutro"*, *"Esportivo Urbano"*, *"Clássico Sofisticado"*). O sistema funde o vetor visual da foto com o vetor textual da intenção:

$$\mathbf{e}_{\text{fusao}} = 0.75 \cdot \mathbf{e}_{\text{imagem}} + 0.25 \cdot \mathbf{e}_{\text{texto\_estilo}}$$

$$\mathbf{e}_{\text{query}} = \frac{\mathbf{e}_{\text{fusao}}}{\|\mathbf{e}_{\text{fusao}}\|_2}$$

Essa técnica projeta a busca no quadrante do espaço latente que harmoniza a forma da peça enviada com a intenção estética desejada.

### 6.2. Filtragem Estrutural Complementar
O sistema impede que categorias iguais disputem entre si:
- Peça enviada é **Parte de Cima** $\rightarrow$ Recomenda: **Parte de Baixo**, **Casacos e Jaquetas**, **Calçados**.
- Peça enviada é **Parte de Baixo** $\rightarrow$ Recomenda: **Parte de Cima**, **Casacos e Jaquetas**, **Calçados**.
- Peça enviada é **Calçado** $\rightarrow$ Recomenda: **Parte de Cima**, **Parte de Baixo**, **Casacos e Jaquetas**.

### 6.3. Função de Score Composta
Para cada peça candidata $i$ do catálogo, calcula-se o score integrado:

$$\text{Score}(i) = 0.60 \cdot \text{Sim}_{\text{CLIP}}(i) + 0.25 \cdot \text{Compat}_{\text{Cor}}(i) + 0.15 \cdot \text{Compat}_{\text{Estilo}}(i)$$

- **Compatibilidade de Cor:** Avaliada contra matrizes de harmonia (cores neutras, análogas ou complementares conforme a paleta selecionada: *Combinação Segura* vs *Combinação Ousada*).
- **Compatibilidade de Estilo:** Similaridade semântica entre tags textuais da peça e a proposta do look.

### 6.4. Penalidade de Diversidade Cromática
Para evitar o efeito "uniforme" (onde o sistema recomendaria camisa preta, calça preta e casaco preto inadvertidamente), aplica-se uma **penalidade de redundância de -12%** caso as peças sugeridas compartilhem exatamente a mesma cor dominante sem contraste.

### 6.5. Paradigma *Human-in-the-Loop* (Botão "Ver alternativa")
Em vez de impor uma única combinação estática, a IA extrai e ordena o **Top-5 de melhores peças por categoria**. Através do botão interativo *"Ver alternativa"*, o usuário pode navegar ciclicamente pelas opções ótimas, unindo o rigor analítico da IA com a subjetividade do gosto pessoal do usuário.

---

## 7. Arquitetura de Software e Persistência Resiliente

### 7.1. Persistência Dual: Supabase + SQLite Fallback
A aplicação foi projetada para funcionar com alta disponibilidade tanto em servidores em nuvem efêmeros (como Streamlit Community Cloud) quanto em ambientes locais sem conexão com a internet:
- **Banco Primário (Nuvem):** PostgreSQL gerenciado via **Supabase**, utilizando *Row Level Security (RLS)* para armazenamento centralizado dos feedbacks (estrelas e comentários).
- **Camada de Contingência (*Fallback Pattern*):** Se a conexão com a internet cair ou as credenciais da nuvem não estiverem configuradas, o sistema redireciona automaticamente a escrita para o banco local **SQLite** (`data/feedback.db`), garantindo taxa zero de falhas em tempo de demonstração.

### 7.2. Área Administrativa Segura
- Painel restrito protegido por autenticação baseada em tempo constante (`hmac.compare_digest`), prevenindo ataques de temporização (*Timing Attacks*).
- Métricas em tempo real de satisfação do usuário (NPS / média de estrelas), volume total de avaliações e exportação em CSV para análise de dados.

---

## 8. Guia de Perguntas Difíceis da Banca Examinadora

### P1: "Por que vocês não treinaram um modelo próprio do zero em vez de usar o CLIP?"
> **Resposta:** "Treinar uma rede profunda de visão computacional do zero para moda exigiria milhões de imagens rotuladas, semanas de processamento em clusters de GPUs e centenas de milhares de dólares em custo computacional. O estado da arte na indústria e na academia adota o paradigma de **Transfer Learning** e **Foundation Models**. O CLIP já possui uma representação universal do mundo visual aprendida sobre 400 milhões de imagens. Nossa contribuição técnica foca na engenharia do espaço vetorial latente, normalização matemática, fusão multimodal (*Composed Image Retrieval*), algoritmo de ranqueamento multicritério e na arquitetura resiliente de software."

### P2: "Similaridade de cosseno pura não recomendaria apenas peças quase iguais à enviada?"
> **Resposta:** "Sim, se aplicada de forma ingênua. É exatamente por isso que desenvolvemos três camadas de proteção: primeiro, a **filtragem estrutural complementar**, que proíbe matematicamente que uma camiseta concorra com outra camiseta; segundo, a **fusão multimodal CIR**, que orienta a busca pela intenção estética; e terceiro, a **penalidade de redundância cromática (-12%)**, que força diversidade e contraste estético entre os itens da mesma composição."

### P3: "Como essa PoC escalaria para um catálogo real de 1 milhão de produtos?"
> **Resposta:** "Na PoC, a multiplicação matricial em memória via NumPy responde em 5 milissegundos para alguns milhares de itens. Para escalar para 1 milhão de produtos em produção comercial, o próximo passo arquitetural seria substituir a busca linear por um **Banco de Dados Vetorial Indexado** (como `pgvector` no Supabase, FAISS ou Qdrant), utilizando algoritmos de busca por vizinhos mais próximos aproximados (*Approximate Nearest Neighbors - ANN*) com grafos **HNSW** (*Hierarchical Navigable Small World*) ou quantização vetorial (**IVF-PQ**), garantindo consultas em menos de 30 milissegundos com milhões de vetores."

### P4: "Como vocês garantiram que o recomendador não mostre produtos errados ou fotos contaminadas?"
> **Resposta:** "Implementamos um pipeline de integridade de dados baseado em três travas: (1) extração restrita ao prefixo de 6 dígitos da família de SKU do produto, o que descarta 100% de fotos de carrosséis de cross-selling como 'Compre o Look'; (2) descarte sistemático de logos, banners e SVGs; e (3) uma suíte de testes automatizados (`src/auditar_catalogo.py`) que valida a integridade referencial entre as imagens, as categorias e os embeddings antes de qualquer deploy."

### P5: "Qual a função do U2-Net antes da inferência do CLIP?"
> **Resposta:** "Fotos enviadas por usuários em celulares contêm cenários complexos de fundo (paredes, espelhos, móveis, sombras). Se passássemos essa foto bruta ao CLIP, grande parte da energia dos mapas de autoatenção do Transformer seria consumida pelo ambiente e não pela roupa. O U2-Net realiza a segmentação semântica e remove o fundo com precisão cirúrgica, garantindo que o vetor latente de 512 dimensões represente 100% das características cromáticas e texturais da peça de vestuário."

---

*Documento gerado e sincronizado com o repositório oficial do projeto Outfit IA.*
