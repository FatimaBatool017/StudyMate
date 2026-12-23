import io
import json
import re
import wave
from pathlib import Path

import streamlit as st
from docx import Document
from pptx import Presentation
from pypdf import PdfReader
from google import genai
from google.genai import types

st.set_page_config(page_title="StudyMate AI", page_icon="📚", layout="wide")

# ---------- Configuration ----------
TEXT_MODEL = st.secrets.get("GEMINI_MODEL", "gemini-2.5-flash")
TTS_MODEL = st.secrets.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")

# ---------- Styling ----------
st.markdown("""
<style>
.stApp { background: #f7f4ee; color: #302a25; }
[data-testid="stSidebar"] { background: #eee6d9; }
h1, h2, h3 { color: #49392e; }
.stButton button, .stDownloadButton button {
  background: #76583f; color: white; border: 0; border-radius: 10px;
}
.stButton button:hover, .stDownloadButton button:hover {
  background: #5d4432; color: white;
}
div[data-testid="stFileUploader"] {
  background: #fffdf8; border-radius: 12px; padding: 8px;
}
</style>
""", unsafe_allow_html=True)

st.title("📚 StudyMate AI")
st.caption("Your personal study, podcast and document assistant.")
st.info("Add your Gemini API key in Streamlit Secrets to use the AI features. Never paste your key into the app or share it.")

# ---------- Gemini helpers ----------
def get_client():
    key = st.secrets.get("GEMINI_API_KEY", "")
    if not key or not str(key).strip():
        raise RuntimeError("Gemini API key is missing. Add GEMINI_API_KEY in Streamlit → Manage app → Settings → Secrets.")
    return genai.Client(api_key=str(key).strip())

def ask(prompt, model=None):
    response = get_client().models.generate_content(
        model=model or TEXT_MODEL,
        contents=prompt
    )
    if not response.text:
        raise RuntimeError("Gemini returned an empty response. Please try again with a shorter input.")
    return response.text

def extract_json(text):
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start >= 0 and end > start:
        cleaned = cleaned[start:end + 1]
    return json.loads(cleaned)

# ---------- File readers ----------
def read_uploaded_file(upload):
    data = upload.getvalue()
    name = upload.name.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif name.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        text = "\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            for row in table.rows:
                text += "\n" + " | ".join(cell.text for cell in row.cells)
    elif name.endswith(".pptx"):
        prs = Presentation(io.BytesIO(data))
        chunks = []
        for number, slide in enumerate(prs.slides, 1):
            chunks.append(f"SLIDE {number}")
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    chunks.append(shape.text)
                if getattr(shape, "has_table", False):
                    for row in shape.table.rows:
                        chunks.append(" | ".join(cell.text for cell in row.cells))
        text = "\n".join(chunks)
    else:
        text = data.decode("utf-8", errors="ignore")
    if not text.strip():
        raise ValueError("No readable text was found. Scanned PDFs may need OCR before upload.")
    return text[:100000]

def file_context(upload):
    return read_uploaded_file(upload)

# ---------- Audio helper ----------
def pcm_to_wav(pcm_bytes, sample_rate=24000):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm_bytes)
    return output.getvalue()

def make_two_speaker_audio(turns):
    voice_config = types.SpeechConfig(
        multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
            speaker_voice_configs=[
                types.SpeakerVoiceConfig(
                    speaker="Host",
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
                    )
                ),
                types.SpeakerVoiceConfig(
                    speaker="Guest",
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                    )
                ),
            ]
        )
    )
    parts = []
    for turn in turns:
        parts.append(types.Part(
            text=turn["text"],
            speech_metadata=types.SpeechMetadata(speaker=turn["speaker"])
        ))
    response = get_client().models.generate_content(
        model=TTS_MODEL,
        contents=[types.Content(role="user", parts=parts)],
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=voice_config
        )
    )
    for candidate in response.candidates or []:
        for part in candidate.content.parts:
            if part.inline_data and part.inline_data.data:
                return pcm_to_wav(part.inline_data.data)
    raise RuntimeError("The TTS model did not return audio. You can still use the podcast script.")

# ---------- Sidebar ----------
pages = [
    "🏠 Home",
    "🎧 YouTube Podcast",
    "📝 Study Centre",
    "✏️ Smart Document Editor",
    "💬 Chat with a File",
]
choice = st.sidebar.radio("Choose a tool", pages)
st.sidebar.markdown("---")
st.sidebar.caption("StudyMate AI • Student project")
st.sidebar.caption("Your uploaded files are processed for the current session.")

