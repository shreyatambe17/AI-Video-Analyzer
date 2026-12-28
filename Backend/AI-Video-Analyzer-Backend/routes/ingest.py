
import uuid
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from config import UPLOAD_DIR, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_BYTES
import database
import ai_service
from analysis_events import AnalysisCompleted, analysis_event_publisher


router = APIRouter(prefix="/api", tags=["Ingest"])


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class UrlIngestRequest(BaseModel):
    url: str
    language: Optional[str] = "english"
    options: Optional[Dict[str, bool]] = None


class TranscriptIngestRequest(BaseModel):
    transcript: str
    title: Optional[str] = "Pasted Transcript"
    language: Optional[str] = "english"


# --------------------------------------------------
# COMMON HELPERS
# --------------------------------------------------

def validate_analysis(analysis: Dict[str, Any]) -> str:
    """
    Verify that the analysis contains a real transcript.
    Do not save empty or fabricated study content.
    """

    if not isinstance(analysis, dict):
        raise HTTPException(
            status_code=500,
            detail="Video analysis returned an invalid response."
        )

    transcript = analysis.get("transcript", "")

    if not isinstance(transcript, str) or not transcript.strip():
        raise HTTPException(
            status_code=422,
            detail=(
                "No transcript could be retrieved or generated "
                "for this video. Please check the captions or "
                "audio and try again."
            )
        )

    return transcript.strip()


def build_media_item(
    file_id: str,
    analysis: Dict[str, Any],
    title: str,
    media_type: str,
    size: str,
    duration: str,
    language: str,
    file_path: Optional[str] = None,
    media_url: Optional[str] = None,
    source_url: Optional[str] = None
) -> Dict[str, Any]:

    transcript = validate_analysis(analysis)

    media_item = {
        "id": file_id,
        "title": analysis.get("title") or title,
        "date": "Today",
        "size": size,
        "duration": duration,
        "type": media_type,
        "thumbnail": analysis.get("thumbnail", ""),
        "status": "Completed",
        "tags": analysis.get("tags", []),
        "summary": analysis.get("summary", ""),
        "keyTakeaways": analysis.get("keyTakeaways", []),
        "chapters": analysis.get("chapters", []),
        "flashcards": analysis.get("flashcards", []),
        "quiz": analysis.get("quiz", []),
        "notes": analysis.get("notes", ""),
        "transcript": transcript,
        "transcriptAvailable": True,
        "actionItems": analysis.get("actionItems", ""),
        "keyDecisions": analysis.get("keyDecisions", ""),
        "openQuestions": analysis.get("openQuestions", ""),
        "language": language
    }

    if file_path:
        media_item["filePath"] = file_path

    if media_url:
        media_item["mediaUrl"] = media_url

    if source_url:
        media_item["sourceUrl"] = source_url
        media_item["transcriptSourceUrl"] = source_url

    return media_item


# --------------------------------------------------
# UPLOAD VIDEO OR AUDIO FILE
# --------------------------------------------------

@router.post("/upload")
async def upload_video_file(
    file: UploadFile = File(...),
    custom_title: Optional[str] = Form(None),
    language: Optional[str] = Form("english")
):

    original_filename = file.filename or "video.mp4"
    ext = Path(original_filename).suffix.lower()

    # Validate file extension.
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file format '{ext}'. "
                f"Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
            )
        )

    # Create a unique ID for every uploaded video.
    file_id = f"vid-{uuid.uuid4().hex[:12]}"

    save_filename = f"{file_id}{ext}"

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    dest_path = UPLOAD_DIR / save_filename

    total_bytes = 0

    # SAVE UPLOADED FILE

    try:
        with open(dest_path, "wb") as buffer:

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds the maximum allowed size."
                    )

                buffer.write(chunk)

    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        dest_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail=f"Failed to save uploaded file: {str(error)}"
        )

    finally:
        await file.close()

    if total_bytes == 0:
        dest_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    size_mb = f"{total_bytes / (1024 * 1024):.1f} MB"

    is_audio = ext in {".mp3", ".wav", ".m4a"}

    media_type = "Audio" if is_audio else "Video"

    selected_language = language or "english"

    title = (
        custom_title.strip()
        if custom_title and custom_title.strip()
        else ai_service.extract_title_from_url_or_filename(
            original_filename
        )
    )

    # RUN AI ANALYSIS

    try:

        analysis = ai_service.analyze_and_summarize_video(
            title=title,
            duration_str="00:35:00",
            size_str=size_mb,
            media_type=media_type,
            source=str(dest_path),
            language=selected_language
        )

        validate_analysis(analysis)

        new_media_item = build_media_item(
            file_id=file_id,
            analysis=analysis,
            title=title,
            media_type=media_type,
            size=size_mb,
            duration="00:35:00",
            language=selected_language,
            file_path=str(dest_path),
            media_url=f"/uploads/{save_filename}"
        )

        database.add_media(new_media_item)

    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        dest_path.unlink(missing_ok=True)

        print(f"[Ingest] Upload analysis failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Video processing failed. Please try again."
        )

    # LOG SUCCESSFUL UPLOAD

    analysis_event_publisher.publish(
        AnalysisCompleted(
            activity_type="upload",
            title=(
                f"Uploaded {media_type.lower()} - "
                f"{new_media_item['title']}"
            ),
            color="cyan",
            media_id=file_id
        )
    )

    return {
        "status": "success",
        "media": new_media_item
    }


