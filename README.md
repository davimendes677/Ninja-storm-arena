# Social Finder AI

Aplicativo web com API própria para pesquisa de semelhança visual em uma base de imagens pública e autorizada.

## Arquitetura
- Interface web responsiva servida pelo backend.
- API FastAPI em backend/main.py.
- Modelo visual CLIP (openai/clip-vit-base-patch32) carregado no servidor.
- Embeddings normalizados armazenados em SQLite.
- A imagem enviada para consulta é processada em memória e não é armazenada.
- Endpoint administrativo protegido por ADMIN_TOKEN para cadastrar imagens autorizadas.

## Executar localmente
Requer Python 3.11+ e ambiente com suporte a PyTorch.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ADMIN_TOKEN="troque-por-um-segredo-forte"
uvicorn backend.main:app --reload
```
Abra http://localhost:8000. A primeira pesquisa baixa o modelo do Hugging Face e pode demorar.

## Endpoints
- GET /api/health: status do servidor e quantidade de imagens indexadas.
- POST /api/search: recebe o campo multipart image e retorna até 12 correspondências.
- POST /api/admin/index: cadastra imagem autorizada. Exige header X-Admin-Token e campos image, title, image_url e opcionalmente source_url.

Exemplo de cadastro administrativo:
```bash
curl -X POST http://localhost:8000/api/admin/index -H "X-Admin-Token: $ADMIN_TOKEN" -F "image=@imagem.jpg" -F "title=Exemplo autorizado" -F "image_url=https://seu-dominio/imagens/exemplo.jpg" -F "source_url=https://site-publico/exemplo"
```

## Deploy
render.yaml descreve um serviço Docker no Render com disco persistente. Crie o serviço a partir deste repositório e configure um segredo forte para ADMIN_TOKEN. A hospedagem precisa oferecer memória suficiente para PyTorch e Transformers. GitHub Pages não executa este backend Python.

## Privacidade e limites
O sistema compara características visuais gerais das imagens cadastradas. Não implementa reconhecimento facial, identificação biométrica, descoberta de identidade ou acesso a contas privadas. Só indexe imagens que você tenha autorização para armazenar e disponibilizar. A pesquisa não consulta automaticamente Instagram, TikTok, Facebook ou outras redes sociais.
