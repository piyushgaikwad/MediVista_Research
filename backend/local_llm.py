"""Ollama local generation. Does not send reports to any external provider."""
import requests
from backend.config import OLLAMA_URL, OLLAMA_MODEL

def available():
    try:
        r=requests.get(OLLAMA_URL+'/api/tags',timeout=3)
        return r.ok and any(m.get('name')==OLLAMA_MODEL or m.get('name','').split(':')[0]==OLLAMA_MODEL.split(':')[0] for m in r.json().get('models',[]))
    except (requests.RequestException,ValueError): return False

def generate(system,user,max_tokens=650,fmt=None,model=None):
    try:
        r=requests.post(OLLAMA_URL+'/api/chat',json={
            'model':model or OLLAMA_MODEL,'stream':False,'keep_alive':'20m',
            'options':{'temperature':0.1,'num_ctx':8192,'num_predict':max_tokens},
            'messages':[{'role':'system','content':system},{'role':'user','content':user}],**({'format':fmt} if fmt else {})},timeout=(5,240))
        r.raise_for_status()
        result=r.json()['message']['content'].strip()
        if not result: raise RuntimeError('The local model returned no text.')
        return result
    except (requests.RequestException,ValueError,KeyError) as exc:
        raise RuntimeError('Ollama is unavailable. Run ollama serve and ollama pull llama3.2:3b; check the backend terminal.') from exc

