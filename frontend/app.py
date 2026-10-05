"""MediVista premium Streamlit frontend. Preserves the existing FastAPI contract."""
import hashlib
import html
import io
import json
import math
import re
import struct
import wave

import streamlit.components.v1 as components
from datetime import datetime

import requests
import streamlit as st
from styles import CSS
from smartdiet_page import show as show_smartdiet
from prescription_page import show as show_prescription

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="MediVista | AI Healthcare Intelligence", page_icon="🩺", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)

INITIAL = {
    "page": "Dashboard",
    "report_text": "", "report_filename": "", "report_id": None,
    "summary": "", "simple_explanations": {}, "messages": [], "index_result": None,
    "reports_processed": 0, "robot_open": False, "robot_messages": [],
    "explainback_questions": [], "explainback_feedback": {},
    "notification_chime": True, "audio_notification_pending": False,
}
for key, value in INITIAL.items():
    if key not in st.session_state:
        st.session_state[key] = value


def api(method, endpoint, **kwargs):
    timeout = kwargs.pop("timeout", 240)
    try:
        response = requests.request(method, API + endpoint, timeout=timeout, **kwargs)
    except requests.exceptions.ConnectionError as exc:
        raise ValueError("FastAPI is offline. Start the backend on port 8000.") from exc
    except requests.exceptions.Timeout as exc:
        raise ValueError("The operation timed out. Try a smaller report or check the backend logs.") from exc
    except requests.exceptions.RequestException as exc:
        raise ValueError(f"Network request failed: {exc}") from exc
    if not response.ok:
        try:
            details = response.json().get("detail", response.text)
        except ValueError:
            details = response.text
        raise ValueError(f"Backend error {response.status_code}: {details}")
    try:
        return response.json()
    except ValueError as exc:
        raise ValueError("Backend returned an invalid JSON response.") from exc


@st.cache_data(ttl=30, show_spinner=False)
def backend_health():
    try:
        response = requests.get(API + "/health", timeout=3)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        return None


def html_block(markup):
    st.markdown(markup, unsafe_allow_html=True)


def heading(title, detail, eyebrow="MEDIVISTA WORKSPACE"):
    html_block(f'<div class="page-head"><div class="mini-label">{html.escape(eyebrow)}</div><h1>{html.escape(title)}</h1><p>{html.escape(detail)}</p></div>')


def section(title):
    html_block(f'<div class="section-title">{html.escape(title)}</div>')


def card(icon, title, description):
    html_block(f'<div class="feature-card"><div class="feature-icon">{icon}</div><h3>{html.escape(title)}</h3><p>{html.escape(description)}</p></div>')


def stat(label, value, footer):
    html_block(f'<div class="stat-card"><div class="stat-label">{html.escape(label)}</div><div class="stat-value">{html.escape(str(value))}</div><div class="stat-foot">{html.escape(footer)}</div></div>')


def show_sources(sources):
    filenames = []
    for source in sources or []:
        name = source.get("source", "Unknown reference")
        if name not in filenames:
            filenames.append(name)
    if filenames:
        with st.expander(f"Medical references ({len(filenames)})"):
            for index, name in enumerate(filenames, 1):
                st.write(f"{index}. {name}")


def make_chime():
    """Generate an original gentle two-note chime locally; no audio file or API."""
    sample_rate = 22050
    duration = 0.38
    samples = bytearray()
    for n in range(int(sample_rate * duration)):
        t = n / sample_rate
        # Gentle two-tone melody with short attack/decay to avoid clicks.
        note = 660 if t < 0.17 else 880
        local_t = t if t < 0.17 else t - 0.17
        attack = min(1.0, local_t / 0.013)
        decay = math.exp(-13.0 * local_t)
        value = 0.18 * attack * decay * math.sin(2 * math.pi * note * local_t)
        samples.extend(struct.pack('<h', int(max(-1.0, min(1.0, value)) * 32767)))
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(samples))
    return output.getvalue()


@st.cache_data(show_spinner=False)
def notification_wav():
    return make_chime()


def plain_speech(text):
    """Remove basic Markdown formatting for spoken answers."""
    clean = re.sub(r'```[\s\S]*?```', ' Code example omitted. ', text)
    clean = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', clean)
    clean = re.sub(r'[`*_#>~]', '', clean)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean[:5000]


