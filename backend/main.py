import io, json, os, sqlite3, threading
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from transformers import CLIPModel, CLIPProcessor

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "social_finder.sqlite3"
MODEL_ID = os.getenv("MODEL_ID", "openai/clip-vit-base-patch32")
MAX_BYTES = 10 * 1024 * 1024
_model = _processor = None
_model_lock = threading.Lock()
app = FastAPI(title="Social Finder AI API", version="1.0.0")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            image_url TEXT NOT NULL, source_url TEXT, embedding TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")

def get_model():
    global _model, _processor
    if _model is None:
        with _model_lock:
            if _model is None:
                _processor = CLIPProcessor.from_pretrained(MODEL_ID)
                _model = CLIPModel.from_pretrained(MODEL_ID)
                _model.eval()
    return _model, _processor

def embed_image(raw: bytes):
    import torch
    try:
        image = Image.open(io.BytesIO(raw)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="O arquivo enviado não é uma imagem válida.")
    model, processor = get_model()
    inputs = processor(images=image, return_tensors="pt")
    with torch.inference_mode():
        vector = model.get_image_features(**inputs)
        vector = vector / vector.norm(p=2, dim=-1, keepdim=True)
    return vector[0].cpu().tolist()

@app.on_event("startup")
def startup():
    init_db()

@app.get("/api/health")
def health():
    with db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM images").fetchone()[0]
    return {"status":"ok","model":MODEL_ID,"indexed_images":count,"model_loaded":_model is not None}

@app.post("/api/search")
async def search(image: UploadFile = File(...), limit: int = Form(12)):
    if image.content_type not in ("image/jpeg","image/png","image/webp"):
        raise HTTPException(status_code=415, detail="Envie JPG, PNG ou WEBP.")
    raw = await image.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="A imagem ultrapassa 10 MB.")
    query = embed_image(raw)
    limit = max(1, min(limit, 30))
    matches = []
    with db() as conn:
        rows = conn.execute("SELECT id,title,image_url,source_url,embedding FROM images").fetchall()
    for row in rows:
        try:
            candidate = json.loads(row["embedding"])
            score = sum(a*b for a,b in zip(query,candidate))
            matches.append({"id":row["id"],"title":row["title"],"image_url":row["image_url"],"source_url":row["source_url"],"similarity":round(float(score),4)})
        except (ValueError, TypeError):
            continue
    matches.sort(key=lambda item:item["similarity"], reverse=True)
    return {"message":f"Análise concluída. {len(matches[:limit])} correspondência(s) na base indexada.","results":matches[:limit]}

@app.post("/api/admin/index")
async def index_image(image: UploadFile = File(...), title: str = Form(...),
    image_url: str = Form(...), source_url: Optional[str] = Form(None),
    x_admin_token: Optional[str] = Header(None)):
    token = os.getenv("ADMIN_TOKEN")
    if not token or x_admin_token != token:
        raise HTTPException(status_code=403, detail="Acesso administrativo não autorizado.")
    if image.content_type not in ("image/jpeg","image/png","image/webp"):
        raise HTTPException(status_code=415, detail="Formato de imagem não aceito.")
    raw = await image.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="A imagem ultrapassa 10 MB.")
    vector = embed_image(raw)
    with db() as conn:
        cur = conn.execute("INSERT INTO images(title,image_url,source_url,embedding) VALUES(?,?,?,?)",
            (title[:180],image_url[:1000],source_url[:1000] if source_url else None,json.dumps(vector)))
        image_id = cur.lastrowid
    return {"status":"indexed","id":image_id,"title":title[:180]}

@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")