if choice == "🏠 Home":
    st.subheader("Welcome to StudyMate AI")
    st.write("Choose a tool from the sidebar to get started.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### 🎧 YouTube Podcast")
        st.write("Create a two-person podcast script from a public YouTube video.")
        st.markdown("### 📝 Study Centre")
        st.write("Make summaries, study notes, flashcards and MCQs from your files.")
    with c2:
        st.markdown("### ✏️ Smart Document Editor")
        st.write("Suggest and preview specific edits to Word documents.")
        st.markdown("### 💬 Chat with a File")
        st.write("Ask questions using the contents of your uploaded material.")
    st.warning("AI answers can make mistakes. Always review generated content and document edits before using them officially.")

elif choice == "🎧 YouTube Podcast":
    st.subheader("Turn a YouTube video into a podcast")
    url = st.text_input("Public YouTube video URL", placeholder="https://www.youtube.com/watch?v=...")
    col1, col2 = st.columns(2)
    with col1:
        language = st.selectbox("Podcast language", ["English", "Urdu", "Pashto", "Arabic", "Spanish", "French"])
    with col2:
        minutes = st.slider("Approximate podcast length (minutes)", 1, 8, 3)
    if st.button("Create podcast", type="primary"):
        if not re.match(r"^https?://(www\.)?(youtube\.com|youtu\.be)/", url.strip()):
            st.error("Please enter a valid public YouTube URL.")
        else:
            try:
                with st.spinner("Gemini is reviewing the video and writing the podcast..."):
                    video_part = types.Part.from_uri(file_uri=url.strip(), mime_type="video/mp4")
                    prompt = f"""
Create a friendly educational podcast conversation based ONLY on this video.
Language: {language}. Target length: about {minutes} minutes.
There must be exactly two speakers named Host and Guest.
Return ONLY valid JSON in this format:
{{"title":"...", "summary":"...", "turns":[{{"speaker":"Host","text":"..."}},{{"speaker":"Guest","text":"..."}}]}}
Use several alternating turns. Do not invent facts not supported by the video.
"""
                    raw = ask([video_part, prompt])
                    result = extract_json(raw)
                    st.session_state["podcast_result"] = result
                    st.session_state.pop("podcast_audio", None)
            except Exception as e:
                st.error(f"Could not create the podcast: {e}")
                st.caption("The video must be public and accessible to Gemini. Some videos, age-restricted videos, or videos with access limits may not work.")
    result = st.session_state.get("podcast_result")
    if result:
        st.markdown(f"### {result.get('title', 'Your podcast')}")
        st.markdown(result.get("summary", ""))
        for turn in result.get("turns", []):
            speaker = turn.get("speaker", "Speaker")
            st.markdown(f"**{speaker}:** {turn.get('text', '')}")
        if st.button("Generate spoken audio"):
            try:
                with st.spinner("Generating two-speaker audio..."):
                    st.session_state["podcast_audio"] = make_two_speaker_audio(result["turns"])
            except Exception as e:
                st.error(f"Audio generation is unavailable: {e}")
                st.info("Your written podcast script is still available above. TTS model access and quota may vary.")
        if st.session_state.get("podcast_audio"):
            st.audio(st.session_state["podcast_audio"], format="audio/wav")
            st.download_button("Download podcast audio", st.session_state["podcast_audio"], "studymate_podcast.wav")
        st.download_button("Download podcast script", json.dumps(result, ensure_ascii=False, indent=2), "podcast_script.json")

elif choice == "📝 Study Centre":
    st.subheader("Study Centre")
    upload = st.file_uploader("Upload PDF, DOCX, PPTX or TXT", type=["pdf", "docx", "pptx", "txt"], key="study_upload")
    task = st.selectbox("What would you like to create?", ["Summary", "Study notes", "Flashcards", "MCQs", "Important questions"])
    language = st.selectbox("Output language", ["Simple English", "Urdu", "Pashto"], key="study_language")
    count = st.slider("Number of flashcards or MCQs", 5, 30, 10)
    if st.button("Generate study material", type="primary"):
        if not upload:
            st.warning("Please upload a file first.")
        else:
            try:
                with st.spinner("Reading your material and preparing study content..."):
                    source = file_context(upload)
                    instructions = {
                        "Summary": "Write a clear summary with useful headings and key points.",
                        "Study notes": "Create organized, exam-friendly study notes with headings and simple explanations.",
                        "Flashcards": f"Create exactly {count} flashcards. Format each as **Q:** question then **A:** answer.",
                        "MCQs": f"Create exactly {count} multiple-choice questions. Give four options, identify the correct answer, and explain briefly.",
                        "Important questions": "List important short and long exam questions with answers based only on the source."
                    }
                    output = ask(f"""Use ONLY the supplied source. Do not add outside facts.
Write in {language}. {instructions[task]}
If information is missing, say it is not provided in the source.
SOURCE:
{source}""")
                    st.session_state["study_output"] = output
                    st.session_state["study_filename"] = task.lower().replace(" ", "_") + ".md"
            except Exception as e:
                st.error(f"Could not generate study material: {e}")
    if st.session_state.get("study_output"):
        st.markdown(st.session_state["study_output"])
        st.download_button("Download study material", st.session_state["study_output"], st.session_state.get("study_filename", "study_material.md"))