def listen_to_answer(text, identity):
    """On-click browser text-to-speech. Never speaks automatically."""
    safe_text = json.dumps(plain_speech(text)).replace('</', '<\\/')
    # Deliberately use a browser click inside the component's iframe.
    # This works without Python TTS dependencies or a paid voice service.
    markup = '''
    <style>
      html, body {margin:0; padding:0; font:12px system-ui,sans-serif; background:transparent;}
      .bar {display:flex; gap:8px; align-items:center; flex-wrap:wrap;}
      button {padding:7px 13px; cursor:pointer; font-weight:650; border-radius:10px;
              border:1px solid #cde5e2; background:#edfaf7; color:#126f69;}
      button.secondary {background:white; color:#637786; border-color:#dfe8ec;}
      button:disabled {opacity:.45; cursor:not-allowed;}
      #status {font-size:11px; color:#647b86;}
    </style>
    <div class="bar">
      <button id="listen" type="button">🔊 Listen to answer</button>
      <button id="stop" class="secondary" type="button">■ Stop</button>
      <span id="status" aria-live="polite"></span>
    </div>
    <script>
      const answerText = __ANSWER_TEXT__;
      const listen = document.getElementById('listen');
      const stop = document.getElementById('stop');
      const status = document.getElementById('status');
      const supported = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;
      if (!supported) {
        listen.disabled = true;
        stop.disabled = true;
        status.textContent = 'Voice playback unavailable in this browser.';
      }
      listen.addEventListener('click', () => {
        if (!supported) return;
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(answerText);
        utterance.lang = 'en-US';
        utterance.rate = 0.95;
        utterance.pitch = 1.0;
        utterance.onstart = () => {status.textContent = 'Speaking…';};
        utterance.onend = () => {status.textContent = '';};
        utterance.onerror = () => {status.textContent = 'Voice playback failed.';};
        window.speechSynthesis.speak(utterance);
      });
      stop.addEventListener('click', () => {
        if (!supported) return;
        window.speechSynthesis.cancel();
        status.textContent = 'Stopped';
      });
      window.addEventListener('pagehide', () => {
        if (supported) window.speechSynthesis.cancel();
      });
    </script>
    '''.replace('__ANSWER_TEXT__', safe_text)
    components.html(markup, height=46, scrolling=False)


def mark_answer_arrived():
    """Notify only after a real successful AI response, not after failures."""
    if st.session_state.notification_chime:
        st.session_state.audio_notification_pending = True


def ask_robot(question):
    """Use the same reference-grounded backend as the main Medical Chat."""
    question = (question or "").strip()
    if not question:
        return
    st.session_state.robot_messages.append({"role": "user", "content": question})
    with st.spinner("MediVista is finding an answer..."):
        try:
            result = api("POST", "/chat", json={"question": question, "report_context": ""}, timeout=240)
            st.session_state.robot_messages.append({
                "role": "assistant",
                "content": result.get("answer", "No answer returned."),
                "sources": result.get("sources", []),
            })
            mark_answer_arrived()
        except Exception as exc:
            st.session_state.robot_messages.append({
                "role": "assistant",
                "content": f"I couldn't connect to the medical assistant: {exc}",
                "sources": [],
            })
    st.session_state.robot_open = True


health = backend_health()
backend_online = health is not None
ai_ready = bool(health and health.get("ollama_ready", False))

with st.sidebar:
    html_block('<div class="brand-block"><div class="brand-name"><span class="brand-mark">✚</span>MediVista</div><div class="brand-sub">AI Healthcare Intelligence Platform</div></div>')
    html_block('<div class="sidebar-cap">WORKSPACE</div>')
    pages = ["Dashboard", "Medical Chat", "Report Analyzer", "ExplainBack", "Model Lab", "SmartDiet", "Prescription Reader", "Knowledge Base", "Evaluation & About"]
    chosen_page = st.radio(
        "Workspace navigation", pages,
        index=pages.index(st.session_state.page), label_visibility="collapsed",
        key=f"sidebar_{st.session_state.page}",
    )
    if chosen_page != st.session_state.page:
        st.session_state.page = chosen_page
    st.divider()
    html_block('<div class="sidebar-cap">SYSTEM HEALTH</div>')
    html_block(
        '<div class="sidebar-status">'
        f'<div><span class="status-dot {"" if backend_online else "off"}"></span><span>{"API connected" if backend_online else "API offline"}</span></div>'
        f'<div style="margin-top:11px"><span class="status-dot {"" if ai_ready else "off"}"></span><span>{"Ollama model ready" if ai_ready else "Ollama not confirmed"}</span></div>'
        '</div>'
    )
    st.toggle("🔔 Answer notification sound", key="notification_chime", help="Play a short chime when MediVista finishes an answer. Browser autoplay rules may limit playback.")
    if st.button("↻ Refresh status", use_container_width=True):
        backend_health.clear()
        st.rerun()
    st.divider()
    st.caption("Research prototype · Educational use only. Do not upload identifiable patient records.")

