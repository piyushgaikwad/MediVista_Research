from fastapi.testclient import TestClient
from backend.main import app

client=TestClient(app)

def test_route_completeness():
    routes={(r.path,tuple(sorted(r.methods or []))) for r in app.routes if hasattr(r,'path')}
    for path in ['/health','/extract','/summarize','/index','/chat','/explain-simple','/explainback/quiz','/explainback/check','/smartdiet/options','/smartdiet/plan','/model-lab/status','/model-lab/generate']:
        assert any(p==path for p,_ in routes),path

def test_health_and_options():
    r=client.get('/health');assert r.status_code==200
    assert r.json()['knowledge']['documents']>=7
    r=client.get('/smartdiet/options');assert r.status_code==200
    assert 'Indian' in r.json()['cuisines'] and 'Mexican' in r.json()['cuisines']

def test_explain_simple_request_contract(monkeypatch):
    from backend import simple_explanation_api as module
    monkeypatch.setattr(module,'generate',lambda *args, **kw:'Hindi demonstration output')
    r=client.post('/explain-simple',json={'text':'HbA1c 5.7%','language':'Hindi'})
    assert r.status_code==200,r.text
    assert r.json()['explanation']=='Hindi demonstration output'

def test_explainback():
    text='HbA1c: 5.7 %\nGlucose: 92 mg/dL'
    quiz=client.post('/explainback/quiz',json={'text':text});assert quiz.status_code==200
    assert quiz.json()['questions']
    q=quiz.json()['questions'][0]
    result=client.post('/explainback/check',json={'text':text,'question_id':q['id'],'choice_index':0})
    assert result.status_code==200 and isinstance(result.json()['correct'],bool)

def test_index_and_retrieve():
    from backend.rag_pipeline import index_documents,retrieve
    result=index_documents();assert result['documents']>=7
    matches=retrieve('What is HbA1c?',3)
    assert matches and any('hba1c' in m['text'].lower() for m in matches)

def test_smartdiet():
    r=client.post('/smartdiet/plan',json={'cuisine':'Mexican','preference':'vegetarian','days':3})
    assert r.status_code==200,r.text
    assert r.json()['status']=='sample_plan' and len(r.json()['days'])==3
    r=client.post('/smartdiet/plan',json={'kidney_disease':True})
    assert r.json()['status']=='requires_clinician_review'

def test_missing_model_checkpoint_is_safe():
    r=client.get('/model-lab/status');assert r.status_code==200
    assert 'checkpoint_available' in r.json()

