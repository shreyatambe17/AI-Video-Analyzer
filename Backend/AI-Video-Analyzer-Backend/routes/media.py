
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel

import database


router = APIRouter(
    prefix="/api/media",
    tags=["Media"]
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class NotesUpdateRequest(BaseModel):
    notes: str


# --------------------------------------------------
# HELPER: SAFE TEXT CONVERSION
# --------------------------------------------------

def safe_text(value) -> str:
    if value is None:
        return ""

    if isinstance(value, str):
        return value

    return str(value)


# --------------------------------------------------
# GET ALL MEDIA
# --------------------------------------------------

@router.get("")
def list_media(
    search: Optional[str] = Query(
        None,
        description="Search across title, tags and summary"
    ),
    media_type: Optional[str] = Query(
        None,
        alias="type",
        description="Filter by Video or Audio"
    ),
    sort_by: Optional[str] = Query(
        "newest",
        description="Sort by newest, oldest or size"
    )
):

    try:
        items = database.get_all_media()

    except Exception as error:
        print(f"[Media] Error retrieving media: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve media library."
        )

    # --------------------------------------------------
    # SEARCH FILTER
    # --------------------------------------------------

    if search and search.strip():

        search_text = search.strip().lower()

        filtered_items = []

        for media in items:

            title = safe_text(
                media.get("title")
            ).lower()

            summary = safe_text(
                media.get("summary")
            ).lower()

            tags = media.get("tags", [])

            if not isinstance(tags, list):
                tags = []

            tag_text = " ".join(
                safe_text(tag).lower()
                for tag in tags
            )

            if (
                search_text in title
                or search_text in summary
                or search_text in tag_text
            ):
                filtered_items.append(media)

        items = filtered_items

    # --------------------------------------------------
    # MEDIA TYPE FILTER
    # --------------------------------------------------

    if media_type and media_type.lower() != "all":

        items = [
            media
            for media in items
            if safe_text(
                media.get("type")
            ).lower() == media_type.lower()
        ]

    # --------------------------------------------------
    # SORTING
    # --------------------------------------------------

    if sort_by == "oldest":

        items = list(reversed(items))

    elif sort_by == "size":

        def parse_size(media):

            size = safe_text(
                media.get("size", "0 MB")
            )

            try:
                return float(size.split()[0])

            except (ValueError, IndexError):
                return 0.0

        items = sorted(
            items,
            key=parse_size,
            reverse=True
        )

    elif sort_by != "newest":

        raise HTTPException(
            status_code=400,
            detail="Invalid sort option. Use newest, oldest or size."
        )

    return {
        "items": items,
        "total": len(items)
    }


# --------------------------------------------------
# GET ONE MEDIA ITEM BY ID
# --------------------------------------------------

@router.get("/{media_id}")
def get_media_item(media_id: str):

    if not media_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Media ID is required."
        )

    try:

        # Fetch only the requested video's record.
        item = database.get_media_by_id(media_id)

    except Exception as error:

        print(f"[Media] Error retrieving {media_id}: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve the selected video."
        )

    if not item:

        raise HTTPException(
            status_code=404,
            detail="Media item not found."
        )

    return item


# --------------------------------------------------
# UPDATE VIDEO NOTES
# --------------------------------------------------

@router.put("/{media_id}/notes")
def update_media_notes(
    media_id: str,
    payload: NotesUpdateRequest
):

    try:

        item = database.update_media(
            media_id,
            {
                "notes": payload.notes
            }
        )

    except Exception as error:

        print(f"[Media] Notes update error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not update video notes."
        )

    if not item:

        raise HTTPException(
            status_code=404,
            detail="Media item not found."
        )

    # --------------------------------------------------
    # SAVE HISTORY
    # --------------------------------------------------

    try:

        database.add_history_entry({
            "type": "notes",
            "title": (
                f"Updated notes - "
                f"{item.get('title', 'Video')}"
            ),
            "timestamp": "Just now",
            "color": "yellow",
            "mediaId": media_id
        })

    except Exception as error:

        print(f"[Media] Notes history error: {error}")

    return {
        "status": "success",
        "mediaId": media_id,
        "notes": payload.notes
    }


# --------------------------------------------------
# DELETE MEDIA ITEM
# --------------------------------------------------

@router.delete("/{media_id}")
def delete_media_item(media_id: str):

    try:

        # Delete only the selected media record.
        deleted = database.delete_media(media_id)

    except Exception as error:

        print(f"[Media] Delete error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not delete the media item."
        )

    if not deleted:

        raise HTTPException(
            status_code=404,
            detail="Media item not found."
        )

    return {
        "status": "deleted",
        "id": media_id
    }
