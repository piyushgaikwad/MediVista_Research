from backend.explainback_engine import find_results,public_quiz
from backend.nutrition_engine import hydration
from backend.rag_pipeline import index_documents,index_status

def test_ocr_test_names_not_swapped():
    results=find_results('HbA1c: 5.7 %\nGlucose: 92 mg/dL\nHematocrit: 38.3 %')
    values={x['test']:x['value'] for x in results}
    assert values['HbA1c']=='5.7' and values['Hematocrit']=='38.3'

def test_hydration_not_prescribed():
    assert hydration({})['glasses'] is None
    assert hydration({'clinician_beverage_target_ml':1600,'glass_ml':200})['glasses']==8

def test_sources_are_populated():
    assert index_documents()['documents']>=7