# --------------------------------------------------
# INGEST YOUTUBE VIDEO URL
# --------------------------------------------------

@router.post("/ingest/url")
def ingest_video_url(payload: UrlIngestRequest):

    url = payload.url.strip()

    if not url.startswith(("http://", "https://")):
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid HTTP/HTTPS URL."
        )

    file_id = f"vid-{uuid.uuid4().hex[:12]}"

    selected_language = payload.language or "english"

    title = ai_service.extract_title_from_url_or_filename(url)

    # RUN AI ANALYSIS

    try:

        analysis = ai_service.analyze_and_summarize_video(
            title=title,
            duration_str="00:48:15",
            size_str="180 MB",
            media_type="Video",
            user_options=payload.options,
            source=url,
            language=selected_language
        )

        validate_analysis(analysis)

        new_media_item = build_media_item(
            file_id=file_id,
            analysis=analysis,
            title=title,
            media_type="Video",
            size="180 MB",
            duration="00:48:15",
            language=selected_language,
            source_url=url
        )

        database.add_media(new_media_item)

    except HTTPException:
        raise

    except Exception as error:

        print(f"[Ingest] URL analysis failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Failed to process the video URL. Please try again."
        )

    # LOG SUCCESSFUL INGESTION

    analysis_event_publisher.publish(
        AnalysisCompleted(
            activity_type="summary",
            title=f"Generated summary - {new_media_item['title']}",
            color="green",
            media_id=file_id
        )
    )

    return {
        "status": "success",
        "media": new_media_item
    }


# --------------------------------------------------
# INGEST PASTED TRANSCRIPT
# --------------------------------------------------

@router.post("/ingest/transcript")
def ingest_pasted_transcript(payload: TranscriptIngestRequest):

    transcript = payload.transcript.strip()

    if not transcript:
        raise HTTPException(
            status_code=400,
            detail="Transcript cannot be empty."
        )

    if len(transcript) > 65000:
        raise HTTPException(
            status_code=413,
            detail="Transcript is too long. Maximum 65,000 characters."
        )

    title = (
        payload.title.strip()
        if payload.title and payload.title.strip()
        else "Pasted Transcript"
    )

    selected_language = payload.language or "english"

    file_id = f"vid-{uuid.uuid4().hex[:12]}"

    try:

        analysis = ai_service.analyze_pasted_transcript(
            transcript=transcript,
            title=title
        )

        validate_analysis(analysis)

        new_media_item = build_media_item(
            file_id=file_id,
            analysis=analysis,
            title=title,
            media_type="Transcript",
            size=f"{len(transcript)} characters",
            duration="N/A",
            language=selected_language
        )

        database.add_media(new_media_item)

    except HTTPException:
        raise

    except Exception as error:

        print(f"[Ingest] Transcript analysis failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not process the pasted transcript."
        )

    # LOG SUCCESSFUL TRANSCRIPT INGESTION

    analysis_event_publisher.publish(
        AnalysisCompleted(
            activity_type="summary",
            title=f"Generated study materials - {new_media_item['title']}",
            color="green",
            media_id=file_id
        )
    )

    return {
        "status": "success",
        "media": new_media_item
    }


# --------------------------------------------------
# REFRESH VIDEO ANALYSIS
# --------------------------------------------------

@router.post("/media/{media_id}/refresh")
def refresh_video_analysis(media_id: str):

    # Fetch the exact video.
    media = database.get_media_by_id(media_id)

    if not media:
        raise HTTPException(
            status_code=404,
            detail="Media item not found."
        )

    source_url = media.get("sourceUrl")

    if not source_url:
        raise HTTPException(
            status_code=400,
            detail="This item does not have a source video URL."
        )

    selected_language = media.get("language", "english")

    # REANALYZE THE SAME VIDEO

    try:

        analysis = ai_service.analyze_and_summarize_video(
            title=media.get("title", "YouTube video"),
            duration_str=media.get("duration", "00:00"),
            size_str=media.get("size", ""),
            media_type=media.get("type", "Video"),
            source=source_url,
            language=selected_language
        )

        validate_analysis(analysis)

        updates = {
            "title": analysis.get("title") or media.get("title"),
            "summary": analysis.get("summary", ""),
            "keyTakeaways": analysis.get("keyTakeaways", []),
            "chapters": analysis.get("chapters", []),
            "flashcards": analysis.get("flashcards", []),
            "quiz": analysis.get("quiz", []),
            "tags": analysis.get("tags", []),
            "thumbnail": analysis.get("thumbnail", ""),
            "transcript": analysis.get("transcript", ""),
            "transcriptAvailable": True,
            "actionItems": analysis.get("actionItems", ""),
            "keyDecisions": analysis.get("keyDecisions", ""),
            "openQuestions": analysis.get("openQuestions", ""),
            "notes": analysis.get("notes", ""),
            "language": selected_language,
            "transcriptSourceUrl": source_url,
            "status": "Completed"
        }

        updated = database.update_media(media_id, updates)

        if not updated:
            raise HTTPException(
                status_code=500,
                detail="Could not update the video record."
            )

    except HTTPException:
        raise

    except Exception as error:

        print(f"[Ingest] Refresh failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Failed to refresh video analysis."
        )

    return {
        "status": "success",
        "media": updated
    }
