# -*- coding: utf-8 -*-
"""
local-rag-api —— 本地知识库检索服务（RAGFlow 兼容）

实现 RAGFlow 的一部分 /api/v1/* HTTP 接口，使 xiaozhi 智控台(manager-api) 现成的
RAGFlow 适配器，以及 xiaozhi-server 现成的 search_from_ragflow 插件，都能无缝指向本服务，
从而实现「零改动」的本地知识库问答。

技术栈：
  - FastAPI + Uvicorn
  - fastembed + BAAI/bge-small-zh-v1.5（ONNX，纯 CPU 本地嵌入）
  - SQLite 存元数据 + numpy 向量 BLOB，余弦相似度召回（无需向量数据库/Redis/Docker）

启动： python main.py   （或在 start-all.bat 中由 conda 环境 local-rag-api 拉起）
"""

import io
import logging
import os
import sys
import time
import uuid
from pathlib import Path

import numpy as np
import yaml
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

# ---------------------------------------------------------------------------
# 日志 & 控制台编码（Windows GBK 控制台兼容：强制 UTF-8 输出，避免中文/emoji 崩溃）
# ---------------------------------------------------------------------------
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)

log = logging.getLogger("local-rag")

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "data" / ".local-rag.yaml"


def _load_config() -> dict:
    cfg = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    return cfg


_CFG = _load_config()

SERVER = _CFG.get("server", {})
RAG = _CFG.get("rag", {})
STORAGE = _CFG.get("storage", {})

HOST = SERVER.get("host", "0.0.0.0")
PORT = int(SERVER.get("port", 8030))
API_KEY = RAG.get("api_key", "")
EMBED_MODEL = RAG.get("embed_model", "BAAI/bge-small-zh-v1.5")
CHUNK_SIZE = int(RAG.get("chunk_size", 500))
CHUNK_OVERLAP = int(RAG.get("chunk_overlap", 50))
TOP_K = int(RAG.get("top_k", 5))

DB_PATH = BASE_DIR / STORAGE.get("db_path", "data/local-rag.db")
MODELS_DIR = BASE_DIR / STORAGE.get("models_dir", "models")

# ---------------------------------------------------------------------------
# 数据层（SQLite）
# ---------------------------------------------------------------------------
import sqlite3


