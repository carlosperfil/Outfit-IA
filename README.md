# Outfit IA

Aplicação de recomendação de looks baseada em embeddings visuais do modelo CLIP.

## Estrutura

- `data/raw/`: CSVs brutos do catálogo.
- `data/processed/`: catálogo consolidado e embeddings.
- `src/01_consolidar_dados.py`: consolida os CSVs brutos.
- `src/02_vetorizar_catalogo.py`: gera os embeddings das imagens.
- `src/03_mecanismo_recomendacao.py`: executa um teste de recomendação.
- `src/auditar_catalogo.py`: auditoria automatizada de integridade do catálogo e embeddings.
- `app.py`: interface Streamlit.
- `DOSSIE_TECNICO.md`: dossiê técnico e acadêmico completo para a banca examinadora.

Na interface, a fonte `Adicionar foto` permite tirar uma foto em tela
cheia pelo celular ou selecionar uma imagem existente.
Após a captura, selecione a peça de foco; somente a metade correspondente será
enviada ao CLIP. O mesmo fluxo de seleção está disponível para fotos enviadas.
Também é possível escolher entre `Combinação Segura`, com cores neutras, e
`Combinação Ousada`, com cores de maior contraste. A paleta é aplicada ao
catálogo antes da escolha visual do CLIP.

Para aprimorar as recomendações, a aplicação remove o fundo da foto (rembg / U2-Net) e recorta a peça antes da análise. Em seguida, aplica **Fusão Multimodal (Composed Image Retrieval)** combinando o embedding da imagem (75%) com o embedding textual da intenção de estilo selecionada (25%) no espaço latente de 512D do CLIP.

A seleção final combina 60% de similaridade multimodal do CLIP, 25% de compatibilidade de cor e 15% de compatibilidade de estilo, com penalização (-12%) para evitar repetição cromática entre as peças sugeridas. Além disso, cada card de categoria disponibiliza um botão `Ver alternativa` que permite navegar ciclicamente pelo Top-5 de melhores peças ranqueadas pela IA.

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
