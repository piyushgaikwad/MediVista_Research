# MediVista — Complete Fresh Repository (research prototype)

**Everything in one folder:** Streamlit UI with a floating robot, local Llama 3.2 (Ollama), report OCR and detailed summarization, ten-language "Explain simply", evidence-grounded RAG chatbot, ExplainBack quizzes, eight-cuisine SmartDiet with hydration safety, train-from-scratch TinyGPT Model Lab, and an evaluation plan.

> Educational software research prototype. Not a medical device, diagnosis, treatment service, HIPAA-certified system or nutrition prescription. Use only synthetic or de-identified test reports. Review OCR numbers and generated statements against the original documents.

## Mac installation — from a NEW folder

**1.** Unzip into `~/Desktop/Final Project/` and open the extracted **MediVista_Complete_Fresh_Repo** folder in VS Code. Do **not** paste it on top of your older `healthcare_proposal_project` copies.

**2.** VS Code Terminal → New Terminal:

```bash
cd "$HOME/Desktop/Final Project/MediVista_Complete_Fresh_Repo"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Select `.venv/bin/python` via **Cmd+Shift+P → Python: Select Interpreter**.

**3.** Install Ollama from https://ollama.com and pull the existing model (once):

```bash
ollama pull llama3.2:3b
```

Start the Ollama desktop app, or use `ollama serve` if it is not already running. Check with `curl http://127.0.0.1:11434/api/tags`.

**4.** For OCR on Mac, install the Tesseract program, e.g. `brew install tesseract`. Text-based PDFs can often be read without it; scans and images need it.

**5.** Terminal 2: backend (from repository root, with .venv active):

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**6.** Terminal 3: frontend (new terminal, activate .venv again):

```bash
cd "$HOME/Desktop/Final Project/MediVista_Complete_Fresh_Repo"
source .venv/bin/activate
python -m streamlit run frontend/app.py --server.port 8502
```

Visit http://localhost:8502 and API docs at http://127.0.0.1:8000/docs.

## Knowledge base: NOT empty!
Seven included author-written educational `.txt` references are in `data/knowledge`. Lexical RAG auto-indexes on first use and the **Knowledge Base → Build / refresh** button rebuilds the index. The references name their sources and URLs. Lexical retrieval is **not** semantic search, despite the use of RAG.

For optional Hugging Face embeddings + ChromaDB retrieval (requires model download and additional RAM/disk):

```bash
python -m pip install -r requirements-rag.txt
cp .env.example .env
# edit .env: RAG_MODE=semantic
# restart FastAPI, then click Build / refresh Knowledge Base
```

## Custom Transformer — trained from scratch
The Model Lab code uses random weights, a character tokenizer and a small causal Transformer. It is NOT medically trained/validated and is kept separate from the clinical-content chat path.

```bash
python -m pip install -r requirements-train.txt
python medivista_custom_transformer/train.py --steps 10 --batch-size 4 --context 32
python medivista_custom_transformer/generate.py --prompt "Blood pressure" --tokens 50
```

A 10-step run tests the pipeline, not language proficiency. For a real research study, collect licensed training material, use train/validation/test splits and evaluate factuality. Do not let the tiny model generate patient-facing medical advice.

## API routes
- `/health`, `/extract`, `/summarize`, `/index`, `/chat`
- `/explain-simple`
- `/explainback/quiz`, `/explainback/check`
- `/smartdiet/options`, `/smartdiet/plan`
- `/model-lab/status`, `/model-lab/generate`

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Academic research cautions
This is an engineering baseline, not an empirically validated healthcare system. Do not claim medical accuracy percentages until you have labeled, independently reviewed test datasets. SmartDiet meal plans are examples without verified nutrient totals; allergies use metadata and require checking actual ingredients. The hydration tool converts an **existing clinician-supplied beverage target** into glasses rather than guessing from blood pressure. ExplainBack checks factual recall and basic concepts, not full patient understanding. All generation and OCR results need validation.

## Publish to your own GitHub repo (optional)

```bash
git init
git add .
git commit -m "Initial complete MediVista research prototype"
# Create a new empty repository on github.com first, then:
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/MediVista.git
git push -u origin main
```

The ZIP is a **GitHub-ready local repository**, not a remotely created GitHub repo. No passwords, virtual environments, reports or model weights are included.


## RxVision — Prescription Reader (research prototype)

Open **Prescription Reader** in the sidebar. Upload a synthetic/de-identified JPG, PNG or PDF.
The default OCR uses Tesseract, which is unreliable on cursive prescription handwriting.
Optional TrOCR can be installed with `python -m pip install -r requirements-prescription.txt`;
select **Microsoft TrOCR** on the page. The first run downloads model weights.
TrOCR works on line images and may make serious transcription mistakes; it is **not clinically validated**.

Workflow: OCR -> editable tentative transcription -> human confirmation with pharmacist/prescriber ->
small reviewed local drug information catalogue -> optional consent-based RxNorm identifier lookup.
The catalogue currently contains **metformin and amlodipine only**, and gives no patient-specific directions.
Other names: with Gemini enabled (`RX_PROVIDER=gemini`) the closest matching medicine is described and clearly labelled as an AI best guess; otherwise a `default_card` with official search links is shown. No medicine is ever silently auto-corrected.
No file upload is persisted by the prescription API. The optional RxNorm lookup transmits only the manually
entered name and requires a checkbox.

API: `POST /prescription/extract`, `POST /prescription/verify`,
`POST /prescription/rxnorm-lookup`, `GET /prescription/status`.
Run `python -m pytest -q tests/test_prescription.py` for the safety/API tests.
Never use OCR alone to choose a drug, strength, frequency, or duration.

Drug references: https://medlineplus.gov/druginfo/meds/a696005.html and
https://medlineplus.gov/druginfo/meds/a692044.html;
RxNorm: https://lhncbc.nlm.nih.gov/RxNav/APIs/index.html.
This product uses publicly available data from the U.S. National Library of Medicine (NLM), National
Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product
and does not endorse or recommend this product.

Multilingual medication education: `POST /prescription/translate` uses existing Ollama model
**only after** the patient confirms a supported generic drug name with a pharmacist or prescriber.
The AI translates reviewed local facts; translations remain unverified.
Evaluation template: `evaluation/prescription_ground_truth_template.csv`.
To calculate CER, WER and exact name accuracy: `python evaluation/evaluate_prescription.py <labeled.csv>`.