html_block(
    '<div class="topline">'
    f'<div class="breadcrumbs">Workspace&nbsp; / &nbsp;{html.escape(st.session_state.page)}</div>'
    '<div class="top-pill">● &nbsp; Private local AI workspace</div>'
    '</div>'
)

if st.session_state.page == "Dashboard":
    html_block('''<div class="welcome-kicker"><span class="welcome-dot"></span> MEDIVISTA · YOUR HEALTH INFORMATION COMPANION</div>''')
    intro, robot = st.columns([1.62, 0.72], gap="large", vertical_alignment="center")
    with intro:
        html_block('''<div class="home-title">Your health reports,<br><span>made easier to understand.</span></div><div class="home-description">Upload a lab report for a simple explanation, or ask MediVista general health questions with trusted medical references.</div>''')
        main_action, chat_action = st.columns([1, 1])
        with main_action:
            if st.button("↥  Upload a health report", type="primary", use_container_width=True):
                st.session_state.page = "Report Analyzer"
                st.rerun()
        with chat_action:
            if st.button("✦  Chat with MediVista", use_container_width=True):
                st.session_state.robot_open = True
                st.rerun()
        html_block('''<div class="home-trust">✧ Runs with local AI &nbsp;&nbsp; • &nbsp;&nbsp; Medical references &nbsp;&nbsp; • &nbsp;&nbsp; Educational use</div>''')
    with robot:
        html_block('''<div class="home-robot-card"><div class="orb orb-a"></div><div class="orb orb-b"></div><div class="robot-mini" aria-label="Friendly MediVista robot assistant"><div class="robot-antenna"></div><div class="robot-head"><span class="robot-eye left"></span><span class="robot-eye right"></span><span class="robot-smile"></span></div><div class="robot-body"><span class="robot-heart">✚</span></div><div class="robot-arm arm-left"></div><div class="robot-arm arm-right"></div></div><div class="robot-greeting">Hi, I'm MediVista! <span>✦</span><br><small>Ask me a health question.</small></div></div>''')
    st.markdown(" ")
    section("Try asking MediVista")
    st.caption("Select a question to start a conversation with the small AI assistant.")
    prompts = [
        ("🩸", "What does HbA1c measure?"),
        ("❤️", "What do blood pressure numbers mean?"),
        ("🧬", "What does a CBC blood test show?"),
        ("🥗", "What are triglycerides?"),
    ]
    cols = st.columns(4, gap="small")
    for i, (symbol, question) in enumerate(prompts):
        with cols[i]:
            if st.button(f"{symbol}  {question}", key=f"homepage_prompt_{i}", use_container_width=True):
                ask_robot(question)
                st.rerun()
    st.markdown(" ")
    a, b, c = st.columns(3, gap="medium")
    with a:
        card("▤", "Upload your report", "PDFs and images can be processed by the existing report analyzer.")
    with b:
        card("✧", "Ask medical questions", "Explore general health information with a reference-grounded assistant.")
    with c:
        card("◎", "Understand the results", "Get educational explanations and review extracted measurements.")
    html_block('''<div class="home-medical-note">MediVista is a research prototype, not a medical diagnosis service. Use synthetic or de-identified reports and verify all measurements with the original document.</div>''')

