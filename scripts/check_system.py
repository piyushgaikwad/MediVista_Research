"""Run from repository root: python scripts/check_system.py"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import requests
from backend.main import app
from backend.rag_pipeline import index_status
print('Repository backend import: OK')
print('Registered routes:')
for route in app.routes:
    if hasattr(route,'path') and not route.path.startswith('/openapi'):
        print(' ',route.path)
print('Knowledge:',json.dumps(index_status()))
for url in ['http://127.0.0.1:11434/api/tags','http://127.0.0.1:8000/health']:
    try: print(url,requests.get(url,timeout=3).status_code)
    except requests.RequestException: print(url,'OFFLINE')

