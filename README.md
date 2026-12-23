# StudyMate
# StudyMate AI

A student-friendly Streamlit app with four tools:
1. YouTube video to two-speaker podcast script (spoken audio is optional and depends on Gemini TTS model access).
2. Study Centre: summaries, notes, flashcards, MCQs and important questions from uploaded files.
3. Smart DOCX editor: proposes exact text replacements for review before downloading.
4. Chat with an uploaded file.

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Install packages:
   `pip install -r requirements.txt`
4. Create `.streamlit/secrets.toml` and add:
   `GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"`
5. Run:
   `streamlit run app.py`

## Deploy on Streamlit Community Cloud
1. Upload these project files to a GitHub repository.
2. Go to https://share.streamlit.io/ and connect your GitHub account.
3. Select the repository and `app.py` as the main file.
4. In Advanced settings / Secrets, add:
   `GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"`
5. Deploy.

## Optional model settings
You can add these to Streamlit Secrets if needed:
`GEMINI_MODEL = "gemini-2.5-flash"`
`GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"`

Model availability and free quotas depend on your Google AI Studio account, region and current Google policies. If a model is unavailable, change the model name to one available to your API key.

## Important limitations
- Gemini must be able to access the public YouTube video URL. Private, restricted or unsupported videos may fail.
- Audio generation is optional; the written podcast script can still be used if TTS is unavailable.
- Scanned PDFs need OCR before their text can be used.
- DOCX edits should be reviewed carefully. Complex layouts, headers, footers, text boxes and tracked changes may need manual checking.
- Do not commit API keys to GitHub. Add them only through Streamlit Secrets.
