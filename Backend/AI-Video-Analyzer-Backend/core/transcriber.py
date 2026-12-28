import whisper
import os
import requests
from abc import ABC, abstractmethod
from pydub import AudioSegment

# Sarvam's sync STT-translate API rejects audio longer than 30s.
# We slice each chunk into 25s pieces (with a 5s safety margin) before sending.
SARVAM_PIECE_SECONDS = 25


WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")


SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")
SARVAM_STT_TRANSLATE_URL = "https://api.sarvam.ai/speech-to-text-translate"
SARVAM_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v2.5")

_model = None


def load_model():

    global _model  

    if _model is None: 
        print(f"Loading Whisper model: {WHISPER_MODEL} ...")
        _model = whisper.load_model(WHISPER_MODEL) 
        print("Whisper model loaded.")
    return _model 


def transcribe_chunk_whisper(chunk_path: str) -> str:

    model = load_model()  

    result = model.transcribe(chunk_path, task="transcribe")  
    return result["text"]  


def _send_to_sarvam(piece_path: str) -> str:
    """Send one ≤30s WAV file to Sarvam and return the English transcript."""
    headers = {"api-subscription-key": SARVAM_API_KEY}

    with open(piece_path, "rb") as f:
        files = {"file": (os.path.basename(piece_path), f, "audio/wav")}
        data = {"model": SARVAM_MODEL, "with_diarization": "false"}
        response = requests.post(
            SARVAM_STT_TRANSLATE_URL,
            headers=headers,
            files=files,
            data=data,
            timeout=120,
        )

    if not response.ok:
        print(f"\n❌ Sarvam returned {response.status_code}")
        print(f"Response body: {response.text}\n")
        response.raise_for_status()

    return response.json().get("transcript", "")


def transcribe_chunk_sarvam(chunk_path: str) -> str:
    """
    Sarvam sync API only accepts ≤30s audio. We split this chunk into
    25-second pieces, send each separately, and join the transcripts.
    """
    if not SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is not set in environment / .env")

    audio = AudioSegment.from_wav(chunk_path)
    piece_ms = SARVAM_PIECE_SECONDS * 1000

    full_text = ""
    total_pieces = (len(audio) + piece_ms - 1) // piece_ms

    for i, start in enumerate(range(0, len(audio), piece_ms)):
        piece = audio[start: start + piece_ms]
        piece_path = f"{chunk_path}_sv_{i}.wav"
        piece.export(piece_path, format="wav")

        try:
            print(f"  → Sarvam piece {i + 1}/{total_pieces} ...")
            full_text += _send_to_sarvam(piece_path) + " "
        finally:
            if os.path.exists(piece_path):
                os.remove(piece_path)

    return full_text.strip()

   



class ITranscriptionStrategy(ABC):
    """Behavior contract for a speech-to-text provider."""

    @abstractmethod
    def transcribe_chunk(self, chunk_path: str) -> str:
        """Transcribe one prepared audio chunk."""


class WhisperStrategy(ITranscriptionStrategy):
    """Local Whisper transcription strategy for English audio."""

    def transcribe_chunk(self, chunk_path: str) -> str:
        return transcribe_chunk_whisper(chunk_path)


class SarvamStrategy(ITranscriptionStrategy):
    """Sarvam translation/transcription strategy for Hindi or Hinglish audio."""

    def transcribe_chunk(self, chunk_path: str) -> str:
        return transcribe_chunk_sarvam(chunk_path)


class TranscriberFactory:
    """Create the transcription strategy required by the selected language."""

    @staticmethod
    def create(language: str = "english") -> ITranscriptionStrategy:
        normalized_language = (language or "english").strip().lower()
        if normalized_language in {"hinglish", "hindi"}:
            return SarvamStrategy()
        return WhisperStrategy()


def transcribe_chunk(chunk_path: str, language: str = "english") -> str:
    """Select a provider strategy and transcribe a single chunk."""
    return TranscriberFactory.create(language).transcribe_chunk(chunk_path)


def transcribe_all(chunks: list, language: str = "english") -> str:
    """Transcribe chunks with one strategy selected for the whole input."""
    strategy = TranscriberFactory.create(language)
    engine = "Sarvam AI" if isinstance(strategy, SarvamStrategy) else "Whisper"
    print(f"Using {engine} for transcription.")

    transcript_parts = []
    for index, chunk in enumerate(chunks):
        print(f"Transcribing chunk {index + 1}/{len(chunks)}...")
        transcript_parts.append(strategy.transcribe_chunk(chunk))

    print("Transcription complete.")
    return " ".join(part.strip() for part in transcript_parts if part and part.strip())