elif st.session_state.page == "Medical Chat":
    heading("Medical AI Assistant", "Ask questions and explore explanations based on indexed medical references.")
    html_block('<div class="note-strip">✦ &nbsp; Ask about medical concepts and lab terminology. This assistant cannot diagnose conditions or replace clinical care.</div>')
    suggestions = ["What does HbA1c measure?", "Explain blood pressure readings", "What is the purpose of a CBC test?"]
    st.markdown("**Try a question**")
    prompt_from_button = None
    cols = st.columns(3)
    for col, text in zip(cols, suggestions):
        with col:
            if st.button(text, use_container_width=True):
                prompt_from_button = text
    include_report = st.checkbox("Use my extracted report as extra context", disabled=not bool(st.session_state.report_text))
    st.divider()
    if not st.session_state.messages:
        html_block('<div class="panel"><h3>Welcome to your health information assistant</h3><p>Start a conversation below, or select one of the example questions above. Evidence sources appear below supported responses.</p></div>')
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                show_sources(message["sources"])
            if message["role"] == "assistant":
                listen_to_answer(message["content"], "main_history")
    typed = st.chat_input("Ask MediVista a medical information question...")
    prompt = typed or prompt_from_button
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Searching references and preparing an answer..."):
                try:
                    result = api("POST", "/chat", json={
                        "question": prompt,
                        "report_context": st.session_state.report_text[:4000] if include_report else "",
                    }, timeout=240)
                    answer = result.get("answer", "No answer returned.")
                    sources = result.get("sources", [])
                    st.markdown(answer)
                    show_sources(sources)
                    listen_to_answer(answer, "main_latest")
                    st.session_state.messages.append({"role": "assistant", "content": answer, "sources": sources})
                    mark_answer_arrived()
                except Exception as exc:
                    st.error(f"Unable to answer: {exc}")
    if st.session_state.messages and st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()

