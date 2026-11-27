import time
import streamlit as st
from io import BytesIO
from deep_translator import GoogleTranslator, MyMemoryTranslator
from gtts import gTTS

st.set_page_config(page_title="Language Translator", page_icon="🌐")
st.title("🌐 Language Translation Tool")
st.caption("Translate text between 100+ languages, copy the result, or listen to it.")


@st.cache_data
def get_languages():
    """Return supported languages as {name: code}."""
    return GoogleTranslator().get_supported_languages(as_dict=True)


def chunk_text(text, size=450):
    """Split long text into small pieces (the backup translator has a length limit)."""
    chunks, current = [], ""
    for word in text.split(" "):
        if len(current) + len(word) + 1 > size and current:
            chunks.append(current)
            current = word
        else:
            current = (current + " " + word).strip() if current else word
    if current:
        chunks.append(current)
    return chunks or [text]


def translate_with_google(text, source, target):
    """Main translator. Retries once after a short wait if Google is busy."""
    last_error = None
    for attempt in range(2):
        try:
            return GoogleTranslator(source=source, target=target).translate(text)
        except Exception as e:
            last_error = e
            time.sleep(2)
    raise last_error


def mymemory_candidates(name, code):
    """MyMemory uses its own language codes (like en-GB), so look them up."""
    try:
        from deep_translator.constants import MY_MEMORY_LANGUAGES_TO_CODES as MM
    except Exception:
        MM = {}
    found = []
    if name in MM:
        found.append(MM[name])
    for key, value in MM.items():
        if key.startswith(name) and value not in found:
            found.append(value)
    for extra in (name, code):
        if extra not in found:
            found.append(extra)
    return found


def translate_with_backup(text, source_name, target_name, source_code, target_code):
    """Backup translator (MyMemory). Used automatically if Google fails."""
    if source_name == "auto detect":
        src_options = ["auto"]
    else:
        src_options = mymemory_candidates(source_name, source_code)
    tgt_options = mymemory_candidates(target_name, target_code)

    last_error = None
    for src in src_options:
        for tgt in tgt_options:
            try:
                translator = MyMemoryTranslator(source=src, target=tgt)
            except Exception as e:
                last_error = e  # this language spelling is not accepted, try next
                continue
            parts = [translator.translate(chunk) for chunk in chunk_text(text)]
            return " ".join(parts)
    raise last_error


try:
    languages = get_languages()
except Exception as e:
    st.error(f"Could not load the language list. Check your internet connection. ({e})")
    st.stop()

names = sorted(languages.keys())

# Language selection
col1, col2 = st.columns(2)
with col1:
    source_name = st.selectbox("From", ["auto detect"] + names)
with col2:
    default_idx = names.index("malayalam") if "malayalam" in names else 0
    target_name = st.selectbox("To", names, index=default_idx)

# Text input
text = st.text_area("Enter text to translate", height=150, max_chars=5000)

# Translate
if st.button("Translate", type="primary"):
    if not text.strip():
        st.warning("Please enter some text.")
    else:
        source = "auto" if source_name == "auto detect" else languages[source_name]
        target = languages[target_name]
        with st.spinner("Translating..."):
            try:
                result = translate_with_google(text, source, target)
                used = "Google Translate"
            except Exception:
                try:
                    result = translate_with_backup(
                        text, source_name, target_name, source, target
                    )
                    used = "MyMemory (backup)"
                except Exception as e:
                    result = None
                    st.error(
                        "Translation failed on both services. "
                        "Please wait a minute and try again. "
                        f"Details: {e}"
                    )
        if result:
            st.session_state["result"] = result
            st.session_state["target_code"] = target
            st.session_state["used"] = used
            st.session_state.pop("audio", None)

# Output
if "result" in st.session_state:
    st.subheader("Translation")
    st.success(st.session_state["result"])
    st.caption(f"Translated using: {st.session_state.get('used', 'Google Translate')}")

    st.caption("Use the copy icon at the top right of the box below to copy the text:")
    st.code(st.session_state["result"], language=None)

    if st.button("🔊 Listen"):
        try:
            audio = BytesIO()
            gTTS(st.session_state["result"], lang=st.session_state["target_code"]).write_to_fp(audio)
            st.session_state["audio"] = audio.getvalue()
        except Exception:
            st.warning("Speech is not available for this language.")

    if "audio" in st.session_state:
        st.audio(st.session_state["audio"], format="audio/mp3")