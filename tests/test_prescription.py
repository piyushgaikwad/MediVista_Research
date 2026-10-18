from fastapi.testclient import TestClient
from backend.main import app
from backend.medicine_verifier import verified_information
from backend.prescription_parser import review_transcription

client=TestClient(app)

def test_prescription_routes_registered():
    paths={getattr(r,'path',None) for r in app.routes}
    assert {'/prescription/extract','/prescription/verify','/prescription/status','/prescription/rxnorm-lookup'}<=paths

def test_requires_human_confirmation():
    x=client.post('/prescription/verify',json={'medicine_name':'Metformin','confirmed_with_pharmacist_or_prescriber':False})
    assert x.status_code==200 and x.json()['status']=='requires_manual_confirmation'

def test_unknown_name_without_ai_gets_default_card_not_a_guess():
    x=verified_information('metformn',True)
    assert x['status']=='default_card' and 'medicine' not in x

def test_confirmed_known_source():
    x=client.post('/prescription/verify',json={'medicine_name':'Metformin','confirmed_with_pharmacist_or_prescriber':True})
    assert x.json()['status']=='educational_information'
    assert x.json()['medicine']['source'].startswith('https://medlineplus.gov/')

def test_parser_never_confirms():
    x=review_transcription('Metformin 500 mg\nAmlodipine 5 mg\n')
    assert all(l['status']=='unverified_ocr' for l in x['lines'])

def test_rxnorm_requires_consent():
    x=client.post('/prescription/rxnorm-lookup',json={'medicine_name':'metformin','consent_external_lookup':False})
    assert x.json()['status']=='consent_required'

def test_ocr_rejects_bad_suffix():
    x=client.post('/prescription/extract',files={'file':('notes.txt',b'abc','text/plain')})
    assert x.status_code==400

def test_ocr_route_with_mock(monkeypatch):
    from backend import prescription_api
    monkeypatch.setattr(prescription_api,'transcribe',lambda data,suffix,mode:{'text':'Metformin 500 mg','pages':1,'ocr_engine':mode})
    x=client.post('/prescription/extract',files={'file':('mock.png',b'not a real image','image/png')})
    assert x.status_code==200 and x.json()['review']['lines'][0]['status']=='unverified_ocr'


def test_translation_needs_confirmed_supported_name():
    x=client.post('/prescription/translate',json={'medicine_name':'metformin','language':'Hindi','confirmed_with_pharmacist_or_prescriber':False})
    assert x.status_code==400

def test_translation_known_english_does_not_call_llm():
    x=client.post('/prescription/translate',json={'medicine_name':'amlodipine','language':'English','confirmed_with_pharmacist_or_prescriber':True})
    assert x.status_code==200 and x.json()['source'].startswith('https://medlineplus.gov/')

def test_translation_hindi_mock(monkeypatch):
    from backend import local_llm
    monkeypatch.setattr(local_llm,'generate',lambda system,user:'Hindi example')
    x=client.post('/prescription/translate',json={'medicine_name':'metformin','language':'Hindi','confirmed_with_pharmacist_or_prescriber':True})
    assert x.status_code==200 and x.json()['explanation']=='Hindi example'