elif st.session_state.page == "Report Analyzer":
    heading("Medical Report Analyzer", "Convert laboratory documents into readable text and patient-friendly summaries.")
    html_block('<div class="note-strip">🔒 &nbsp; Upload synthetic or properly de-identified documents only. Results are experimental and should be verified against the original report.</div>')
    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        section("01 / Upload report")
        upload = st.file_uploader("Choose a PDF or medical report image", type=["pdf", "png", "jpg", "jpeg"], help="Supported: PDF, PNG, JPG, JPEG")
        if upload is not None:
            file_bytes = upload.getvalue()
            current_id = hashlib.sha256(file_bytes).hexdigest()
            if st.session_state.report_id != current_id:
                st.session_state.report_id = current_id
                st.session_state.report_text = ""
                st.session_state.summary = ""
                st.session_state.simple_explanations = {}
                st.session_state.explainback_questions = []
                st.session_state.explainback_feedback = {}
                st.session_state.report_filename = upload.name
                st.session_state.pop("review_extracted_text", None)
            st.caption(f"{upload.name} · {len(file_bytes)/1024:.1f} KB · {upload.type or 'Unknown type'}")
            if st.button("✦ Extract report text", type="primary", use_container_width=True):
                with st.spinner("Reading the medical document..."):
                    try:
                        result = api("POST", "/extract", files={"file": (upload.name, file_bytes, upload.type)}, timeout=180)
                        extracted = result.get("text", "")
                        if extracted.strip():
                            st.session_state.report_text = extracted
                            st.session_state.summary = ""
                            st.session_state.simple_explanations = {}
                            st.session_state.explainback_questions = []
                            st.session_state.explainback_feedback = {}
                            st.session_state.reports_processed += 1
                            st.rerun()
                        else:
                            st.error("No readable text was found. Please try a clearer document.")
                    except Exception as exc:
                        st.error(f"Report extraction failed: {exc}")
        else:
            st.caption("Select a document above to begin. No report has been sent to the backend.")
    with right:
        section("Document preview")
        if upload is not None and upload.type and upload.type.startswith("image/"):
            st.image(upload.getvalue(), caption="Selected document", use_container_width=True)
        elif upload is not None and (upload.type == "application/pdf" or upload.name.lower().endswith(".pdf")):
            html_block('<div class="panel"><h3>▤ PDF selected</h3><p>The document is ready for text extraction. Its contents will appear in the results workspace below.</p></div>')
        else:
            html_block('<div class="panel"><h3>▧ No document selected</h3><p>Your selected medical report will be previewed here when supported.</p></div>')

    if st.session_state.report_text:
        section("02 / Analysis workspace")
        st.success(f"Text available from {st.session_state.report_filename or 'the last processed report'} · {len(st.session_state.report_text):,} characters")
        tab_ocr, tab_simple, tab_summary = st.tabs(["▤ Extracted text", "💬 Explain simply", "✦ Detailed AI summary"])
        with tab_ocr:
            st.caption("Confirm test names, measurements, and reference ranges against the original image or PDF.")
            edited_text = st.text_area("Extracted report text", value=st.session_state.report_text, height=385, key="review_extracted_text")
            if st.button("Use corrected text for summary"):
                if edited_text.strip() != st.session_state.report_text.strip():
                    st.session_state.report_text = edited_text
                    st.session_state.summary = ""
                    st.session_state.simple_explanations = {}
                    st.session_state.explainback_questions = []
                    st.session_state.explainback_feedback = {}
                    st.success("Corrected text saved for this session. Previous summary cleared.")
                else:
                    st.info("No text changes detected.")
            st.download_button("Download extracted text", data=st.session_state.report_text, file_name="medivista_extracted_text.txt", mime="text/plain")
        with tab_simple:
            st.markdown("#### Understand your report in everyday language")
            st.write("Get a friendly, easy-to-follow explanation of the report, in your preferred language. This does not diagnose a medical condition.")
            language = st.selectbox(
                "Choose explanation language",
                ["English", "Hindi", "Marathi", "Spanish", "French", "Arabic", "German", "Tamil", "Telugu", "Gujarati"],
                key="simple_report_language",
            )
            st.caption("The AI uses the extracted text. Review OCR measurements and reference intervals before relying on the explanation.")
            if st.button("✦ Explain my report simply", type="primary", use_container_width=True, key="generate_simple_report"):
                with st.spinner(f"Preparing a simple explanation in {language}..."):
                    try:
                        response = api(
                            "POST", "/explain-simple",
                            json={"text": st.session_state.report_text[:14000], "language": language},
                            timeout=240,
                        )
                        explanation = response.get("explanation", "")
                        if explanation:
                            st.session_state.simple_explanations[language] = explanation
                        else:
                            st.warning("The model returned an empty explanation.")
                    except Exception as exc:
                        st.error(f"Unable to create simple explanation: {exc}")
            explanation = st.session_state.simple_explanations.get(language)
            if explanation:
                st.markdown(explanation)
                st.download_button(
                    "Download this explanation",
                    data=explanation,
                    file_name=f"medivista_simple_{language.lower()}.txt",
                    mime="text/plain",
                    key=f"download_simple_{language}",
                )
                st.warning("Educational use only. Translations and interpretations may contain errors. Check the original report and consult a qualified professional for medical decisions.")
            else:
                st.info("Select a language and click 'Explain my report simply' to see your explanation here.")

        with tab_summary:
            st.caption("Summarization runs on your local Ollama model. It does not verify numeric results independently.")
            if st.button("✦ Generate AI summary", type="primary", use_container_width=True):
                with st.spinner("Generating a plain-language summary..."):
                    try:
                        result = api("POST", "/summarize", json={"text": st.session_state.report_text[:14000]}, timeout=240)
                        st.session_state.summary = result.get("summary", "")
                        if not st.session_state.summary:
                            st.warning("The AI model returned an empty summary.")
                    except Exception as exc:
                        st.error(f"Summary generation failed: {exc}")
            if st.session_state.summary:
                st.markdown(st.session_state.summary)
                st.download_button("Download medical summary", data=st.session_state.summary, file_name="medivista_summary.txt", mime="text/plain")
                st.warning("AI summaries may mislabel test results. Check all measurements and flags against the original document.")
    else:
        section("02 / Analysis workspace")
        html_block('<div class="panel"><h3>Your report results will appear here</h3><p>After extraction, review the text, request a summary, and download your results from this workspace.</p></div>')

elif st.session_state.page == "SmartDiet":
    show_smartdiet()

