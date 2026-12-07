"""Human label collection UI: ground-truth text must be typed after reading EACH crop."""
import csv
import hashlib
import io
from pathlib import Path
import streamlit as st
from PIL import Image
from backend.prescription_ocr import _preprocess, _trocr_lines
from model_training.prescription.dataset_tools import DEST

ROOT=Path(__file__).resolve().parents[2]
CROPS=ROOT/'data'/'annotations'/'crops'
LABELS=ROOT/'data'/'annotations'/'labels.csv'

st.set_page_config(page_title='RxVision Annotation Lab',layout='wide')
st.title('RxVision | Handwriting Annotation Lab')
st.warning('Research only. Transcribe the EXACT visible characters. Do not rewrite, translate, guess medicines or add dosage information. Leave illegible crops unlabeled.')
st.caption('Use synthetic/de-identified images only. This tool stores selected crop images and literal labels on your computer.')
image_dir=DEST/'Prescription images.jpg'
if not image_dir.is_dir():
    st.error('Import the dataset first: see README_START_HERE.md')
    st.stop()
images=sorted(x for x in image_dir.rglob('*') if x.suffix.lower() in ('.jpg','.jpeg','.png'))
if not images:
    st.error('No images found'); st.stop()
if 'ann_index' not in st.session_state:st.session_state.ann_index=0
st.number_input('Prescription index',min_value=0,max_value=len(images)-1,key='ann_index')
file=images[st.session_state.ann_index]
st.caption(f'Image: {file.name} | {st.session_state.ann_index + 1}/{len(images)}')
with Image.open(file) as src:
    pic=src.convert('RGB')
col1,col2=st.columns([1,1])
with col1: st.image(pic,caption='Original prescription',use_container_width=True)
with col2:
    try:
        crops=_trocr_lines(_preprocess(pic))
    except ImportError:
        st.error('Install optional OCR dependencies: pip install -r requirements-prescription.txt'); st.stop()
    st.caption(f'{len(crops)} automatic crops detected (may include printed text, stamps or incorrect boundaries).')
    which=st.selectbox('Line crop to label',range(len(crops)),format_func=lambda x:f'Crop {x+1}') if crops else None
    if which is not None:
        st.image(crops[which],caption='Read ONLY this crop',use_container_width=True)
        text=st.text_input('Exact visible transcription for this crop (leave empty if unclear)',key=f'label_{file.name}_{which}')
        if st.button('Save verified transcription',disabled=not text.strip()):
            CROPS.mkdir(parents=True,exist_ok=True); LABELS.parent.mkdir(parents=True,exist_ok=True)
            crop_name=f'{file.stem}_line_{which:02d}.png'
            crop_path=CROPS/crop_name
            crops[which].save(crop_path)
            records=[]
            if LABELS.is_file():
                with LABELS.open(encoding='utf-8',newline='') as f:records=list(csv.DictReader(f))
            records=[r for r in records if r['crop_file'] != crop_name]
            records.append({'crop_file':crop_name,'source_image':file.name,'transcription':text.strip()})
            with LABELS.open('w',encoding='utf-8',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['crop_file','source_image','transcription']); writer.writeheader();writer.writerows(records)
            st.success(f'Saved to {LABELS} ({len(records)} labeled crops)')
if st.button('Next prescription'):
    st.session_state.ann_index=min(st.session_state.ann_index+1,len(images)-1)
    st.rerun()
if LABELS.exists():
    with LABELS.open(encoding='utf-8',newline='') as f: n=sum(1 for _ in csv.DictReader(f))
    st.caption(f'Current literal transcription labels: {n}')
