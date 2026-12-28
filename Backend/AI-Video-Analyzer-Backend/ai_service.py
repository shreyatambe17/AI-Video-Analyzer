
import os
import re
import json
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse, parse_qs

from config import GEMINI_API_KEY
from analysis_facade import AnalyzerFacade


analyzer_facade = AnalyzerFacade()


# ---------------------------------------------------------
# YOUTUBE HELPERS
# ---------------------------------------------------------

def extract_youtube_video_id(url: str) -> Optional[str]:
    """Extract the 11-character YouTube video ID from a URL."""
    if not url:
        return None

    parsed = urlparse(url)
    host = parsed.netloc.lower().split(":", 1)[0]

    video_id = parse_qs(parsed.query).get("v", [None])[0]

    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]

    elif not video_id:
        match = re.match(
            r"/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})",
            parsed.path
        )
        video_id = match.group(1) if match else None

    if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return video_id

    return None


def fetch_youtube_metadata(video_id: str) -> Dict[str, str]:
    """Fetch the YouTube title and thumbnail using oEmbed."""
    thumbnail = f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"

    try:
        import urllib.request

        oembed_url = (
            f"https://www.youtube.com/oembed?"
            f"url=https://www.youtube.com/watch?v={video_id}&format=json"
        )

        request = urllib.request.Request(
            oembed_url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urllib.request.urlopen(request, timeout=8) as response:
            data = json.loads(response.read().decode("utf-8"))

        return {
            "title": data.get("title", ""),
            "thumbnail": thumbnail
        }

    except Exception as exc:
        print(f"[AIService] YouTube metadata unavailable: {exc}")

        return {
            "title": "",
            "thumbnail": thumbnail
        }


def extract_title_from_url_or_filename(input_str: str) -> str:
    """Get a readable title from a YouTube URL or uploaded filename."""
    if not input_str:
        return "Uploaded Study Video"

    cleaned = input_str.strip()

    if cleaned.startswith(("http://", "https://")):
        video_id = extract_youtube_video_id(cleaned)

        if video_id:
            metadata = fetch_youtube_metadata(video_id)

            if metadata.get("title"):
                return metadata["title"]

            return f"YouTube Lecture ({video_id[:8]})"

        return "Web Lecture Video"

    filename = os.path.basename(cleaned)
    name_without_extension = os.path.splitext(filename)[0]

    readable_name = name_without_extension.replace("_", " ").replace("-", " ")

    return readable_name.title() if readable_name else "Uploaded Study Video"


# ---------------------------------------------------------
# GEMINI AI HELPER
# ---------------------------------------------------------

def _gemini_generate(prompt: str, response_json: bool = False) -> str:
    """Generate a response using Gemini with bounded retries."""
    import random
    import time
    import requests

    api_key = os.getenv("GOOGLE_API_KEY") or GEMINI_API_KEY

    if not api_key:
        print("[AIService] Gemini API key is missing.")
        return ""

    generation_config = {
        "temperature": 0.2,
        "maxOutputTokens": 4000
    }

    if response_json:
        generation_config["responseMimeType"] = "application/json"

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-3.8-flash:generateContent"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config
    }

    retryable_status_codes = {408, 429, 500, 502, 503, 504}
    max_attempts = 4

    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.post(
                url,
                headers={
                    "x-goog-api-key": api_key,
                    "Content-Type": "application/json"
                },
                json=payload,
                timeout=90
            )

            if response.ok:
                result = response.json()
                candidates = result.get("candidates", [])

                if not candidates:
                    print("[AIService] Gemini returned no candidates.")
                    return ""

                parts = candidates[0].get("content", {}).get("parts", [])

                generated_text = "\n".join(
                    part.get("text", "")
                    for part in parts
                    if part.get("text")
                ).strip()

                if not generated_text:
                    print("[AIService] Gemini response contained no text.")

                return generated_text

            if (
                response.status_code in retryable_status_codes
                and attempt < max_attempts
            ):
                delay = min(2 ** (attempt - 1), 8) + random.uniform(0, 1)

                print(
                    f"[AIService] Gemini temporary error "
                    f"HTTP {response.status_code}. "
                    f"Retrying in {delay:.1f}s "
                    f"(attempt {attempt}/{max_attempts})."
                )

                time.sleep(delay)
                continue

            print(
                f"[AIService] Gemini returned HTTP "
                f"{response.status_code}: {response.text[:500]}"
            )
            return ""

        except requests.exceptions.RequestException as exc:
            if attempt < max_attempts:
                delay = min(2 ** (attempt - 1), 8) + random.uniform(0, 1)

                print(
                    f"[AIService] Gemini network error: {exc}. "
                    f"Retrying in {delay:.1f}s "
                    f"(attempt {attempt}/{max_attempts})."
                )

                time.sleep(delay)
                continue

            print(
                f"[AIService] Gemini request failed "
                f"after {max_attempts} attempts: {exc}"
            )
            return ""

        except (ValueError, KeyError, TypeError) as exc:
            print(f"[AIService] Could not read Gemini response: {exc}")
            return ""

        except Exception as exc:
            print(f"[AIService] Gemini generation failed: {exc}")
            return ""

    return ""