elif st.session_state.page == "ExplainBack":
    heading("ExplainBack", "Practice understanding your own report with short, source-grounded questions.", "HEALTH LITERACY LAB")
    st.info("Educational prototype. The questions check selected facts and basic concepts; they cannot validate your medical understanding or provide diagnosis.")
    if not st.session_state.report_text.strip():
        st.warning("First visit Report Analyzer, upload a synthetic or de-identified report, and extract its text.")
        if st.button("Go to Report Analyzer", key="eb_go_upload"):
            st.session_state.page = "Report Analyzer"
            st.rerun()
    else:
        st.caption(f"Current report: {st.session_state.report_filename or 'Extracted report'}")
        if st.button("Generate comprehension questions", type="primary", key="eb_generate"):
            try:
                result = api("POST", "/explainback/quiz", json={"text": st.session_state.report_text[:14000]}, timeout=30)
                st.session_state.explainback_questions = result.get("questions", [])
                st.session_state.explainback_feedback = {}
            except Exception as exc:
                st.error(f"ExplainBack could not generate questions: {exc}")
        questions = st.session_state.explainback_questions
        if not questions:
            st.caption("Questions are generated only from clearly recognized test values; correct OCR text first if needed.")
        for i, q in enumerate(questions):
            with st.container(border=True):
                st.markdown(f"**Question {i+1}. {q['question']}**")
                chosen = st.radio("Your answer", q["choices"], index=None, key=f"eb_choice_{i}", label_visibility="collapsed")
                if st.button("Check answer", key=f"eb_check_{i}", disabled=chosen is None):
                    try:
                        res = api("POST", "/explainback/check", json={"text": st.session_state.report_text[:14000], "question_id": q["id"], "choice_index": q["choices"].index(chosen)}, timeout=30)
                        st.session_state.explainback_feedback[i] = res
                    except Exception as exc:
                        st.error(f"Unable to check answer: {exc}")
                feedback = st.session_state.explainback_feedback.get(i)
                if feedback:
                    if feedback.get("correct"):
                        st.success(feedback.get("feedback", "Correct"))
                    else:
                        st.info(feedback.get("feedback", "Please review the report"))
        if questions:
            evaluated = len(st.session_state.explainback_feedback)
            correct = sum(bool(v.get("correct")) for v in st.session_state.explainback_feedback.values())
            st.caption(f"Practice progress: {correct} correct out of {evaluated} attempted. This is not a medical accuracy score.")

elif st.session_state.page == "Model Lab":
    heading("Custom Model Lab", "Experiment with the Transformer you train from scratch and compare it against your baseline.", "RESEARCH WORKSPACE")
    st.warning("Research model only: the tiny Transformer is not medically trained or validated. Do NOT use its output for healthcare decisions.")
    try:
        model_status = api("GET", "/model-lab/status", timeout=10)
        st.success("Custom checkpoint detected" if model_status.get("checkpoint_available") else "Custom model not trained yet")
    except Exception as exc:
        st.error(f"Model API not available: {exc}")
        model_status = {}
    st.markdown("#### Train your own model")
    st.code("cd medivista_custom_transformer\npython train.py --steps 10 --context 32 --batch-size 4", language="bash")
    st.caption("This 10-step command is a smoke test, not meaningful healthcare training. After saving a new checkpoint, restart FastAPI to refresh the model cache.")
    st.markdown("#### Try text generation")
    with st.form("custom_model_try"):
        prompt = st.text_input("Prompt from training vocabulary", value="Blood pressure")
        characters = st.slider("New characters", 20, 160, 60)
        run_model = st.form_submit_button("Generate with my Transformer")
    if run_model:
        try:
            response = api("POST", "/model-lab/generate", json={"prompt": prompt, "max_new_characters": characters}, timeout=120)
            st.code(response.get("generated_text", ""), language="text")
        except Exception as exc:
            st.error(str(exc))
    st.caption("Model performance should be evaluated on held-out text and reviewed medical questions before any wider deployment.")

elif st.session_state.page == "Prescription Reader":
    show_prescription(api)

elif st.session_state.page == "Knowledge Base":
    heading("Medical Knowledge Base", "Manage the medical reference documents used by retrieval-augmented generation.")
    html_block('<div class="hero"><div class="eyebrow">RETRIEVAL-AUGMENTED GENERATION</div><h1>Ground answers in reference material.</h1><p>Use indexed PDFs and text files to provide supporting context to MediVista’s local language model.</p></div>')
    a, b = st.columns([1.2, 0.8], gap="medium")
    with a:
        section("Reference documents")
        html_block('<div class="panel"><h3>Where to add documents</h3><p>Place approved medical PDF and TXT reference files in the project directory shown below. Indexing reads documents from this location.</p></div>')
        st.code("data/knowledge/", language="text")
        if st.button("↻ Build / refresh knowledge index", type="primary", use_container_width=True):
            with st.spinner("Indexing medical reference documents..."):
                try:
                    st.session_state.index_result = api("POST", "/index", timeout=600)
                    st.success("Indexing completed.")
                except Exception as exc:
                    st.error(f"Indexing failed: {exc}")
        if st.session_state.index_result:
            st.json(st.session_state.index_result)
    with b:
        section("Knowledge workflow")
        html_block('''<div class="panel"><h3>Evidence retrieval</h3><div class="step-line"><span class="step-num">1</span>Approved reference documents</div><div class="step-line"><span class="step-num">2</span>Text extraction and chunking</div><div class="step-line"><span class="step-num">3</span>Embeddings and ChromaDB</div><div class="step-line"><span class="step-num">4</span>Context-supported AI answers</div></div>''')
        st.info("Patient reports are handled separately from the reference knowledge base.")

