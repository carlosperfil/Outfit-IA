# Outfit IA

Aplicação de recomendação de looks baseada em embeddings visuais do modelo CLIP.

## Estrutura

- `data/raw/`: CSVs brutos do catálogo.
- `data/processed/`: catálogo consolidado e embeddings.
- `data/imagens/`: imagens locais que substituem URLs quebradas do catálogo.
- `config.py`: caminhos centrais do projeto.
- `utils/image_utils.py`: helpers de imagem (base64, recorte, rembg, download).
- `services/clip_service.py`: modelo CLIP, embeddings, fusão multimodal e validação zero-shot.
- `services/feedback_service.py`: persistência de avaliações (Supabase + SQLite) e autenticação admin.
- `recommendation/service.py`: paletas, harmonia de cor por matiz, scores e seleção diversa.
- `ui/styles.py`: CSS e seções visuais da interface.
- `src/01_consolidar_dados.py`: consolida os CSVs brutos.
- `src/02_vetorizar_catalogo.py`: gera os embeddings das imagens.
- `src/03_mecanismo_recomendacao.py`: executa um teste de recomendação.
- `src/auditar_catalogo.py`: auditoria automatizada de integridade do catálogo e embeddings.
- `app.py`: interface Streamlit (apenas orquestração da UI).

Na interface, a fonte `Adicionar foto` permite tirar uma foto em tela
cheia pelo celular ou selecionar uma imagem existente.
Após a captura, selecione a peça de foco; somente a metade correspondente será
enviada ao CLIP. O mesmo fluxo de seleção está disponível para fotos enviadas.
Também é possível escolher entre `Combinação Segura`, com cores neutras, e
`Combinação Ousada`, com cores de maior contraste.

Antes de gerar recomendações, o sistema valida se a imagem enviada parece ser
uma peça de roupa usando classificação zero-shot do próprio CLIP (comparação
com prompts textuais de "roupa" vs. "animal/pessoa/objeto"). Fotos que não
correspondem a peças de vestuário são rejeitadas com um aviso, sem gerar looks.

Para aprimorar as recomendações, a aplicação remove o fundo da foto (rembg / U2-Net) e recorta a peça antes da análise. Em seguida, aplica **Fusão Multimodal (Composed Image Retrieval)** combinando o embedding da imagem (75%) com o embedding textual da intenção de estilo selecionada (25%) no espaço latente de 512D do CLIP.

A seleção final combina 60% de similaridade multimodal do CLIP, 25% de compatibilidade de cor e 15% de compatibilidade de estilo, com penalização (-12%) para evitar repetição cromática entre as peças sugeridas. Além disso, cada card de categoria disponibiliza um botão `Ver alternativa` que permite navegar ciclicamente pelo Top-5 de melhores peças ranqueadas pela IA.

**Harmonia de cor por matiz (Combinação Ousada):** em vez de uma paleta fixa de tons terrosos, o sistema mapeia o nome da cor de cada produto do catálogo para um matiz aproximado (0-360°) e pontua os candidatos pela distância circular aos matizes harmônicos da peça de referência (complementar + dois triádicos). Tons neutros recebem nota de suporte e cores terrosas/acinzentadas pontuam menos que cores cromáticas. O método é registrado como `harmonia_matiz_v2` na coluna `metodo` das avaliações, permitindo comparar experimentos.

Após visualizar o resultado, o usuário pode dar uma nota de 1 a 5 estrelas e
deixar um comentário opcional. As avaliações são armazenadas localmente em
`data/feedback.db` para acompanhar a satisfação média durante os testes.

Para consultar as avaliações, abra a seção `Área administrativa` no aplicativo
e informe a senha configurada em `.streamlit/secrets.toml`. Depois da
autenticação, é possível visualizar as métricas e baixar os dados em CSV.
No Streamlit Cloud, configure a mesma chave `ADMIN_PASSWORD` em
`Settings > Secrets`; a senha nunca deve ser adicionada ao código.

Para persistir avaliações no Supabase (tanto localmente quanto no Streamlit Cloud):
1. Crie a tabela executando o script [`data/supabase_schema.sql`](data/supabase_schema.sql) no SQL Editor do seu projeto Supabase.
2. Configure as chaves em `.streamlit/secrets.toml` (ou em `Settings > Secrets` no Streamlit Cloud):

```toml
SUPABASE_URL = "https://seu-projeto.supabase.co"
SUPABASE_KEY = "sua-chave-anon"
ADMIN_PASSWORD = "sua-senha"
```

Quando as chaves do Supabase estiverem configuradas, o app grava e lê prioritariamente da nuvem. Caso estejam ausentes ou ocorra instabilidade de rede, o sistema realiza fallback automático para o SQLite secundário local (`data/feedback.db`).

## Instalação e Execução

Instale as dependências:

```powershell
pip install -r requirements.txt
```

A partir da raiz do projeto:

```powershell
python .\src\01_consolidar_dados.py
python .\src\02_vetorizar_catalogo.py
python .\src\03_mecanismo_recomendacao.py
python -m streamlit run .\app.py
```

### Acesso pelo smartphone na mesma rede Wi-Fi

Para testar a aplicação em celulares conectados à mesma rede do computador,
inicie o Streamlit aceitando conexões externas:

```powershell
python -m streamlit run .\app.py --server.address 0.0.0.0
```

Descubra o endereço IPv4 do computador com `ipconfig` e abra no celular:

```text
http://ENDERECO-IP-DO-COMPUTADOR:8501
```

Exemplo: `http://192.168.0.15:8501`.

No primeiro acesso, permita o Python no Firewall do Windows para redes
privadas. O computador e o smartphone precisam estar conectados à mesma rede.

## Problema Real: Dificuldade de Combinação de Roupas

