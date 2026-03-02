import streamlit as st
import boto3
import time
import uuid
import io
import os
import json
from dotenv import load_dotenv

load_dotenv()

# ─── CONFIG ───────────────────────────────────────────────
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET  = os.getenv("S3_BUCKET_NAME")
AWS_KEY    = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY")

BOTO_KWARGS = dict(
    region_name=AWS_REGION,
    aws_access_key_id=AWS_KEY,
    aws_secret_access_key=AWS_SECRET,
)

s3         = boto3.client("s3", **BOTO_KWARGS)
transcribe = boto3.client("transcribe", **BOTO_KWARGS)
polly      = boto3.client("polly", **BOTO_KWARGS)

VOICES_ES = {
    "Conchita (es-ES, femenina)": {"id": "Conchita", "engines": ["standard"]},
    "Lucia (es-ES, femenina)":    {"id": "Lucia",    "engines": ["standard", "neural"]},
    "Enrique (es-ES, masculino)": {"id": "Enrique",  "engines": ["standard"]},
    "Mia (es-MX, femenina)":      {"id": "Mia",      "engines": ["standard", "neural"]},
    "Andres (es-MX, masculino)":  {"id": "Andres",   "engines": ["standard"]},
    "Lupe (es-US, femenina)":     {"id": "Lupe",     "engines": ["standard", "neural"]},
    "Pedro (es-US, masculino)":   {"id": "Pedro",    "engines": ["standard", "neural"]},
}

FORMATS = {
    "MP3  — compatible universal": "mp3",
    "OGG Vorbis — menor tamaño":   "ogg_vorbis",
    "PCM  — sin compresión":       "pcm",
}

MIME_MAP = {"mp3": "audio/mp3", "ogg_vorbis": "audio/ogg", "pcm": "audio/wav"}
EXT_MAP  = {"mp3": "mp3", "ogg_vorbis": "ogg", "pcm": "wav"}

# ─── HELPERS ──────────────────────────────────────────────
def upload_to_s3(audio_bytes, filename):
    s3.upload_fileobj(io.BytesIO(audio_bytes), S3_BUCKET, filename)
    return f"s3://{S3_BUCKET}/{filename}"

def start_transcription(s3_uri, job_name, media_format="wav"):
    transcribe.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={"MediaFileUri": s3_uri},
        MediaFormat=media_format,
        LanguageCode="es-US",
        OutputBucketName=S3_BUCKET,
    )

def wait_for_transcription(job_name):
    while True:
        resp   = transcribe.get_transcription_job(TranscriptionJobName=job_name)
        status = resp["TranscriptionJob"]["TranscriptionJobStatus"]
        if status == "COMPLETED":
            break
        elif status == "FAILED":
            return ""
        time.sleep(3)
    obj  = s3.get_object(Bucket=S3_BUCKET, Key=f"{job_name}.json")
    data = json.loads(obj["Body"].read())
    return data["results"]["transcripts"][0]["transcript"]

def synthesize_speech(text, voice_id, engine, output_format):
    response = polly.synthesize_speech(
        Text=text,
        OutputFormat=output_format,
        VoiceId=voice_id,
        Engine=engine,
    )
    return response["AudioStream"].read()

# ─── PAGE CONFIG & ESTILOS ────────────────────────────────
st.set_page_config(page_title="VOXLAB — Voz ↔ Texto", layout="wide")

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;700;800&family=DM+Mono:wght@300;400;500&family=Playfair+Display:wght@400;700&display=swap" rel="stylesheet">