elif st.session_state.page == "Evaluation & About":
    heading("Research & Evaluation", "A transparent view of the architecture and evaluation goals behind MediVista.")
    section("Research focus")
    first, second, third = st.columns(3)
    with first:
        card("◎", "OCR quality", "Assess word error rate and field extraction against annotated medical documents.")
    with second:
        card("✦", "Answer quality", "Measure retrieval relevance, answer groundedness, and medical explanation accuracy.")
    with third:
        card("◷", "Performance", "Track extraction time, local model latency, and usability across document types.")
    section("Technology stack")
    a, b = st.columns(2)
    with a:
        html_block('<div class="panel"><h3>Application services</h3><p>Streamlit frontend · FastAPI backend · Ollama Llama 3.2 local language model · Tesseract OCR · PyMuPDF document processing.</p></div>')
    with b:
        html_block('<div class="panel"><h3>Retrieval pipeline</h3><p>ChromaDB vector database · HuggingFace embeddings · curated reference PDFs and text files · retrieval-augmented generation.</p></div>')
    section("Evaluation plan")
    st.markdown("**OCR:** word error rate, field precision/recall.  ")
    st.markdown("**Retrieval:** Recall@K and evidence relevance.  ")
    st.markdown("**Answer generation:** factual accuracy, faithfulness, readability, and response latency.")
    st.warning("These are planned evaluation measures, not measured results. MediVista is a research prototype and is not approved for diagnosis or clinical decisions.")

# Floating assistant: available throughout the app. These widgets call the existing /chat endpoint.
if st.session_state.robot_open:
    with st.container(key="robot_chat_panel"):
        top_left, top_right = st.columns([5, 1], vertical_alignment="center")
        with top_left:
            st.markdown("**🤖 MediVista AI**")
            st.caption("General health questions · Local AI")
        with top_right:
            if st.button("✕", key="close_robot", help="Close AI assistant"):
                st.session_state.robot_open = False
                st.rerun()
        with st.container(height=260, border=False):
            if not st.session_state.robot_messages:
                st.info("Hi! Ask me a general health question or choose a suggestion from the homepage.")
            for message in st.session_state.robot_messages[-8:]:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    if message.get("sources"):
                        show_sources(message["sources"])
                    if message["role"] == "assistant":
                        listen_to_answer(message["content"], "floating_chat")
        with st.form("robot_question_form", clear_on_submit=True):
            question = st.text_input("Your question", placeholder="Ask about a health topic...", label_visibility="collapsed")
            submitted = st.form_submit_button("Send question →", type="primary", use_container_width=True)
        if submitted and question.strip():
            ask_robot(question)
            st.rerun()
else:
    with st.container(key="floating_robot"):
        html_block('''<div class="tiny-robot" aria-hidden="true"><span class="tiny-antenna"></span><span class="tiny-eye"></span><span class="tiny-eye"></span><span class="tiny-mouth"></span></div>''')
        if st.button("Ask MediVista AI", key="open_robot", type="primary", use_container_width=True):
            st.session_state.robot_open = True
            st.rerun()

# Play the chime once after a fresh successful reply. The small HTML5 player
# is not shown in the chat panel; the user's browser controls autoplay policy.
if st.session_state.audio_notification_pending:
    st.session_state.audio_notification_pending = False
    if st.session_state.notification_chime:
        with st.container(key="medivista_chime"):
            st.audio(notification_wav(), format="audio/wav", autoplay=True)

html_block('<div class="footer-note">MediVista © Research prototype &nbsp;·&nbsp; Medical Report Summarization &nbsp;·&nbsp; RAG-Based Question Answering &nbsp;·&nbsp; Educational use only</div>')