A dificuldade em combinar roupas é um problema amplamente documentado:

### Evidências de Pesquisa

- **suGATALOG (2013):** Em survey com 54 pessoas, 83% vestem as mesmas combinações frequentemente, 80% têm roupas nunca usadas, e 76% acham que suas roupas poderiam ser melhor coordenadas. [Fonte](https://doi.org/10.1007/978-3-642-39342-6_13)

- **ASOS (2026):** Pesquisa com ~2.000 consumidores UK mostra que 68% dizem que saber o que comprar é mais fácil que saber como usar; 69% acham que comprar roupas é avassalador; 64% acreditam que a indústria oferece muitas opções e pouca orientação. [Fonte](https://www.asosplc.com/news-and-media/latest-news/fashion-has-never-been-easier-to-find-so-why-is-getting-dressed-still-so-hard/)

- **StyleBuddy Survey:** 7 em cada 10 pessoas admitem ter dificuldades em decidir o que comprar. [Fonte](https://www.styleserum.fashion/post/stylebuddy-survey-shows-7-out-of-10-people-have-difficulties-in-deciding-what-clothes-to-buy)

- **Wardrobe Panic:** Consumidores experimentam em média 36 vezes "pânico do guarda-roupa" por ano, quando lutam para combinar peças. [Fonte](http://yusanlin.com/files/papers/recsys21_tensornet.pdf)

- **Tempo gasto:** Mulheres entre 18-60 anos gastam em média 17 minutos por dia decidindo o que vestir (equivalente a 6 meses da vida). [Fonte](https://www.dailysabah.com/fashion/2016/06/06/women-spend-6-months-on-deciding-what-to-wear)

### Mercado

- **Personal Styling Market:** $5.0B em 2025 → $9.3B em 2033 (CAGR 8.85%) [Fonte](https://www.htfmarketintelligence.com/report/global-personal-styling-market)
- **Online Personal Stylist:** $2.1B em 2025 → $5.4B em 2032 (CAGR 14.2%) [Fonte](https://www.worldwidemarketreports.com/market-insights/online-personal-stylist-market-939716)

## Resultados do Teste A/B (PoC)

Para validar se as regras de moda agregam valor, foi implementado um teste A/B temporário:

- **Modo Completo:** scoring atual (60% visual + 25% cor + 15% estilo, menos 12% diversidade)
- **Modo Baseline:** apenas similaridade visual CLIP

**Resultados com 205 avaliações:**

| Modo | Média Geral | Segura | Ousada |
|---|---|---|---|
| Baseline | 4.48 | 4.59 | 4.34 |
| Completo | 4.51 | **4.80** | **4.22** |

**Conclusões:**
- Regras de moda ajudam em "Combinação Segura" (4.80 vs 4.59)
- Regras prejudicam "Combinação Ousada" (4.22 vs 4.34)
- Ajustes pós-teste: limpeza de 50 produtos com imagens duplicadas, remoção de penalidade de cor em "Ousada"

## Segunda Iteração: Harmonia de Cor por Matiz

Após o teste A/B, a paleta fixa de "Combinação Ousada" (tons terrosos) foi substituída por **harmonia de cor computacional**: o matiz de cada cor do catálogo é comparado aos matizes harmônicos (complementar e triádicos) da peça de referência. O método é versionado como `harmonia_matiz_v2` na coluna `metodo` das avaliações, permitindo comparar as novas notas com as 205 avaliações anteriores.

## Relatório Completo do Projeto

O relatório detalhado do PoC está disponível em [`RELATORIO_PROJETO.md`](RELATORIO_PROJETO.md) e [`RELATORIO_PROJETO.pdf`](RELATORIO_PROJETO.pdf).

## Limitações e Considerações

### Limitações do Sistema

- **Viés do modelo CLIP:** O modelo CLIP foi treinado em dados genéricos da internet, com tendência para estética europeia/americana. Pode não capturar bem estilos brasileiros ou regionais específicos.
- **Catálogo limitado:** A PoC utiliza apenas o catálogo da Lojas Renner. Recomendações não consideram outras lojas ou marcas.
- **Dados incompletos do catálogo:** ~18% dos produtos não possuem cor informada (tratados como tons neutros no scoring cromático) e ~21% não possuem preço (cards exibem "Preço não informado").
- **Sem contexto de ocasião:** O sistema não considera ocasião (trabalho, casual, festa), clima/estação do ano ou tipo de corpo do usuário.
- **Estilo pessoal:** Não aprende preferências individuais do usuário através de histórico de compras ou feedback detalhado.
- **Texturas complexas:** Peças com padrões muito complexos, transparências ou texturas incomuns podem ter embeddings menos precisos.

### Vieses e Privacidade

- **Dados de treinamento:** O CLIP foi treinado em dados que podem conter vieses de representação de gênero, etnia e estilo de vida.
- **Privacidade de fotos:** Fotos enviadas pelo usuário não são armazenadas permanentemente. Apenas embeddings vetoriais são gerados em memória e descartados após a recomendação.
- **Dados raspados:** O catálogo da Renner foi obtido para fins de teste/PoC. Em produção, seria necessário acordo de licenciamento ou integração oficial com APIs das lojas.

### Casos de Erro Conhecidos

- Fotos com fundo muito poluído ou peça parcialmente fora do quadro podem resultar em segmentação imprecisa.
- Peças muito deformadas (ex: roupas amassadas, em manequins) podem ter embeddings de baixa qualidade.
- Cores muito similares entre peças sugeridas podem não ser adequadamente penalizadas em todas as situações.

### Performance

- Tempos de processamento variam conforme hardware (CPU vs GPU).
- Primeira execução pode ser mais lenta devido ao carregamento do modelo CLIP.
- Recomendações são geradas em tempo real, mas não há cache de resultados para combinações repetidas.