def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS datasets (
            id TEXT PRIMARY KEY,
            name TEXT,
            description TEXT,
            avatar TEXT,
            embedding_model TEXT,
            permission TEXT,
            chunk_method TEXT,
            parser_config TEXT,
            created_at INTEGER,
            updated_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            dataset_id TEXT,
            name TEXT,
            type TEXT,
            size INTEGER,
            status TEXT,
            run TEXT,
            progress REAL,
            progress_msg TEXT,
            chunk_method TEXT,
            source_type TEXT,
            token_count INTEGER,
            chunk_count INTEGER,
            created_at INTEGER,
            updated_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            document_id TEXT,
            dataset_id TEXT,
            content TEXT,
            embedding BLOB,
            available INTEGER,
            created_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_doc_dataset ON documents(dataset_id);
        CREATE INDEX IF NOT EXISTS idx_chunk_dataset ON chunks(dataset_id);
        CREATE INDEX IF NOT EXISTS idx_chunk_doc ON chunks(document_id);
        """
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# 嵌入层（fastembed，懒加载）
# ---------------------------------------------------------------------------
_embed_model = None


def get_embedder():
    global _embed_model
    if _embed_model is None:
        log.info("加载嵌入模型: %s (首次加载可能稍慢)", EMBED_MODEL)
        from fastembed import TextEmbedding

        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        t0 = time.time()
        _embed_model = TextEmbedding(model_name=EMBED_MODEL, cache_dir=str(MODELS_DIR))
        log.info("嵌入模型加载完成, 耗时 %.1fs", time.time() - t0)
    return _embed_model


def _normalize(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32)
    n = np.linalg.norm(vec)
    return vec / n if n > 1e-8 else vec


def embed_texts(texts):
    vecs = np.vstack([_normalize(v) for v in get_embedder().embed(list(texts))])
    return vecs.astype(np.float32)


# ---------------------------------------------------------------------------
# 文本提取 & 切片
# ---------------------------------------------------------------------------
def extract_text(filename: str, data: bytes) -> str:
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if suffix == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)

    if suffix == "docx":
        import docx

        doc = docx.Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        # 顺带提取表格文本
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    parts.append(cell.text)
        return "\n".join(parts)

    # 文本类文件：按 UTF-8 -> GBK 顺序尝试解码
    for enc in ("utf-8", "utf-8-sig", "gbk"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chunks = []
    cur = ""
    for para in paras:
        while len(para) > size:
            chunks.append(para[:size])
            if 0 < overlap < size:
                para = para[size - overlap:]
            else:
                para = para[size:]
        if not cur:
            cur = para
        elif len(cur) + 1 + len(para) <= size:
            cur = cur + "\n" + para
        else:
            if cur:
                chunks.append(cur)
            cur = para
    if cur:
        chunks.append(cur)
    return [c for c in chunks if c.strip()]


# ---------------------------------------------------------------------------
# FastAPI 应用与鉴权
# ---------------------------------------------------------------------------
app = FastAPI(title="local-rag-api", version="1.0.0")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _ensure_auth(request: Request):
    auth = request.headers.get("authorization", "")
    token = auth[len("Bearer "):].strip() if auth.lower().startswith("bearer ") else ""
    if API_KEY and token != API_KEY:
        raise HTTPException(status_code=401, detail="invalid api key")


def ok(data=None):
    return {"code": 0, "data": data if data is not None else {}}


def _dataset_vo(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "avatar": row["avatar"] or "",
        "description": row["description"] or "",
        "embedding_model": row["embedding_model"] or EMBED_MODEL,
        "permission": row["permission"] or "me",
        "chunk_method": row["chunk_method"] or "naive",
        "chunk_count": _count_chunks(row["id"]),
        "document_count": _count_docs(row["id"]),
        "create_time": row["created_at"],
        "update_time": row["updated_at"],
    }


def _doc_vo(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "dataset_id": row["dataset_id"],
        "type": row["type"] or "",
        "suffix": row["type"] or "",
        "size": row["size"] or 0,
        "status": row["status"] or "1",
        "run": row["run"] or "DONE",
        "progress": row["progress"] if row["progress"] is not None else 1.0,
        "progress_msg": row["progress_msg"] or "",
        "chunk_method": row["chunk_method"] or "naive",
        "source_type": row["source_type"] or "local",
        "token_count": row["token_count"] or 0,
        "chunk_count": row["chunk_count"] or 0,
        "create_time": row["created_at"],
        "update_time": row["updated_at"],
    }


def _count_docs(dataset_id: str) -> int:
    conn = get_conn()
    n = conn.execute(
        "SELECT COUNT(*) c FROM documents WHERE dataset_id = ?", (dataset_id,)
    ).fetchone()["c"]
    conn.close()
    return n


def _count_chunks(dataset_id: str) -> int:
    conn = get_conn()
    n = conn.execute(
        "SELECT COUNT(*) c FROM chunks WHERE dataset_id = ?", (dataset_id,)
    ).fetchone()["c"]
    conn.close()
    return n


# ---------------------------------------------------------------------------
# 路由（RAGFlow 兼容）
# ---------------------------------------------------------------------------
@app.get("/")
def root():
    return {"service": "local-rag-api", "ragflow_compatible": True, "port": PORT}


@app.get("/api/v1/health")
def health(request: Request):
    _ensure_auth(request)
    return ok({"status": "healthy"})


@app.post("/api/v1/datasets")
async def create_dataset(request: Request):
    _ensure_auth(request)
    body = await request.json()
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")

    ds_id = uuid.uuid4().hex
    now = _now_ms()
    conn = get_conn()
    conn.execute(
        """INSERT INTO datasets
           (id, name, description, avatar, embedding_model, permission, chunk_method, parser_config, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            ds_id,
            name,
            body.get("description") or "",
            body.get("avatar") or "",
            body.get("embedding_model") or EMBED_MODEL,
            body.get("permission") or "me",
            body.get("chunk_method") or "naive",
            str(body.get("parser_config") or ""),
            now,
            now,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM datasets WHERE id = ?", (ds_id,)).fetchone()
    conn.close()
    log.info("创建知识库: id=%s name=%s", ds_id, name)
    return ok(_dataset_vo(row))


@app.get("/api/v1/datasets")
def list_datasets(request: Request):
    _ensure_auth(request)
    ds_id = request.query_params.get("id")
    conn = get_conn()
    if ds_id:
        rows = conn.execute("SELECT * FROM datasets WHERE id = ?", (ds_id,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM datasets ORDER BY created_at DESC").fetchall()
    conn.close()
    return ok([_dataset_vo(r) for r in rows])


@app.put("/api/v1/datasets/{dataset_id}")
async def update_dataset(dataset_id: str, request: Request):
    _ensure_auth(request)
    body = await request.json()
    conn = get_conn()
    row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="dataset not found")

    fields = {
        "name": body.get("name", row["name"]),
        "description": body.get("description", row["description"]),
        "avatar": body.get("avatar", row["avatar"]),
        "embedding_model": body.get("embedding_model", row["embedding_model"]),
        "permission": body.get("permission", row["permission"]),
        "chunk_method": body.get("chunk_method", row["chunk_method"]),
        "updated_at": _now_ms(),
    }
    conn.execute(
        """UPDATE datasets SET name=?, description=?, avatar=?, embedding_model=?,
           permission=?, chunk_method=?, updated_at=? WHERE id=?""",
        (
            fields["name"],
            fields["description"],
            fields["avatar"],
            fields["embedding_model"],
            fields["permission"],
            fields["chunk_method"],
            fields["updated_at"],
            dataset_id,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
    conn.close()
    return ok(_dataset_vo(row))


@app.delete("/api/v1/datasets")
async def delete_datasets(request: Request):
    _ensure_auth(request)
    body = await request.json()
    ids = body.get("ids") or []
    conn = get_conn()
    success = 0
    for ds_id in ids:
        conn.execute("DELETE FROM chunks WHERE dataset_id = ?", (ds_id,))
        conn.execute("DELETE FROM documents WHERE dataset_id = ?", (ds_id,))
        cur = conn.execute("DELETE FROM datasets WHERE id = ?", (ds_id,))
        success += cur.rowcount
    conn.commit()
    conn.close()
    log.info("批量删除知识库: %s", ids)
    return ok({"success_count": success, "errors": []})


@app.post("/api/v1/datasets/{dataset_id}/documents")
async def upload_document(
    dataset_id: str,
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(None),
):
    _ensure_auth(request)
    conn = get_conn()
    ds = conn.execute("SELECT id FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
    conn.close()
    if not ds:
        raise HTTPException(status_code=404, detail="dataset not found")

    data = await file.read()
    fname = (name or file.filename or "document.txt").strip()
    suffix = fname.rsplit(".", 1)[-1].lower() if "." in fname else "txt"

    log.info("上传文档: dataset=%s name=%s size=%d", dataset_id, fname, len(data))
    try:
        text = extract_text(fname, data)
    except Exception as e:
        log.exception("文档解析失败")
        raise HTTPException(status_code=400, detail=f"parse failed: {e}")

    chunks = chunk_text(text)
    if not chunks:
        chunks = [text[:CHUNK_SIZE]] if text.strip() else []

    doc_id = uuid.uuid4().hex
    now = _now_ms()

    # 嵌入并写 chunks
    conn = get_conn()
    conn.execute(
        """INSERT INTO documents
           (id, dataset_id, name, type, size, status, run, progress, progress_msg,
            chunk_method, source_type, token_count, chunk_count, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            doc_id,
            dataset_id,
            fname,
            suffix,
            len(data),
            "1",
            "RUNNING",
            0.0,
            "",
            "naive",
            "local",
            len(text),
            len(chunks),
            now,
            now,
        ),
    )
    conn.commit()

    if chunks:
        vecs = embed_texts(chunks)
        rows = [
            (
                uuid.uuid4().hex,
                doc_id,
                dataset_id,
                c,
                vecs[i].tobytes(),
                1,
                now,
            )
            for i, c in enumerate(chunks)
        ]
        conn.executemany(
            "INSERT INTO chunks (id, document_id, dataset_id, content, embedding, available, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            rows,
        )

    conn.execute(
        "UPDATE documents SET run='DONE', progress=1.0 WHERE id = ?", (doc_id,)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    conn.close()

    log.info("文档解析完成: doc=%s chunks=%d", doc_id, len(chunks))
    return ok(_doc_vo(row))


@app.get("/api/v1/datasets/{dataset_id}/documents")
def list_documents(dataset_id: str, request: Request):
    _ensure_auth(request)
    q = request.query_params
    where = ["dataset_id = ?"]
    args = [dataset_id]
    if q.get("id"):
        where.append("id = ?")
        args.append(q.get("id"))
    if q.get("name"):
        where.append("name = ?")
        args.append(q.get("name"))
    if q.get("keywords"):
        where.append("name LIKE ?")
        args.append(f"%{q.get('keywords')}%")

    page = int(q.get("page", 1) or 1)
    page_size = int(q.get("page_size", 30) or 30)

    conn = get_conn()
    total = conn.execute(
        f"SELECT COUNT(*) c FROM documents WHERE {' AND '.join(where)}", args
    ).fetchone()["c"]
    rows = conn.execute(
        f"SELECT * FROM documents WHERE {' AND '.join(where)} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        args + [page_size, (page - 1) * page_size],
    ).fetchall()
    conn.close()
    return ok({"docs": [_doc_vo(r) for r in rows], "total": total})


@app.delete("/api/v1/datasets/{dataset_id}/documents")
async def delete_documents(dataset_id: str, request: Request):
    _ensure_auth(request)
    body = await request.json()
    ids = body.get("ids") or []
    conn = get_conn()
    for doc_id in ids:
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
        conn.execute(
            "DELETE FROM documents WHERE id = ? AND dataset_id = ?", (doc_id, dataset_id)
        )
    conn.commit()
    conn.close()
    return ok({"success_count": len(ids), "errors": []})


@app.post("/api/v1/datasets/{dataset_id}/chunks")
async def parse_documents(dataset_id: str, request: Request):
    _ensure_auth(request)
    # 本服务在 upload 时已同步完成解析（chunks 已写入），此处幂等返回成功
    body = await request.json()
    ids = body.get("document_ids") or []
    conn = get_conn()
    for doc_id in ids:
        conn.execute(
            "UPDATE documents SET run='DONE', progress=1.0 WHERE id = ? AND dataset_id = ?",
            (doc_id, dataset_id),
        )
    conn.commit()
    conn.close()
    return ok()


@app.get("/api/v1/datasets/{dataset_id}/documents/{document_id}/chunks")
def list_chunks(dataset_id: str, document_id: str, request: Request):
    _ensure_auth(request)
    q = request.query_params
    page = int(q.get("page", 1) or 1)
    page_size = int(q.get("page_size", 30) or 30)

    conn = get_conn()
    total = conn.execute(
        "SELECT COUNT(*) c FROM chunks WHERE document_id = ?", (document_id,)
    ).fetchone()["c"]
    rows = conn.execute(
        "SELECT * FROM chunks WHERE document_id = ? ORDER BY created_at LIMIT ? OFFSET ?",
        (document_id, page_size, (page - 1) * page_size),
    ).fetchall()
    doc = conn.execute(
        "SELECT * FROM documents WHERE id = ?", (document_id,)
    ).fetchone()
    conn.close()

    chunk_vos = [
        {
            "id": r["id"],
            "content": r["content"],
            "document_id": r["document_id"],
            "dataset_id": r["dataset_id"],
            "available": bool(r["available"]),
        }
        for r in rows
    ]
    return ok(
        {
            "chunks": chunk_vos,
            "doc": _doc_vo(doc) if doc else {},
            "total": total,
        }
    )


@app.post("/api/v1/retrieval")
async def retrieval(request: Request):
    _ensure_auth(request)
    body = await request.json()
    question = (body.get("question") or "").strip()
    dataset_ids = body.get("dataset_ids") or []
    document_ids = body.get("document_ids") or []
    top_k = int(body.get("top_k") or TOP_K)
    threshold = body.get("similarity_threshold")
    threshold = float(threshold) if threshold is not None else 0.0

    if not question:
        raise HTTPException(status_code=400, detail="question is required")

    conn = get_conn()
    where = ["c.available = 1"]
    args = []
    if dataset_ids:
        where.append("c.dataset_id IN (%s)" % ",".join("?" * len(dataset_ids)))
        args.extend(dataset_ids)
    if document_ids:
        where.append("c.document_id IN (%s)" % ",".join("?" * len(document_ids)))
        args.extend(document_ids)

    rows = conn.execute(
        "SELECT c.id, c.document_id, c.dataset_id, c.content, c.embedding, d.name AS document_name "
        f"FROM chunks c LEFT JOIN documents d ON c.document_id = d.id WHERE {' AND '.join(where)}",
        args,
    ).fetchall()
    conn.close()

    if not rows:
        return ok({"chunks": [], "doc_aggs": [], "total": 0})

    log.info("召回: question=%s datasets=%s chunks_total=%d", question[:40], dataset_ids, len(rows))

    query_vec = embed_texts([question])[0]
    mat = np.vstack(
        [np.frombuffer(r["embedding"], dtype=np.float32) for r in rows]
    )
    scores = mat @ query_vec

    order = np.argsort(-scores)
    hits = []
    for idx in order:
        s = float(scores[idx])
        if s < threshold:
            continue
        r = rows[idx]
        hits.append(
            {
                "id": r["id"],
                "content": r["content"],
                "document_id": r["document_id"],
                "dataset_id": r["dataset_id"],
                "document_name": r["document_name"] or "",
                "similarity": s,
                "vector_similarity": s,
            }
        )
        if len(hits) >= top_k:
            break

    return ok({"chunks": hits, "doc_aggs": [], "total": len(hits)})


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def main():
    init_db()
    log.info("local-rag-api 启动, 端口 %d (RAGFlow 兼容)", PORT)
    log.info("API key: %s", API_KEY)
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()