# ---------------------------------------------------------
# TRANSCRIPT HELPERS
# ---------------------------------------------------------

def _transcript_sentences(transcript: str) -> List[str]:
    """Split transcript into readable sentences."""
    if not transcript:
        return []

    cleaned = re.sub(
        r"\[\d{1,2}:\d{2}(?::\d{2})?\]\s*",
        "",
        transcript
    )

    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", cleaned)
        if len(sentence.strip()) > 24
    ]


def _empty_study_material() -> Dict[str, Any]:
    """Return empty study material instead of unrelated mock content."""
    return {
        "summary": "",
        "keyTakeaways": [],
        "chapters": [],
        "flashcards": [],
        "quiz": [],
        "actionItems": "No action items are available.",
        "keyDecisions": "No decisions are available.",
        "openQuestions": "No open questions are available."
    }


# ---------------------------------------------------------
# FALLBACK CHAPTER GENERATOR
# ---------------------------------------------------------

def _generate_fallback_chapters(
    transcript: str,
    sentences: List[str]
) -> List[Dict[str, Any]]:
    """
    Generate chapters from transcript text.

    Use real timestamps when available.
    Otherwise create text-based sections without inventing timestamps.
    """

    chapters = []

    timestamped_lines = [
        line.strip()
        for line in transcript.splitlines()
        if re.match(r"^\[\d{1,2}:\d{2}(?::\d{2})?\]", line.strip())
    ]

    # Timestamp-based chapters
    if timestamped_lines:

        group_size = max(1, (len(timestamped_lines) + 3) // 4)

        for index in range(0, len(timestamped_lines), group_size):

            group = timestamped_lines[index:index + group_size]

            first_match = re.match(r"^\[(.*?)\]", group[0])
            last_match = re.match(r"^\[(.*?)\]", group[-1])

            if not first_match or not last_match:
                continue

            start_time = first_match.group(1)
            end_time = last_match.group(1)

            chapter_text = " ".join(
                re.sub(r"^\[.*?\]\s*", "", line)
                for line in group
            ).strip()

            if not chapter_text:
                continue

            words = chapter_text.split()
            chapter_title = " ".join(words[:8])

            if len(words) > 8:
                chapter_title += "..."

            chapters.append({
                "id": len(chapters) + 1,
                "title": chapter_title,
                "time": f"{start_time} - {end_time}",
                "summary": chapter_text[:500]
            })

        return chapters

    # Text-based chapters when timestamps are not available.
    if not sentences:
        return chapters

    chapter_count = min(4, len(sentences))

    group_size = (
        len(sentences) + chapter_count - 1
    ) // chapter_count

    for index in range(0, len(sentences), group_size):

        group = sentences[index:index + group_size]

        chapter_text = " ".join(group).strip()

        if not chapter_text:
            continue

        words = chapter_text.split()

        chapter_title = " ".join(words[:8])

        if len(words) > 8:
            chapter_title += "..."

        chapters.append({
            "id": len(chapters) + 1,
            "title": chapter_title,
            "time": "Text-based section",
            "summary": chapter_text[:500]
        })

    return chapters


# ---------------------------------------------------------
# TRANSCRIPT-BASED FLASHCARDS AND QUIZ
# ---------------------------------------------------------

def _transcript_study_material(
    transcript: str,
    title: str
) -> Dict[str, Any]:
    """
    Generate study material using only the supplied transcript.
    """

    if not transcript or not transcript.strip():
        return _empty_study_material()

    prompt = f"""
You are an educational study-material generator.

Create study material using ONLY the transcript provided below.

IMPORTANT RULES:
1. Do not use outside knowledge.
2. Do not invent facts, definitions, examples, or topics.
3. Do not create questions about concepts that are not in the transcript.
4. If information is missing, return an empty list or state that it is unavailable.
5. Keep questions and answers specific to this video.
6. Use timestamps from the transcript when available.
7. Generate different questions, not repeated versions of the same question.
8. Generate up to 6 flashcards and 5 quiz questions.
9. Every quiz question must have four distinct options.
10. Make sure the correct answer matches the transcript.

Return valid JSON with exactly these fields:

{{
    "summary": "A clear summary of this video",
    "keyTakeaways": [
        "Important point 1",
        "Important point 2"
    ],
    "chapters": [
        {{
            "id": 1,
            "title": "Chapter title",
            "time": "00:00 - 05:00",
            "summary": "Chapter summary"
        }}
    ],
    "flashcards": [
        {{
            "id": 1,
            "question": "Question based on the transcript",
            "answer": "Answer based on the transcript"
        }}
    ],
    "quiz": [
        {{
            "id": 1,
            "question": "Question based on the transcript",
            "options": [
                "Option A",
                "Option B",
                "Option C",
                "Option D"
            ],
            "correctIndex": 0,
            "explanation": "Explanation supported by the transcript"
        }}
    ],
    "actionItems": "Action items, if any",
    "keyDecisions": "Decisions, if any",
    "openQuestions": "Open questions, if any"
}}

VIDEO TITLE:
{title}

TRANSCRIPT:
{transcript[:65000]}
"""

    generated = _gemini_generate(prompt, response_json=True)

    if generated:
        try:
            data = json.loads(generated)

            if not isinstance(data, dict):
                raise ValueError("Gemini response is not a JSON object.")

            summary = data.get("summary", "")

            if not isinstance(summary, str) or not summary.strip():
                raise ValueError("Gemini did not return a valid summary.")

            takeaways = data.get("keyTakeaways", [])
            chapters = data.get("chapters", [])
            flashcards = data.get("flashcards", [])
            quiz = data.get("quiz", [])

            if not isinstance(takeaways, list):
                takeaways = []

            if not isinstance(chapters, list):
                chapters = []

            if not isinstance(flashcards, list):
                flashcards = []

            if not isinstance(quiz, list):
                quiz = []

            # Validate flashcards.
            valid_flashcards = []
            seen_flashcard_questions = set()

            for card in flashcards:
                if not isinstance(card, dict):
                    continue

                question_text = card.get("question")
                answer_text = card.get("answer")

                if not isinstance(question_text, str) or not isinstance(answer_text, str):
                    continue

                question_text = question_text.strip()
                answer_text = answer_text.strip()

                normalized_question = re.sub(
                    r"\s+", " ", question_text
                ).casefold()

                if not question_text or not answer_text:
                    continue

                if normalized_question in seen_flashcard_questions:
                    continue

                seen_flashcard_questions.add(normalized_question)

                valid_flashcards.append({
                    "id": len(valid_flashcards) + 1,
                    "question": question_text,
                    "answer": answer_text
                })

            # Validate quiz questions.
            valid_quiz = []
            seen_quiz_questions = set()

            for question in quiz:
                if not isinstance(question, dict):
                    continue

                options = question.get("options", [])
                correct_index = question.get("correctIndex")

                if not isinstance(options, list) or len(options) != 4:
                    continue

                if not all(
                    isinstance(option, str) and option.strip()
                    for option in options
                ):
                    continue

                if not isinstance(correct_index, int) or isinstance(correct_index, bool):
                    continue

                if correct_index < 0 or correct_index >= 4:
                    continue

                question_text = question.get("question", "")

                if not isinstance(question_text, str) or not question_text.strip():
                    continue

                question_text = question_text.strip()

                normalized_question = re.sub(
                    r"\s+", " ", question_text
                ).casefold()

                if normalized_question in seen_quiz_questions:
                    continue

                seen_quiz_questions.add(normalized_question)

                normalized_options = [
                    option.strip().casefold() for option in options
                ]

                if len(set(normalized_options)) != 4:
                    continue

                valid_quiz.append({
                    "id": len(valid_quiz) + 1,
                    "question": question_text,
                    "options": [option.strip() for option in options],
                    "correctIndex": correct_index,
                    "explanation": str(question.get("explanation", ""))
                })

            # Validate Gemini chapters.
            valid_chapters = []

            for index, chapter in enumerate(chapters, start=1):
                if not isinstance(chapter, dict):
                    continue

                chapter_title = str(
                    chapter.get("title", f"Chapter {index}")
                ).strip()

                chapter_summary = str(
                    chapter.get("summary", "")
                ).strip()

                if not chapter_title or not chapter_summary:
                    continue

                valid_chapters.append({
                    "id": len(valid_chapters) + 1,
                    "title": chapter_title,
                    "time": str(chapter.get("time", "")),
                    "summary": chapter_summary
                })

            # If Gemini did not generate chapters, use the transcript fallback.
            if not valid_chapters:
                valid_chapters = _generate_fallback_chapters(
                    transcript,
                    _transcript_sentences(transcript)
                )

            return {
                "summary": summary.strip(),
                "keyTakeaways": [
                    item.strip()
                    for item in takeaways
                    if isinstance(item, str) and item.strip()
                ][:5],
                "chapters": valid_chapters,
                "flashcards": valid_flashcards[:6],
                "quiz": valid_quiz[:5],
                "actionItems": str(
                    data.get("actionItems", "No action items identified.")
                ),
                "keyDecisions": str(
                    data.get("keyDecisions", "No decisions identified.")
                ),
                "openQuestions": str(
                    data.get("openQuestions", "No open questions identified.")
                )
            }

        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            print(f"[AIService] Could not validate Gemini response: {exc}")

    # Gemini failed. Use the actual transcript to create fallback material.
    print(
        "[AIService] Gemini unavailable. "
        "Generating transcript-based fallback study material."
    )

    sentences = _transcript_sentences(transcript)

    if not sentences:
        return _empty_study_material()

    takeaways = sentences[:5]
    summary = " ".join(takeaways[:3])

    # -----------------------------------------------------
    # FALLBACK FLASHCARDS AND QUIZ
    # -----------------------------------------------------

    stop_words = {
        "about", "above", "after", "again", "against", "being",
        "because", "before", "between", "could", "does", "doing",
        "during", "each", "from", "have", "having", "here", "into",
        "just", "make", "many", "more", "most", "other", "over",
        "same", "should", "some", "such", "than", "that", "their",
        "them", "then", "there", "these", "they", "this", "those",
        "through", "under", "very", "want", "were", "what", "when",
        "where", "which", "while", "with", "would", "your", "you",
        "video", "speaker", "actually", "really", "thing", "things"
    }

    candidates = []
    seen_sentence_text = set()
    seen_target_words = set()

    for sentence in sentences:
        normalized_sentence = re.sub(
            r"\s+", " ", sentence
        ).strip().casefold()

        if normalized_sentence in seen_sentence_text:
            continue

        seen_sentence_text.add(normalized_sentence)

        words = re.findall(
            r"\b[A-Za-z][A-Za-z0-9_-]*\b",
            sentence
        )

        meaningful_words = [
            word for word in words
            if len(word) >= 5 and word.casefold() not in stop_words
        ]

        if not meaningful_words:
            continue

        target = max(
            meaningful_words,
            key=lambda word: min(len(word), 14)
        )

        if target.casefold() in seen_target_words:
            alternatives = [
                word for word in meaningful_words
                if word.casefold() not in seen_target_words
            ]

            if not alternatives:
                continue

            target = max(
                alternatives,
                key=lambda word: min(len(word), 14)
            )

        seen_target_words.add(target.casefold())

        candidates.append({
            "sentence": sentence,
            "target": target
        })

    # -----------------------------------------------------
    # UNIQUE FLASHCARDS
    # -----------------------------------------------------

    fallback_flashcards = []

    flashcard_phrases = [
        "Complete the key statement from the video:",
        "Which key term is missing from this transcript sentence?",
        "Fill in the missing term:",
        "Recall the missing word from the video:",
        "Complete this statement using the video's terminology:",
        "Which word completes this sentence from the transcript?"
    ]

    for index, item in enumerate(candidates[:6]):
        sentence = item["sentence"]
        answer = item["target"]

        question_sentence = re.sub(
            r"\b" + re.escape(answer) + r"\b",
            "________",
            sentence,
            count=1,
            flags=re.IGNORECASE
        )

        fallback_flashcards.append({
            "id": len(fallback_flashcards) + 1,
            "question": (
                flashcard_phrases[index % len(flashcard_phrases)]
                + " "
                + question_sentence
            ),
            "answer": answer
        })

    # -----------------------------------------------------
    # UNIQUE QUIZ QUESTIONS
    # -----------------------------------------------------

    fallback_quiz = []
    quiz_candidates = candidates[:]

    quiz_phrases = [
        "According to the video, complete this statement:",
        "Which transcript term correctly completes this sentence?",
        "Choose the missing key term from the video:",
        "What word belongs in the blank based on the transcript?",
        "Select the term used in this part of the video:"
    ]

    for index, item in enumerate(quiz_candidates):
        sentence = item["sentence"]
        answer = item["target"]

        question_sentence = re.sub(
            r"\b" + re.escape(answer) + r"\b",
            "________",
            sentence,
            count=1,
            flags=re.IGNORECASE
        )

        options = [answer]

        for other_index, other_item in enumerate(quiz_candidates):
            if other_index == index:
                continue

            distractor = other_item["target"]

            if distractor.casefold() not in {
                option.casefold() for option in options
            }:
                options.append(distractor)

            if len(options) == 4:
                break

        if len(options) != 4:
            continue

        fallback_quiz.append({
            "id": len(fallback_quiz) + 1,
            "question": (
                quiz_phrases[len(fallback_quiz) % len(quiz_phrases)]
                + " "
                + question_sentence
            ),
            "options": options,
            "correctIndex": 0,
            "explanation": f"The transcript states: {sentence}"
        })

        if len(fallback_quiz) >= 5:
            break

    # -----------------------------------------------------
    # FALLBACK CHAPTERS
    # -----------------------------------------------------

    chapters = _generate_fallback_chapters(
        transcript,
        sentences
    )

    return {
        "summary": summary or "Not enough transcript text to create a summary.",
        "keyTakeaways": takeaways,
        "chapters": chapters,
        "flashcards": fallback_flashcards,
        "quiz": fallback_quiz,
        "actionItems": "No action items were clearly identified.",
        "keyDecisions": "No decisions were clearly identified.",
        "openQuestions": "No open questions were clearly identified."
    }


# ---------------------------------------------------------
# ANALYZE A PASTED TRANSCRIPT
# ---------------------------------------------------------

def analyze_pasted_transcript(
    transcript: str,
    title: str = "Pasted Transcript"
) -> Dict[str, Any]:
    """Generate study materials directly from transcript text."""

    if not isinstance(transcript, str) or not transcript.strip():
        raise ValueError("Transcript cannot be empty.")

    transcript = transcript.strip()
    title = (
        title.strip()
        if isinstance(title, str) and title.strip()
        else "Pasted Transcript"
    )

    study = _transcript_study_material(transcript, title)

    if not study.get("summary"):
        raise ValueError(
            "Could not generate study materials. Please provide a longer transcript."
        )

    return {
        "title": title,
        "summary": study["summary"],
        "keyTakeaways": study["keyTakeaways"],
        "chapters": study["chapters"],
        "flashcards": study["flashcards"],
        "quiz": study["quiz"],
        "tags": ["#Education", "#VideoLearning", "#StudyNotes"],
        "thumbnail": "",
        "transcript": transcript,
        "transcriptAvailable": True,
        "actionItems": study["actionItems"],
        "keyDecisions": study["keyDecisions"],
        "openQuestions": study["openQuestions"],
        "notes": f"Study notes for '{title}'.\n\n{study['summary']}"
    }


# ---------------------------------------------------------
# MAIN VIDEO ANALYSIS FUNCTION
# ---------------------------------------------------------

def analyze_and_summarize_video(
    title: str,
    duration_str: str = "00:45:00",
    size_str: str = "150 MB",
    media_type: str = "Video",
    user_options: Optional[Dict[str, bool]] = None,
    source: Optional[str] = None,
    language: str = "english"
) -> Dict[str, Any]:
    """
    Analyze a video or audio file and generate study material
    from its transcript.
    """

    youtube_thumbnail = None

    video_id = extract_youtube_video_id(source or "")

    if video_id:
        metadata = fetch_youtube_metadata(video_id)

        if metadata.get("title"):
            title = metadata["title"]

        youtube_thumbnail = metadata.get("thumbnail")

    elif not title:
        title = extract_title_from_url_or_filename(source or "")

    bridge_result = {}

    if source:
        try:
            print(f"[AIService] Analyzing video: {source}")

            bridge_result = analyzer_facade.analyze(
                source,
                language=language
            )

            if not isinstance(bridge_result, dict):
                bridge_result = {}

            bridge_title = bridge_result.get("title")

            if bridge_title and (
                "Lecture" in title
                or "Video" in title
                or "YouTube" in title
            ):
                title = bridge_title

        except Exception as exc:
            print(f"[AIService] Analysis pipeline failed: {exc}")
            bridge_result = {}

    transcript = bridge_result.get("transcript", "")

    if not isinstance(transcript, str):
        transcript = ""

    transcript = transcript.strip()

    if transcript:
        study = _transcript_study_material(transcript, title)
    else:
        study = _empty_study_material()

    thumbnail = (
        youtube_thumbnail
        or "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=800&q=80"
    )

    tags = ["#Education", "#VideoLearning", "#StudyNotes"]

    if video_id:
        thumbnail = youtube_thumbnail or thumbnail

    return {
        "title": title,
        "summary": study["summary"],
        "keyTakeaways": study["keyTakeaways"],
        "chapters": study["chapters"],
        "flashcards": study["flashcards"],
        "quiz": study["quiz"],
        "tags": tags,
        "thumbnail": thumbnail,
        "transcript": transcript,
        "transcriptAvailable": bool(transcript),
        "actionItems": study["actionItems"],
        "keyDecisions": study["keyDecisions"],
        "openQuestions": study["openQuestions"],
        "notes": (
            f"Study notes for '{title}'.\n\n"
            f"{study['summary']}"
            if study["summary"]
            else f"No transcript-based notes are available for '{title}'."
        )
    }


# ---------------------------------------------------------
# CHAT WITH VIDEO
# ---------------------------------------------------------

def generate_chat_response(
    media_context: Dict[str, Any],
    user_query: str,
    chat_history: Optional[List[Dict[str, str]]] = None
) -> str:
    """
    Answer questions using the transcript belonging to the selected video.
    """

    title = media_context.get("title", "this video")
    summary = media_context.get("summary", "")
    takeaways = media_context.get("keyTakeaways", [])
    transcript = media_context.get("transcript", "")

    if not isinstance(transcript, str) or not transcript.strip():
        return (
            "This video does not have a transcript yet. "
            "I cannot answer questions about its content until "
            "a transcript is available."
        )

    terms = set(re.findall(r"[a-z0-9]{3,}", user_query.lower()))

    terms -= {
        "what", "when", "where", "which", "does",
        "this", "that", "with", "from", "about",
        "video", "tell", "explain", "give", "how",
        "can", "you", "the", "and", "for"
    }

    sentences = _transcript_sentences(transcript)

    ranked = sorted(
        (
            (
                sum(
                    1 for term in terms
                    if term in sentence.lower()
                ),
                index,
                sentence
            )
            for index, sentence in enumerate(sentences)
        ),
        key=lambda item: (-item[0], item[1])
    )

    relevant = [
        sentence
        for score, _, sentence in ranked
        if score > 0
    ][:12]

    if not relevant:
        relevant = sentences[:8]

    context = "\n".join(
        f"- {sentence}"
        for sentence in relevant
    )

    query_lower = user_query.lower()

    if any(
        word in query_lower
        for word in ("summary", "summarize", "main topic", "key takeaway")
    ):
        context = (
            f"Saved summary: {summary}\n"
            f"Key takeaways: {'; '.join(takeaways)}\n"
            f"Transcript excerpts:\n{context}"
        )

    history = "\n".join(
        f"{'Student' if item.get('sender') == 'user' else 'Assistant'}: "
        f"{str(item.get('text', ''))[:500]}"
        for item in (chat_history or [])[-8:]
        if item.get("text")
    )

    prompt = f"""
You are a study assistant answering questions about one specific video.

Use ONLY the supplied transcript and saved video information.

Rules:
1. Do not use information from other videos.
2. Do not invent facts.
3. Do not use outside knowledge.
4. If the answer is not present in the transcript, clearly say so.
5. Explain answers in simple student-friendly language.

VIDEO TITLE:
{title}

RECENT CONVERSATION:
{history}

VIDEO CONTEXT:
{context}

STUDENT QUESTION:
{user_query}
"""

    response = _gemini_generate(prompt)

    if response:
        return response

    # Transcript-grounded fallback when Gemini is unavailable.
    if relevant:
        return (
            "I couldn't reach the AI service right now. "
            "Here are the most relevant passages from your transcript:\n\n"
            + "\n".join(f"• {sentence}" for sentence in relevant[:5])
        )

    return (
        "I couldn't find relevant information in this video's transcript "
        "to answer that question."
    )
