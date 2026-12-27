
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

import database


router = APIRouter(
    prefix="/api/quiz",
    tags=["Quiz"]
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class QuizSubmission(BaseModel):
    mediaId: str
    answers: List[int]


# --------------------------------------------------
# GET QUIZ AND FLASHCARDS FOR SELECTED VIDEO
# --------------------------------------------------

@router.get("/{media_id}")
def get_quiz_and_flashcards(media_id: str):

    if not media_id or not media_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Media ID is required"
        )

    # Fetch only the requested video.
    media = database.get_media_by_id(media_id)

    if not media:
        raise HTTPException(
            status_code=404,
            detail="Media item not found"
        )

    return {
        "mediaId": media_id,
        "title": media.get("title", ""),
        "flashcards": media.get("flashcards", []),
        "quiz": media.get("quiz", [])
    }


# --------------------------------------------------
# SUBMIT QUIZ ANSWERS
# --------------------------------------------------

@router.post("/submit")
def submit_quiz_answers(payload: QuizSubmission):

    # Validate media ID.
    media_id = payload.mediaId.strip()

    if not media_id:
        raise HTTPException(
            status_code=400,
            detail="Media ID is required"
        )

    # Fetch the exact video selected by the user.
    media = database.get_media_by_id(media_id)

    if not media:
        raise HTTPException(
            status_code=404,
            detail="Media item not found"
        )

    # Get quiz questions belonging to this video.
    quiz_questions = media.get("quiz", [])

    if not isinstance(quiz_questions, list) or not quiz_questions:
        raise HTTPException(
            status_code=400,
            detail="No quiz questions are available for this video"
        )

    total = len(quiz_questions)

    # Do not accept more answers than questions.
    if len(payload.answers) > total:
        raise HTTPException(
            status_code=400,
            detail="Too many answers submitted"
        )

    # Validate submitted answer indices.
    for answer in payload.answers:
        if answer < 0 or answer > 3:
            raise HTTPException(
                status_code=400,
                detail="Invalid answer option"
            )

    # --------------------------------------------------
    # CALCULATE SCORE
    # --------------------------------------------------

    score = 0
    feedback = []

    for index, question in enumerate(quiz_questions):

        user_answer = (
            payload.answers[index]
            if index < len(payload.answers)
            else None
        )

        correct_index = question.get("correctIndex")

        if not isinstance(correct_index, int) or not 0 <= correct_index <= 3:
            raise HTTPException(
                status_code=500,
                detail="Invalid quiz data stored for this video"
            )

        is_correct = user_answer == correct_index

        if is_correct:
            score += 1

        feedback.append({
            "questionId": question.get("id", index + 1),
            "userAnswer": user_answer,
            "correctAnswer": correct_index,
            "isCorrect": is_correct,
            "explanation": question.get("explanation", "")
        })

    # --------------------------------------------------
    # SAVE QUIZ HISTORY
    # --------------------------------------------------

    database.add_history_entry({
        "type": "quiz",
        "title": (
            f"Took quiz - {media.get('title', 'Video')} "
            f"({score}/{total})"
        ),
        "timestamp": "Just now",
        "color": "purple",
        "mediaId": media_id
    })

    # --------------------------------------------------
    # RETURN RESULT
    # --------------------------------------------------

    percentage = round((score / total) * 100, 1)

    return {
        "mediaId": media_id,
        "mediaTitle": media.get("title", ""),
        "score": score,
        "total": total,
        "percentage": percentage,
        "feedback": feedback
    }
