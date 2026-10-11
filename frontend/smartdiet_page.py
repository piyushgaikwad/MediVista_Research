"""Drop-in SmartDiet page, invoked from MediVista's existing sidebar router."""
import json
import streamlit as st
import requests

API = 'http://127.0.0.1:8000'
CUISINES = ['Indian', 'American', 'Mexican', 'Mediterranean', 'Chinese', 'Italian', 'Middle Eastern', 'Japanese']
ALLERGENS = ['dairy', 'eggs', 'fish', 'shellfish', 'peanuts', 'tree nuts', 'soy', 'wheat', 'sesame']


def show():
    st.title('🥗 MediVista SmartDiet')
    st.caption('Culturally personalized, example meal plans · Research prototype · Not individual medical nutrition therapy')
    try:
        provider = requests.get(API + '/smartdiet/options', timeout=5).json().get('provider')
    except (requests.RequestException, ValueError):
        provider = None
    if provider == 'gemini':
        st.info('AI mode: your selections (cuisine, preference, goal, days, allergies) are sent to Google Gemini, which writes the menu. Your report text is not sent. The menu is checked against your allergies and diet type, but may still contain mistakes.')
    else:
        st.info('Select cuisine first. SmartDiet uses curated meal templates, not an LLM to invent nutrition amounts. Report observations are not diagnoses.')

    cuisine = st.selectbox('1. Choose your cuisine', CUISINES, key='sd_cuisine')
    preference = st.radio('2. Food preference', ['vegetarian', 'nonvegetarian', 'vegan'], horizontal=True, key='sd_pref')
    goal = st.selectbox('3. Nutrition goal', ['high_blood_pressure', 'balanced'], format_func=lambda x: 'High blood pressure (lower sodium)' if x=='high_blood_pressure' else 'General balanced eating')
    duration = st.select_slider('4. Days in the plan', options=[1, 3, 5, 7], value=7)
    allergies = st.multiselect('5. Food allergies (ingredient filters only)', ALLERGENS)

    with st.expander('6. Safety questions — please review', expanded=True):
        a, b = st.columns(2)
        with a:
            kidney = st.checkbox('Kidney disease or reduced kidney function', key='sd_kidney')
            heart = st.checkbox('Heart failure', key='sd_heart')
            high_k = st.checkbox('High blood potassium', key='sd_potassium')
        with b:
            fluids = st.checkbox('Clinician-prescribed fluid restriction', key='sd_fluids')
            meds = st.checkbox('Medicines requiring special potassium/fluid dietary review, or unsure', key='sd_meds')
        st.caption('If any of these are selected, this prototype will pause the automated meal plan for clinician review.')

    with st.expander('Optional water-glass calculator (only for a clinician-provided beverage target)'):
        know_target = st.checkbox('I have a beverage target prescribed by my clinician', key='sd_has_target')
        target = st.number_input('Prescribed beverages per day (mL)', min_value=100, max_value=6000, step=100, value=1600, disabled=not know_target)
        glass = st.number_input('Glass size (mL)', min_value=100, max_value=500, value=200, step=25)
        st.caption('Never infer water needs from blood pressure alone. This calculator only converts your supplied target into glasses.')

    report = st.session_state.get('report_text', '')
    if report:
        st.success('Using extracted report text already available in this MediVista session. Review OCR results first.')
    else:
        st.warning('No extracted report is available. A general example menu can still be generated from your selections.')

    if st.button('Generate sample meal plan', type='primary', use_container_width=True):
        payload = {
            'cuisine': cuisine, 'preference': preference, 'goal': goal, 'days': duration,
            'allergies': allergies, 'report_text': report[:14000],
            'kidney_disease': kidney, 'heart_failure': heart, 'high_potassium': high_k,
            'fluid_restriction': fluids, 'complex_medications': meds,
            'clinician_beverage_target_ml': int(target) if know_target else None,
            'glass_ml': int(glass),
        }
        try:
            response = requests.post(API + '/smartdiet/plan', json=payload, timeout=120)
            if not response.ok:
                try:
                    detail = response.json().get('detail', response.text)
                except ValueError:
                    detail = response.text
                raise RuntimeError(f'{response.status_code}: {detail}')
            st.session_state['sd_plan'] = response.json()
        except requests.RequestException as e:
            st.error(f'Cannot contact FastAPI at {API}. Start the backend from the original project folder. Details: {e}')
        except RuntimeError as e:
            st.error(str(e))

    result = st.session_state.get('sd_plan')
    if not result:
        return
    if result['status'] != 'sample_plan':
        st.error('Automated meal plan paused: ' + ('clinician review needed' if result['status'] == 'requires_clinician_review' else 'no compatible recipe'))
        if result['safety']:
            st.warning(result['safety'][0])
    else:
        st.subheader(f"{result['cuisine']} — {len(result['days'])}-day sample plan")
        for day in result['days']:
            with st.expander(f"Day {day['day']}", expanded=day['day']==1):
                for meal, dish in day['meals'].items():
                    st.markdown(f'**{meal.capitalize()}:** {dish}')
                    if day.get('ingredients', {}).get(meal):
                        st.caption('Ingredients: ' + ', '.join(day['ingredients'][meal]))
        st.download_button('Download meal plan JSON', json.dumps(result, indent=2), file_name='medivista_smartdiet_plan.json', mime='application/json')

    st.subheader('Hydration')
    st.write(result['hydration']['message'])
    if result['hydration']['glasses'] is not None:
        st.metric('Glass equivalents of supplied beverage target', str(result['hydration']['glasses']))

    st.subheader('Safety notes')
    for note in result['safety']:
        st.write('• ' + note)
    if result['report']['findings']:
        st.caption('Report observations: ' + ' | '.join(result['report']['findings']))
    st.caption('Guidelines: ' + ' · '.join(result.get('sources', [])))