<style>
  /* ── Reset & base ── */
  *, *::before, *::after { box-sizing: border-box; margin: 0; }

  .stApp {
    background-color: #F5F0E8;
    font-family: 'DM Mono', monospace;
  }

  /* Ocultar decoración por defecto de Streamlit */
  #MainMenu, footer, header { visibility: hidden; }
  .block-container { padding: 0 2rem 3rem 2rem !important; max-width: 1400px !important; }

  /* ── HEADER ── */
  .vox-header {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    border-bottom: 3px solid #1A1A1A;
    padding: 2.5rem 0 1rem 0;
    margin-bottom: 2.5rem;
    animation: fadeSlideDown 0.6s ease both;
  }
  .vox-logo {
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 3.8rem;
    color: #1A1A1A;
    letter-spacing: -0.04em;
    line-height: 1;
  }
  .vox-logo span { color: #E8422A; }
  .vox-tagline {
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    color: #888;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    padding-bottom: 0.4rem;
  }
  .vox-badge {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    background: #1A1A1A;
    color: #F5F0E8;
    padding: 0.3rem 0.75rem;
    border-radius: 2px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-bottom: 0.4rem;
  }

  /* ── COLUMN PANELS ── */
  .panel {
    background: #FFFEF9;
    border: 2px solid #1A1A1A;
    border-radius: 4px;
    padding: 1.8rem;
    box-shadow: 6px 6px 0px #1A1A1A;
    animation: fadeSlideUp 0.5s ease both;
  }
  .panel-right { animation-delay: 0.12s; }

  .panel-label {
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 1.1rem;
    color: #1A1A1A;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 1.4rem;
    padding-bottom: 0.6rem;
    border-bottom: 2px solid #1A1A1A;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  .panel-label .dot {
    width: 10px; height: 10px;
    border-radius: 50%;
    background: #E8422A;
    display: inline-block;
    flex-shrink: 0;
  }

  /* ── Section labels ── */
  .sec-label {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    font-weight: 500;
    color: #999;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    margin: 1.2rem 0 0.4rem 0;
  }

  /* ── Divider ── */
  hr { border: none; border-top: 1px solid #DDD8CC !important; margin: 1.2rem 0 !important; }

  /* ── Widgets ── */
  label, .stRadio > label { color: #555 !important; font-family: 'DM Mono', monospace !important; font-size: 0.8rem !important; }

  .stTextArea textarea {
    background: #F5F0E8 !important;
    border: 2px solid #1A1A1A !important;
    border-radius: 4px !important;
    color: #1A1A1A !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.88rem !important;
    line-height: 1.6 !important;
    transition: border-color 0.2s;
  }
  .stTextArea textarea:focus { border-color: #E8422A !important; outline: none !important; }

  .stSelectbox div[data-baseweb="select"] > div {
    background: #F5F0E8 !important;
    border: 2px solid #1A1A1A !important;
    border-radius: 4px !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.85rem !important;
    color: #1A1A1A !important;
  }

  .stRadio div[role="radiogroup"] label {
    background: #F5F0E8 !important;
    border: 1.5px solid #CCCAC2 !important;
    border-radius: 3px !important;
    padding: 0.35rem 0.8rem !important;
    color: #1A1A1A !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.78rem !important;
    margin-right: 0.4rem !important;
    transition: border-color 0.2s, background 0.2s;
  }
  .stRadio div[role="radiogroup"] label:hover { border-color: #E8422A !important; }

  /* ── Buttons ── */
  .stButton > button {
    width: 100%;
    background: #1A1A1A !important;
    color: #F5F0E8 !important;
    border: 2px solid #1A1A1A !important;
    border-radius: 4px !important;
    padding: 0.65rem 1.2rem !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 700 !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.06em !important;
    text-transform: uppercase !important;
    cursor: pointer !important;
    transition: background 0.2s, color 0.2s, transform 0.1s, box-shadow 0.1s;
    box-shadow: 3px 3px 0px #E8422A;
  }
  .stButton > button:hover {
    background: #E8422A !important;
    border-color: #E8422A !important;
    box-shadow: 3px 3px 0px #1A1A1A !important;
  }
  .stButton > button:active { transform: translate(2px, 2px); box-shadow: 1px 1px 0px #E8422A !important; }
  .stButton > button:disabled { opacity: 0.35 !important; box-shadow: none !important; cursor: not-allowed !important; }

  .stDownloadButton > button {
    background: transparent !important;
    color: #1A1A1A !important;
    border: 2px solid #1A1A1A !important;
    border-radius: 4px !important;
    width: 100% !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 700 !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.06em !important;
    text-transform: uppercase !important;
    padding: 0.6rem 1.2rem !important;
    box-shadow: 3px 3px 0px #1A1A1A;
    transition: background 0.2s, color 0.2s;
  }
  .stDownloadButton > button:hover {
    background: #1A1A1A !important;
    color: #F5F0E8 !important;
  }

  /* ── Alerts ── */
  .stSuccess {
    background: #F0FAF0 !important;
    border-left: 4px solid #2D7D46 !important;
    border-radius: 4px !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.82rem !important;
    color: #1A1A1A !important;
  }
  .stInfo {
    background: #F0F4FA !important;
    border-left: 4px solid #2563EB !important;
    border-radius: 4px !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.82rem !important;
    color: #1A1A1A !important;
  }
  .stWarning {
    background: #FFF8EC !important;
    border-left: 4px solid #D97706 !important;
    border-radius: 4px !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.82rem !important;
  }
  .stError {
    background: #FEF2F2 !important;
    border-left: 4px solid #E8422A !important;
    border-radius: 4px !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.82rem !important;
  }

  /* ── File uploader ── */
  [data-testid="stFileUploader"] {
    border: 2px dashed #CCCAC2 !important;
    border-radius: 4px !important;
    background: #F5F0E8 !important;
    transition: border-color 0.2s;
  }
  [data-testid="stFileUploader"]:hover { border-color: #E8422A !important; }

  /* ── Audio player ── */
  audio {
    width: 100% !important;
    border-radius: 4px !important;
    margin-top: 0.5rem !important;
    border: 1.5px solid #DDD8CC;
    background: #F5F0E8;
  }

  /* ── Caption ── */
  .stCaption {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.75rem !important;
    color: #AAA !important;
  }

  /* ── Spinner ── */
  .stSpinner > div { border-top-color: #E8422A !important; }

  /* ── Animations ── */
  @keyframes fadeSlideDown {
    from { opacity: 0; transform: translateY(-18px); }
    to   { opacity: 1; transform: translateY(0); }
  }
  @keyframes fadeSlideUp {
    from { opacity: 0; transform: translateY(18px); }
    to   { opacity: 1; transform: translateY(0); }
  }

  /* ── Status strip ── */
  .status-strip {
    display: flex;
    align-items: center;
    gap: 1.5rem;
    font-family: 'DM Mono', monospace;
    font-size: 0.68rem;
    color: #AAA;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin-bottom: 2.5rem;
    padding-bottom: 0;
  }
  .status-strip .alive { color: #2D7D46; }
  .status-strip .alive::before { content: "● "; }
  .status-strip .sep { color: #DDD; }

  /* ── Number accent ── */
  .step-num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px; height: 22px;
    background: #E8422A;
    color: #fff;
    font-family: 'Syne', sans-serif;
    font-weight: 800;
    font-size: 0.7rem;
    border-radius: 2px;
    flex-shrink: 0;
  }
</style>
""", unsafe_allow_html=True)

# ─── INICIALIZAR SESSION STATE ─────────────────────────────
if "transcribed_text" not in st.session_state:
    st.session_state["transcribed_text"] = ""
if "polly_audio" not in st.session_state:
    st.session_state["polly_audio"] = None
if "polly_format" not in st.session_state:
    st.session_state["polly_format"] = "mp3"
if "polly_mime" not in st.session_state:
    st.session_state["polly_mime"] = "audio/mp3"

# ─── HEADER ───────────────────────────────────────────────
st.markdown("""
<div class="vox-header">
  <div>
    <div class="vox-logo">VOX<span>LAB</span></div>
    <div class="vox-tagline">Motor de conversión de voz &amp; texto</div>
  </div>
  <div style="display:flex;flex-direction:column;align-items:flex-end;gap:0.4rem;padding-bottom:0.3rem">
    <div class="vox-badge">AWS Powered</div>
    <div class="vox-tagline">S3 · Transcribe · Polly</div>
  </div>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="status-strip">
  <span class="alive">Servicio activo</span>
  <span class="sep">|</span>
  <span>Idioma: es-US</span>
  <span class="sep">|</span>
  <span>7 voces disponibles</span>
  <span class="sep">|</span>
  <span>Formatos: MP3 · OGG · PCM</span>
</div>
""", unsafe_allow_html=True)

col_left, col_right = st.columns([1, 1], gap="large")

# ════════════════════════════════════════════
# COLUMNA IZQUIERDA — AUDIO → TEXTO
# ════════════════════════════════════════════
with col_left:
    st.markdown("""
    <div class="panel">
      <div class="panel-label"><span class="dot"></span> Audio → Texto</div>
    </div>
    """, unsafe_allow_html=True)

    # workaround: usar st nativo dentro del col, el panel es decorativo via markdown arriba
    # Realmente envolvemos todo en un div con borde vía CSS de columna
    st.markdown('<style>[data-testid="column"]:first-child > div:first-child { background:#FFFEF9; border:2px solid #1A1A1A; border-radius:4px; padding:1.8rem; box-shadow:6px 6px 0px #1A1A1A; }</style>', unsafe_allow_html=True)

    st.markdown('<div class="sec-label">① Fuente de audio</div>', unsafe_allow_html=True)
    input_method = st.radio(
        "Método",
        ["📁 Subir archivo", "🎤 Grabar en vivo"],
        horizontal=True,
        label_visibility="collapsed",
    )

    audio_bytes  = None
    media_format = "wav"

    if input_method == "📁 Subir archivo":
        uploaded = st.file_uploader("Arrastra o selecciona un archivo", type=["wav", "mp3"])
        if uploaded:
            ext          = uploaded.name.split(".")[-1].lower()
            media_format = ext
            audio_bytes  = uploaded.read()
            st.audio(audio_bytes, format=f"audio/{ext}")
    else:
        try:
            from audio_recorder_streamlit import audio_recorder
            st.caption("Haz clic en el micrófono para grabar")
            recorded = audio_recorder(pause_threshold=2.0, sample_rate=16_000, icon_size="2x")
            if recorded:
                audio_bytes  = recorded
                media_format = "wav"
                st.audio(audio_bytes, format="audio/wav")
        except ImportError:
            st.warning("Instala `audio-recorder-streamlit` para grabar.")

    st.markdown("---")

    btn_transcribe = st.button(
        "▶  Transcribir con Amazon Transcribe",
        disabled=(audio_bytes is None),
        key="btn_transcribe",
    )

    if btn_transcribe and audio_bytes:
        job_name = f"job-{uuid.uuid4().hex[:8]}"
        filename = f"audio/{job_name}.{media_format}"
        with st.spinner("Subiendo a S3..."):
            s3_uri = upload_to_s3(audio_bytes, filename)
        st.success(f"Subido → {s3_uri}")
        start_transcription(s3_uri, job_name, media_format)
        with st.spinner("Transcribiendo... puede tardar unos segundos"):
            result = wait_for_transcription(job_name)
        if result:
            st.session_state["transcribed_text"] = result
            st.success("¡Transcripción lista!")
            st.rerun()
        else:
            st.error("Error en la transcripción.")

    st.markdown("---")

    st.markdown('<div class="sec-label">② Texto transcrito — editable</div>', unsafe_allow_html=True)
    transcribed_display = st.text_area(
        "Texto transcrito",
        value=st.session_state["transcribed_text"],
        height=200,
        placeholder="El texto aparecerá aquí después de transcribir...",
        label_visibility="collapsed",
    )
    if transcribed_display != st.session_state["transcribed_text"]:
        st.session_state["transcribed_text"] = transcribed_display

# ════════════════════════════════════════════
# COLUMNA DERECHA — TEXTO → AUDIO
# ════════════════════════════════════════════
with col_right:
    st.markdown("""
    <div class="panel panel-right">
      <div class="panel-label"><span class="dot"></span> Texto → Audio (Polly)</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec-label">① Texto a convertir en voz</div>', unsafe_allow_html=True)
    polly_text = st.text_area(
        "Texto para Polly",
        value=st.session_state["transcribed_text"],
        height=130,
        placeholder="Escribe aquí o usa la transcripción de la izquierda...",
        label_visibility="collapsed",
    )

    st.markdown("---")

    st.markdown('<div class="sec-label">② Configuración de voz</div>', unsafe_allow_html=True)

    voice_label = st.selectbox("Voz", list(VOICES_ES.keys()))
    voice_info  = VOICES_ES[voice_label]
    voice_id    = voice_info["id"]
    engines_disponibles = voice_info["engines"]

    engine_labels = []
    for e in engines_disponibles:
        if e == "standard":
            engine_labels.append("⚙ Standard — rápido y económico")
        else:
            engine_labels.append("◈ Neural — más natural (mayor costo)")

    engine_selected = st.radio("Motor", engine_labels, horizontal=True)
    engine = engines_disponibles[engine_labels.index(engine_selected)]

    if engine == "neural":
        st.info("Neural genera voz más realista pero tiene un costo mayor en AWS.")

    format_label  = st.selectbox("Formato de salida", list(FORMATS.keys()))
    output_format = FORMATS[format_label]

    st.markdown("---")

    btn_polly = st.button(
        "▶  Generar Audio con Polly",
        disabled=not polly_text.strip(),
        key="btn_polly",
    )

    if btn_polly and polly_text.strip():
        with st.spinner("Generando voz con Amazon Polly..."):
            audio_out = synthesize_speech(polly_text, voice_id, engine, output_format)
        st.session_state["polly_audio"]  = audio_out
        st.session_state["polly_format"] = output_format
        st.session_state["polly_mime"]   = MIME_MAP[output_format]
        st.success(f"Generado — voz: {voice_id} · motor: {engine} · formato: {output_format}")

    st.markdown('<div class="sec-label">③ Audio generado</div>', unsafe_allow_html=True)

    if st.session_state["polly_audio"]:
        st.audio(
            st.session_state["polly_audio"],
            format=st.session_state["polly_mime"],
        )
        file_ext = EXT_MAP.get(st.session_state["polly_format"], "mp3")
        st.download_button(
            label=f"↓ Descargar .{file_ext}",
            data=st.session_state["polly_audio"],
            file_name=f"polly_output.{file_ext}",
            mime=st.session_state["polly_mime"],
        )
    else:
        st.caption("El audio generado aparecerá aquí después de hacer clic en Generar.")