elif choice == "✏️ Smart Document Editor":
    st.subheader("Make only the changes you request")
    st.write("Upload a Word document, describe the exact change, review the proposed edit, and download the edited copy.")
    upload = st.file_uploader("Upload a Word document (.docx)", type=["docx"], key="edit_upload")
    instruction = st.text_area("What exactly should be changed?", placeholder="Example: In agenda item 3, change the meeting date from 5 May to 12 May.")
    if st.button("Find requested changes", type="primary"):
        if not upload or not instruction.strip():
            st.warning("Upload a Word document and describe the change.")
        else:
            try:
                doc_text = read_uploaded_file(upload)
                prompt = f"""You are a careful document editor. Use ONLY this document.
Make ONLY the exact change requested. Do not rewrite, correct grammar, add facts, or change anything else.
Return ONLY a JSON array. Each item must have "old" (exact text to find) and "new" (replacement text).
If the target is unclear or not found, return [].
REQUEST: {instruction}
DOCUMENT:
{doc_text}
"""
                edits = extract_json(ask(prompt))
                st.session_state["edit_plan"] = edits
                st.session_state["edit_source"] = upload.getvalue()
                st.session_state["edit_name"] = upload.name
            except Exception as e:
                st.error(f"Could not prepare the edit: {e}")
    edits = st.session_state.get("edit_plan")
    if edits is not None:
        if not edits:
            st.warning("No exact change was identified. Try describing the agenda item and current wording more clearly.")
        else:
            st.markdown("### Review proposed changes")
            accepted = []
            for i, edit in enumerate(edits):
                st.markdown(f"**Before:** {edit.get('old', '')}")
                st.markdown(f"**After:** {edit.get('new', '')}")
                if st.checkbox("Apply this change", value=True, key=f"approve_edit_{i}"):
                    accepted.append(edit)
                st.divider()
            if st.button("Apply approved changes and prepare download"):
                try:
                    doc = Document(io.BytesIO(st.session_state["edit_source"]))
                    applied = 0
                    for edit in accepted:
                        old, new = edit.get("old", ""), edit.get("new", "")
                        if not old:
                            continue
                        found = False
                        for paragraph in doc.paragraphs:
                            # Preserve formatting when the exact text is contained in one run.
                            for run in paragraph.runs:
                                if old in run.text:
                                    run.text = run.text.replace(old, new, 1)
                                    applied += 1
                                    found = True
                                    break
                            if found:
                                break
                        if not found:
                            # Safe fallback: replace paragraph text only when exact phrase is in it.
                            for paragraph in doc.paragraphs:
                                if old in paragraph.text:
                                    paragraph.text = paragraph.text.replace(old, new, 1)
                                    applied += 1
                                    break
                    if applied == 0:
                        st.error("No approved text could be matched exactly. The original file was not changed.")
                    else:
                        output = io.BytesIO()
                        doc.save(output)
                        st.success(f"Prepared {applied} change(s). Please review the downloaded document.")
                        st.download_button("Download edited Word document", output.getvalue(), "edited_" + st.session_state["edit_name"])
                except Exception as e:
                    st.error(f"Could not apply edits: {e}")
    st.caption("The editor works with DOCX text. Complex layouts, text boxes, headers and tracked changes should be checked manually after download.")

elif choice == "💬 Chat with a File":
    st.subheader("Chat with your study material")
    upload = st.file_uploader("Upload PDF, DOCX, PPTX or TXT", type=["pdf", "docx", "pptx", "txt"], key="chat_upload")
    if upload:
        try:
            source = file_context(upload)
            if st.session_state.get("chat_file_name") != upload.name:
                st.session_state["chat_history"] = []
                st.session_state["chat_file_name"] = upload.name
            for item in st.session_state.get("chat_history", []):
                with st.chat_message(item["role"]):
                    st.markdown(item["content"])
            question = st.chat_input("Ask a question about this file")
            if question:
                st.session_state["chat_history"].append({"role": "user", "content": question})
                with st.chat_message("user"):
                    st.markdown(question)
                history = "\n".join(f"{m['role']}: {m['content']}" for m in st.session_state["chat_history"][-8:])
                try:
                    with st.spinner("Finding the answer in your file..."):
                        answer = ask(f"""Answer using ONLY the uploaded material. If the answer is not in it, say so.
UPLOADED MATERIAL:
{source}
RECENT CHAT:
{history}
""")
                    st.session_state["chat_history"].append({"role": "assistant", "content": answer})
                    with st.chat_message("assistant"):
                        st.markdown(answer)
                except Exception as e:
                    st.error(f"Chat error: {e}")
        except Exception as e:
            st.error(f"Could not read this file: {e}")
    else:
        st.caption("Upload a file to begin asking questions.")
