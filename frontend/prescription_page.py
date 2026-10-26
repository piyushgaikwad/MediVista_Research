"""Streamlit RxVision page, compatible with existing show(api) integration.

This is an educational prototype. Medicine identity, dosage and instructions are
never verified by OCR or by a dictionary match.
"""
from __future__ import annotations
import hashlib
import streamlit as st

LANGUAGES = ["English", "Hindi", "Marathi", "Spanish", "French", "Arabic", "German", "Tamil", "Telugu", "Gujarati"]


def _clear_previous_result() -> None:
    for key in ("rx_result", "rx_summary", "rx_info", "rx_translation", "rx_text_editor", "rx_confirmed_name", "rx_human_confirmation"):
        st.session_state.pop(key, None)


def show(api):
    st.title("RxVision | Handwritten Prescription Reader")
    st.caption("Experimental recognition. Original prescriptions must be reviewed by a pharmacist or prescriber.")
    st.warning("Do not use OCR to choose medicines, doses, timing, or treatment. Unreadable handwriting is NOT a verified prescription.")

    upload = st.file_uploader("Upload synthetic or de-identified prescription", type=["png", "jpg", "jpeg", "pdf"], key="rx_upload")
    mode_label = st.selectbox("Recognition method", ["AI vision model (best for handwriting)", "Tesseract (printed text baseline)", "Microsoft TrOCR (handwriting experiment)", "Fine-tuned TrOCR (after training)"], key="rx_ocr_choice")
    try:
        provider = api("GET", "/prescription/status", timeout=5).get("provider")
    except Exception:
        provider = None
    if "AI vision" in mode_label and provider == "gemini":
        st.info("Use only synthetic or de-identified prescriptions.")
    mode_id = "vision" if "AI vision" in mode_label else "trocr-trained" if "Fine-tuned" in mode_label else ("trocr" if "TrOCR" in mode_label else "tesseract")

    if upload:
        fingerprint = hashlib.sha256(upload.getvalue()).hexdigest()
        if st.session_state.get("rx_upload_fingerprint") != fingerprint:
            _clear_previous_result()
            st.session_state.rx_upload_fingerprint = fingerprint
        if (upload.type or "").startswith("image/"):
            st.image(upload, caption="Original uploaded prescription — compare against OCR", width=500)
        else:
            st.caption("Uploaded PDF: " + upload.name)

    if st.button("Read prescription handwriting", type="primary", disabled=upload is None, key="rx_extract_button"):
        _clear_previous_result()
        with st.spinner("Reading prescription; results will be unverified..."):
            try:
                result = api("POST", f"/prescription/extract?mode={mode_id}",
                             files={"file": (upload.name, upload.getvalue(), upload.type)}, timeout=240)
                st.session_state.rx_result = result
                st.session_state.rx_text_editor = result.get("text", "") or ""
            except Exception as exc:
                st.error(f"Prescription OCR failed: {exc}")

    result = st.session_state.get("rx_result")
    if result:
        st.subheader("1. OCR transcription — review the original")
        st.caption(f"Recognition engine: {result.get('ocr_engine', 'unknown')} | OCR status: {result.get('status', 'tentative')}")
        for message in result.get("diagnostics") or []:
            st.info(message)
        st.text_area("Recognized text (editable; NOT verified)", key="rx_text_editor", height=200)
        st.caption("Editing the text here does not verify any medicine. Have the original prescription checked by a pharmacist or prescriber.")

        if not (result.get("text") or "").strip():
            st.error("No readable text was detected. Retake a clear picture or obtain a professional transcription.")
        else:
            st.markdown("#### Make it easy to read")
            rx_lang = st.selectbox("Language", LANGUAGES, key="rx_summary_language")
            if st.button("Build readable summary (AI)", key="rx_summarize_button"):
                with st.spinner("Rewriting the transcription..."):
                    try:
                        st.session_state.rx_summary = api("POST", "/prescription/summarize", json={
                            "text": st.session_state.get("rx_text_editor", ""), "language": rx_lang}, timeout=240)
                    except Exception as exc:
                        st.error(str(exc))
            summary = st.session_state.get("rx_summary")
            if summary:
                if summary.get("medicines"):
                    st.markdown("##### Medicines")
                    st.table([{"Medicine": m["medicine"], "Likely meaning": m["meaning"], "Dose and timing": m["dose"]}
                              for m in summary["medicines"]])
                if summary.get("plan"):
                    st.markdown("##### Treatment plan")
                    st.markdown("\n".join(f"- {x}" for x in summary["plan"]))
                if summary.get("followup"):
                    st.markdown("##### Tests and follow-up")
                    st.markdown("\n".join(f"- {x}" for x in summary["followup"]))
                st.caption("Don't rely on this information. Some parts might be wrong.")

        review = result.get("review") or {}
        lines = review.get("lines") or []
        candidates = review.get("candidate_medicine_names") or []
        with st.expander("Possible OCR-derived fields (NOT confirmed)", expanded=bool(candidates)):
            st.caption("These are text hints, not verified medication identities or instructions.")
            informative = 0
            for index, line in enumerate(lines, 1):
                names = line.get("possible_medicine_names") or []
                strengths = line.get("possible_strengths") or []
                frequency = line.get("possible_frequency") or []
                duration = line.get("possible_duration") or []
                if not (names or strengths or frequency or duration):
                    continue
                informative += 1
                st.markdown(f"**Line {index} — OCR:** `{line.get('original_line', '')}`")
                st.write("Possible medicine names:", ", ".join(names) if names else "Not identified")
                st.write("Strength tokens:", ", ".join(strengths) if strengths else "Not identified")
                st.write("Frequency:", ", ".join(frequency) if frequency else "Unclear")
                st.write("Duration:", ", ".join(duration) if duration else "Unclear")
                st.divider()
            if informative == 0:
                st.warning("OCR did not identify any reliable-looking structured fields. Review the raw text and original image.")
        if candidates:
            st.info("Possible catalogue text matches: " + ", ".join(candidates) + ". These are not confirmations.")
        else:
            st.info("No exact medicine names were found in the small local reference catalogue. This does not mean the prescription has no medicines.")

    st.divider()
    st.subheader("2. Medicine education — only after professional confirmation")
    st.info("A pharmacist or prescriber must identify the medicine from the ORIGINAL prescription. OCR guesses, manual edits and database matches are not verification.")
    # Preserve the original manual entry field; never preselect candidate names as confirmed.
    name = st.text_input("Pharmacist/prescriber-confirmed generic medicine name", key="rx_confirmed_name", placeholder="Example: Metformin")
    confirmed = st.checkbox("A pharmacist or prescriber has confirmed this exact medicine name from the original prescription", key="rx_human_confirmation")
    if st.button("Show sourced medicine information", disabled=not (name.strip() and confirmed), key="rx_verify_button"):
        st.session_state.pop("rx_info", None)
        st.session_state.pop("rx_translation", None)
        try:
            st.session_state.rx_info = api("POST", "/prescription/verify", json={
                "medicine_name": name.strip(), "confirmed_with_pharmacist_or_prescriber": confirmed,
                "context": st.session_state.get("rx_text_editor", "")[:1500],
            })
        except Exception as exc:
            st.error(str(exc))

    info = st.session_state.get("rx_info")
    if info:
        if info.get("status") == "educational_information":
            med = info["medicine"]
            if name.strip().casefold() != med.get("name", "").casefold() or not confirmed:
                st.warning("Medicine confirmation changed. Please request the information again.")
            else:
                st.markdown("### " + med["name"])
                st.write("**Common use:** " + med["purpose"])
                st.write("**How it works:** " + med["how_it_works"])
                st.write("**Common side effects:** " + ", ".join(med["side_effects"]))
                st.write("**Important precautions:** " + " ".join(med["precautions"]))
                if med.get("match_note"):
                    st.warning(med["match_note"])
                if info.get("ai_generated"):
                    st.markdown("[Check the official label on DailyMed](" + med["source"] + ")")
                else:
                    st.markdown("[Read the original MedlinePlus drug information](" + med["source"] + ")")
                st.warning(info.get("warning", "Educational information, not a treatment recommendation."))

                st.markdown("#### Explain in another language")
                language = st.selectbox("Explanation language", LANGUAGES, key="rx_language")
                if st.button("Translate medicine information", key="rx_translate_button"):
                    with st.spinner("Translating sourced educational facts..."):
                        try:
                            st.session_state.rx_translation = api("POST", "/prescription/translate", json={
                                "medicine_name": med["name"],
                                "confirmed_with_pharmacist_or_prescriber": True,
                                "language": language,
                            }, timeout=180)
                        except Exception as exc:
                            st.error(str(exc))
                translated = st.session_state.get("rx_translation")
                if translated and translated.get("language") == language:
                    st.write(translated.get("explanation", ""))
                    st.caption(translated.get("warning", ""))

                report = (
                    "MediVista RxVision — EDUCATIONAL / OCR UNVERIFIED\n\n"
                    f"OCR: {st.session_state.get('rx_text_editor', '')}\n\n"
                    f"Externally confirmed medicine name: {med['name']}\n"
                    f"Common use: {med['purpose']}\nSide effects: {', '.join(med['side_effects'])}\n"
                    f"Reference: {med['source']}\n\n"
                    "Original prescription, strengths, and instructions must be verified separately by a pharmacist or prescriber."
                )
                st.download_button("Download educational analysis (TXT)", report, "rxvision_review.txt", mime="text/plain", key="rx_download")
        elif info.get("status") == "default_card":
            typed = info.get("name", name)
            st.markdown("### " + typed)
            written = [ln.strip() for ln in st.session_state.get("rx_text_editor", "").splitlines() if typed.casefold() in ln.casefold()]
            if written:
                st.write("**As written on the prescription:** " + " | ".join(written[:3]))
            st.write("**Likely meaning:** Could not be matched to a known medicine. The handwriting may have been read with a spelling error.")
            st.markdown("**What you can do**")
            st.markdown("- Compare the spelling with the original prescription.\n- Search the name on an official source: " +
                        " · ".join(f"[{label}]({url})" for label, url in info.get("search_urls", {}).items()) +
                        "\n- Show the original prescription to a pharmacist.")
            st.markdown("**For any medicine**")
            st.markdown("- Take it exactly as prescribed, and do not stop or change it on your own.\n"
                        "- Tell the doctor or pharmacist about your allergies and other medicines.\n"
                        "- Contact a doctor for a rash, swelling, trouble breathing or other severe symptoms.")
        else:
            st.warning(info.get("message", "Please check the medicine name and try again."))

    st.divider()
    with st.expander("Optional RxNorm identifier lookup (external service)"):
        st.caption("Only the typed medicine name is sent; never the prescription image. Matching an identifier does NOT verify the handwriting.")
        consent = st.checkbox("I consent to send the typed medicine name to RxNorm", key="rx_external_consent")
        if st.button("Check RxNorm", disabled=not (name.strip() and confirmed and consent), key="rx_rxnorm_button"):
            try:
                st.json(api("POST", "/prescription/rxnorm-lookup", json={
                    "medicine_name": name.strip(), "consent_external_lookup": True
                }))
            except Exception as exc:
                st.error(str(exc))
    st.caption("Prototype only; does not prescribe medication, provide patient-specific doses, or check medicine interactions.")

