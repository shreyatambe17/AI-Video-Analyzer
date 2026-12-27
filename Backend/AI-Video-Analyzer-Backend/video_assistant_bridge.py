
"""
Video Assistant Bridge
Connects the FastAPI backend with the AI Video Analyzer pipeline.

Important:
- Does not use another video's ChromaDB transcript as fallback.
- Does not generate fake transcripts.
- Does not search a shared vector database for chat answers.
- Uses the transcript belonging to the current video.
"""

import os
import re
import sys
import importlib.util
from datetime import timedelta
from pathlib import Path
from typing import Dict, Any, List


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

ASSISTANT_DIR = (
    ROOT_DIR / "AI-summarizer-main" / "AI-Video-Assistant--main"
)

if ASSISTANT_DIR.exists() and str(ASSISTANT_DIR) not in sys.path:
    sys.path.insert(0, str(ASSISTANT_DIR))


# --------------------------------------------------
# API KEY CONFIGURATION
# --------------------------------------------------

if not os.getenv("GOOGLE_API_KEY") and os.getenv("GEMINI_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.getenv("GEMINI_API_KEY", "")


# --------------------------------------------------
# CHROMADB COMPATIBILITY FUNCTIONS
# --------------------------------------------------
# These functions are retained for compatibility.
# They intentionally do not access a shared collection,
# because it could contain another video's transcript.


def get_chroma_collection(collection_name: str = "meeting_transcript"):
    print(
        "[VideoAssistantBridge] Shared ChromaDB access disabled "
        "to prevent cross-video data contamination."
    )
    return None


def query_vector_store_direct(
    query_text: str,
    n_results: int = 3
) -> List[Dict[str, Any]]:
    return []


# --------------------------------------------------
# YOUTUBE VIDEO ID
# --------------------------------------------------

def extract_youtube_video_id(source: str) -> str:
    if not source:
        return ""

    match = re.search(
        r"(?:v=|youtu\.be/|/shorts/|/embed/)"
        r"([A-Za-z0-9_-]{11})",
        source
    )

    return match.group(1) if match else ""


# --------------------------------------------------
# MAIN VIDEO PROCESSING PIPELINE
# --------------------------------------------------

def run_pipeline_safe(
    source: str,
    language: str = "english"
) -> Dict[str, Any]:

    transcript = ""
    title = ""
    summary = ""

    action_items = ""
    decisions = ""
    questions = ""

    chunks_count = 0
    used_engine = "Transcript Processing"

    # --------------------------------------------------
    # STEP 1: YOUTUBE CAPTIONS
    # --------------------------------------------------

    if source.startswith(("http://", "https://")):

        video_id = extract_youtube_video_id(source)

        if video_id:
            try:
                from youtube_transcript_api import YouTubeTranscriptApi

                print(
                    f"[VideoAssistantBridge] Fetching captions "
                    f"for video {video_id}"
                )

                fetched = YouTubeTranscriptApi().fetch(
                    video_id,
                    languages=["hi", "en"]
                )

                transcript = "\n".join(
                    (
                        f"[{str(timedelta(seconds=int(snippet.start)))}] "
                        f"{snippet.text}"
                    )
                    for snippet in fetched
                )

                if transcript.strip():
                    used_engine = "YouTube captions"
                    print("[VideoAssistantBridge] Captions retrieved.")

            except Exception as error:
                print(
                    "[VideoAssistantBridge] YouTube captions unavailable:",
                    error
                )

    # --------------------------------------------------
    # STEP 2: AUDIO PROCESSING
    # --------------------------------------------------

    chunks = []

    has_sarvam_key = bool(os.getenv("SARVAM_API_KEY"))

    can_transcribe_audio = (
        language.lower() in ["hindi", "hinglish"]
        and has_sarvam_key
    )

    can_transcribe_audio = (
        can_transcribe_audio
        or importlib.util.find_spec("whisper") is not None
    )

    if not transcript and (
        not source.startswith(("http://", "https://"))
        or can_transcribe_audio
    ):
        try:
            from utils.audio_processor import process_input

            print(
                f"[VideoAssistantBridge] Processing audio: {source}"
            )

            chunks = process_input(source)
            chunks_count = len(chunks)

            print(
                f"[VideoAssistantBridge] Created {chunks_count} chunks."
            )

        except Exception as error:
            print(
                "[VideoAssistantBridge] Audio processing unavailable:",
                error
            )

    # --------------------------------------------------
    # STEP 3: SPEECH TRANSCRIPTION
    # --------------------------------------------------

    if chunks:
        try:
            from core.transcriber import transcribe_all

            print(
                f"[VideoAssistantBridge] Transcribing "
                f"with language={language}"
            )

            transcript = transcribe_all(
                chunks,
                language=language
            )

            if transcript and transcript.strip():
                used_engine = f"Speech transcription ({language})"

        except Exception as error:
            print(
                "[VideoAssistantBridge] Transcription error:",
                error
            )

    # --------------------------------------------------
    # STEP 4: VALIDATE TRANSCRIPT
    # --------------------------------------------------

    transcript = transcript.strip() if transcript else ""

    if not transcript:
        print(
            "[VideoAssistantBridge] No transcript available. "
            "Returning empty transcript instead of unrelated content."
        )

    # --------------------------------------------------
    # STEP 5: TITLE GENERATION
    # --------------------------------------------------

    try:
        from core.summarizer import generate_title

        if transcript:
            title = generate_title(transcript)

    except Exception as error:
        print(
            "[VideoAssistantBridge] Title generation error:",
            error
        )

    if not title:
        if source.startswith(("http://", "https://")):
            title = "Video Lecture"
        else:
            title = Path(source).stem.replace("_", " ").replace("-", " ")
            title = title.title()

    # --------------------------------------------------
    # STEP 6: SUMMARIZATION
    # --------------------------------------------------

    if transcript:
        try:
            from core.summarizer import summarize

            summary = summarize(transcript)

        except Exception as error:
            print(
                "[VideoAssistantBridge] Summarization error:",
                error
            )

            # Only use text from this video's transcript.
            summary = transcript[:1500]

    # --------------------------------------------------
    # STEP 7: ACTION ITEMS AND DECISIONS
    # --------------------------------------------------

    if transcript:
        try:
            from core.extractor import (
                extract_action_items,
                extract_key_decisions,
                extract_questions
            )

            action_items = extract_action_items(transcript)
            decisions = extract_key_decisions(transcript)
            questions = extract_questions(transcript)

        except Exception as error:
            print(
                "[VideoAssistantBridge] Extraction error:",
                error
            )

            action_items = ""
            decisions = ""
            questions = ""

    # --------------------------------------------------
    # STEP 8: RETURN RESULTS
    # --------------------------------------------------

    return {
        "title": title,
        "transcript": transcript,
        "summary": summary,
        "action_items": action_items,
        "key_decisions": decisions,
        "open_questions": questions,
        "engine": used_engine,
        "chunks_count": chunks_count
    }


# --------------------------------------------------
# TRANSCRIPT-BASED CHAT
# --------------------------------------------------

def ask_rag_assistant(
    question: str,
    transcript: str = ""
) -> str:

    """
    Answers questions using only the transcript supplied
    for the currently selected video.
    """

    transcript = transcript.strip() if transcript else ""

    if not transcript:
        return (
            "No transcript is available for this video yet. "
            "Please process the video before asking questions."
        )

    # --------------------------------------------------
    # GEMINI ANSWERING
    # --------------------------------------------------

    api_key = (
        os.getenv("GOOGLE_API_KEY")
        or os.getenv("GEMINI_API_KEY")
    )

    if api_key:
        try:
            import requests

            prompt = (
                "You are a study assistant. Answer the user's "
                "question using ONLY the transcript below. "
                "Do not use information from other videos. "
                "If the answer is not present in the transcript, "
                "clearly say that it is not available in this video.\n\n"
                f"VIDEO TRANSCRIPT:\n{transcript[:25000]}\n\n"
                f"QUESTION: {question}\n\n"
                "Give a clear and concise answer."
            )

            url = (
                "https://generativelanguage.googleapis.com/"
                "v1beta/models/gemini-1.5-flash:generateContent"
                f"?key={api_key}"
            )

            response = requests.post(
                url,
                headers={"Content-Type": "application/json"},
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt}
                            ]
                        }
                    ]
                },
                timeout=30
            )

            if response.ok:
                data = response.json()
                candidates = data.get("candidates", [])

                if candidates:
                    answer = (
                        candidates[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )

                    if answer:
                        return answer

            else:
                print(
                    "[VideoAssistantBridge] Gemini response error:",
                    response.status_code,
                    response.text[:500]
                )

        except Exception as error:
            print(
                "[VideoAssistantBridge] Gemini chat error:",
                error
            )

    # --------------------------------------------------
    # TRANSCRIPT-ONLY FALLBACK
    # --------------------------------------------------

    question_words = {
        word.lower()
        for word in re.findall(r"\w+", question)
        if len(word) > 2
    }

    sentences = re.split(r"(?<=[.!?])\s+", transcript)

    matching_sentences = []

    for sentence in sentences:
        sentence_words = {
            word.lower()
            for word in re.findall(r"\w+", sentence)
        }

        if question_words.intersection(sentence_words):
            matching_sentences.append(sentence)

    if matching_sentences:
        return "Based on this video's transcript:\n\n" + "\n".join(
            matching_sentences[:5]
        )

    return (
        "I could not find a matching answer in this video's transcript. "
        "Try asking the question using different keywords."
    )
