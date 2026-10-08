"""Reliable RAG with included references, lexical default and optional semantic ChromaDB.

Lexical mode uses a small bundled corpus with no embedding model download; use
RAG_MODE=semantic and pip install -r requirements-rag.txt for embeddings+ChromaDB.
Sources are local curated, attribution-marked texts, not clinical guidelines.
"""
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path
from collections import Counter
from backend.config import KNOWLEDGE_DIR, VECTOR_DIR, EMBEDDING_MODEL
from backend.document_loader import extract_text

CACHE_FILE = VECTOR_DIR / 'chunks.json'
STOP = {'the','is','a','are','and','or','of','for','to','what','how','does','do','in','about','my','with','it','an','that','can','be','this','on'}
def tokenize(text):
    return [s for s in re.findall(r'[a-z0-9]+',text.lower()) if s not in STOP]

def chunk(text, size=1100, overlap=150):
    if not text.strip(): return []
    chunks=[]; start=0
    while start < len(text):
        end=min(len(text),start+size)
        if end<len(text):
            boundary=text.rfind(' ',start+size//2,end)
            if boundary>start: end=boundary
        chunks.append(text[start:end].strip())
        if end == len(text): break
        start=max(start+1,end-overlap)
    return [x for x in chunks if len(x)>30]

def read_sources():
    result=[]
    for path in sorted(KNOWLEDGE_DIR.glob('*')):
        if not path.is_file() or path.suffix.lower() not in {'.txt','.pdf'} or path.stat().st_size > 10_000_000:
            continue
        if path.name.upper().startswith('README') or path.name=='START_HERE.txt': continue
        try:
            text=extract_text(path.read_bytes(),path.suffix)
            for n, paragraph in enumerate(chunk(text)):
                result.append({'id':f'{path.name}:{n}', 'text':paragraph, 'source':path.name})
        except (OSError, ValueError):
            continue
    return result

def mode():
    return os.getenv('RAG_MODE','lexical').lower()

def _semantic_collection():
    try:
        import chromadb
    except ImportError as exc:
        raise RuntimeError('For RAG_MODE=semantic install: pip install -r requirements-rag.txt') from exc
    VECTOR_DIR.mkdir(parents=True,exist_ok=True)
    return chromadb.PersistentClient(path=str(VECTOR_DIR/'chroma')).get_or_create_collection('medivista_references')

@lru_cache(maxsize=1)
def _embedder():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError('Install requirements-rag.txt for Hugging Face embeddings') from exc
    return SentenceTransformer(EMBEDDING_MODEL)

def index_documents():
    chunks=read_sources()
    if not chunks:
        return {'indexed_chunks':0,'documents':0,'message':'No readable PDF/TXT documents in data/knowledge.'}
    VECTOR_DIR.mkdir(parents=True,exist_ok=True)
    CACHE_FILE.write_text(json.dumps(chunks,ensure_ascii=False),encoding='utf-8')
    if mode()=='semantic':
        c=_semantic_collection()
        ids=c.get(include=[]).get('ids',[])
        if ids: c.delete(ids=ids)
        for i in range(0,len(chunks),64):
            group=chunks[i:i+64]
            embeddings=_embedder().encode([r['text'] for r in group],normalize_embeddings=True).tolist()
            c.upsert(ids=[r['id'] for r in group],documents=[r['text'] for r in group],metadatas=[{'source':r['source']} for r in group],embeddings=embeddings)
    return {'indexed_chunks':len(chunks),'documents':len(set(x['source'] for x in chunks)),'mode':mode()}

def _load_index():
    if not CACHE_FILE.exists(): index_documents()
    if not CACHE_FILE.exists(): return []
    try: return json.loads(CACHE_FILE.read_text(encoding='utf-8'))
    except (ValueError,OSError): return []

def index_status():
    rows=_load_index()
    return {'indexed_chunks':len(rows),'documents':len(set(x['source'] for x in rows)),'mode':mode()}

def retrieve(question,k=4):
    rows=_load_index()
    if not rows: return []
    if mode()=='semantic':
        c=_semantic_collection()
        if c.count()==0: index_documents()
        v=_embedder().encode([question],normalize_embeddings=True).tolist()
        r=c.query(query_embeddings=v,n_results=min(k,c.count()),include=['documents','metadatas','distances'])
        return [{'text':t,'source':m['source'],'distance':round(float(d),3)} for t,m,d in zip(r['documents'][0],r['metadatas'][0],r['distances'][0])]
    # Small-corpus lexical relevance score. Not equivalent to embedding similarity.
    q=set(tokenize(question)); n=len(rows)
    df=Counter()
    docsets=[]
    for row in rows:
        tokens=set(tokenize(row['text'])); docsets.append(tokens);df.update(tokens)
    ranking=[]
    for row,tokens in zip(rows,docsets):
        overlap=q & tokens
        score=sum(math.log(1+(n+1)/(df[t]+1)) for t in overlap)
        if score>0: ranking.append((score,row))
    ranking.sort(key=lambda a:a[0],reverse=True)
    return [dict(text=r['text'],source=r['source'],distance=round(1/(1+score),3)) for score,r in ranking[:k]]

