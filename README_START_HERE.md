# MediVista — Complete project + RxVision handwriting research pipeline

This ZIP is a **fresh full-project copy** of the existing MediVista features: dashboard, RAG medical chat, reports, ExplainBack, Model Lab, SmartDiet, Knowledge Base, and RxVision. RxVision includes a **separate** annotation/training workflow. Your 600 prescription images and 602 CSV labels are on **your Mac** and are **not included in this ZIP**. The `--copy-images` command imports them into the fresh project.

## 1. Start a NEW project (do not overwrite the old one)

Extract into `~/Desktop/Final Project/` and open the `MediVista_RxVision_Research` folder in VS Code.

```bash
cd "$HOME/Desktop/Final Project/MediVista_RxVision_Research"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
brew install tesseract    # macOS, if not already installed
```

Ollama is optional for basic OCR, but needed for the medical chat and multilingual explanations. If installed, run `ollama serve` in another terminal and make sure `ollama pull llama3.2:3b` has been done once. For fast printed text use Tesseract; for handwriting install the optional OCR packages (models downloaded on first use):

```bash
python -m pip install -r requirements-prescription.txt
```

## 2. Import YOUR existing dataset

If you extracted alongside your old project, run (quotes matter because your folder names contain spaces):

```bash
python -m model_training.prescription.dataset_tools \
  --source "$HOME/Desktop/Final Project/MediVista_Complete_Fresh_Repo 2/data/prescription_training/rxhandbd/Prescription_Dataset" \
  --copy-images
```

This writes audit files under the NEW project's `data/prescription_training/rxhandbd/Prescription_Dataset/`. Conflicting annotations for 0185 and 0525 stay out of the training-ready metadata, and the unreferenced 0186 image remains accessible for review. It does not fix wrong medicine annotations or hallucinations.

## 3. Run the full MediVista app

Backend terminal (activated .venv):

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal (activated .venv):

```bash
python -m streamlit run frontend/app.py --server.port 8503
```

Visit http://localhost:8503 and choose Prescription Reader.

## 4. Collect actual OCR training labels

Use a separate third terminal, in the same new project with activated .venv:

```bash
python -m streamlit run model_training/prescription/annotation_app.py --server.port 8504
```

Visit http://localhost:8504. For each cropped line, visually read the crop and **type only the exact text you can see**. Leave unreadable crops unlabeled. Preexisting English/Bangla descriptions are NOT exact line transcriptions; automatically training on them is unsafe and scientifically invalid. Aim for many diverse prescriptions with enough verified line crops. Start with 100 different prescriptions; more high-quality labels may be necessary. Use only de-identified/synthetic images.

## 5. Train and evaluate an optional handwriting model

```bash
python -m model_training.prescription.prepare_splits
python -m pip install -r requirements-prescription-training.txt
python -m model_training.prescription.train_trocr --epochs 3 --batch-size 2
python -m model_training.prescription.predict_test --model models/rxvision-trocr
```

Training on a Mac CPU may be very slow; Apple Silicon MPS or an external GPU can help. Training does not guarantee correctness. Compare CER/WER on held-out prescriptions, and check medication-name errors before using the model. The trained model saves to `models/rxvision-trocr` and can be selected in the RxVision recognition dropdown **after restarting the backend**.

## 6. Speed and safety

- Tesseract is the fastest available baseline for **printed** text, not reliable medical handwriting.
- TrOCR model loads once per backend process; trained TrOCR uses the locally saved checkpoint. First use includes a large download and is slower.
- Keep uploads small and sharp and crop around handwriting; results still require professional confirmation.
- Medicine info is limited to reviewed local catalogue entries, not invented by an LLM. The pharmacist/prescriber must confirm the drug name against the original before education is displayed.
- OCR accuracy is NOT guaranteed. Wrong transcription can cause serious clinical harm. This is a research prototype, not a prescribing or dispensing tool.

## Run smoke checks

```bash
python -m compileall -q backend frontend model_training
python -m pytest -q tests
```

