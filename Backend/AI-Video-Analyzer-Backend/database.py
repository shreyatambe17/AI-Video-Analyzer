
from typing import Dict, Any, List, Optional
from datetime import datetime

from pymongo import MongoClient
from pymongo.errors import PyMongoError, DuplicateKeyError

from config import MONGO_URI, DB_NAME


# --------------------------------------------------
# MONGODB CONNECTION
# --------------------------------------------------

try:
    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )

    # Verify connection.
    client.admin.command("ping")

    db = client[DB_NAME]

    print(f"Connected to MongoDB: {DB_NAME}")

except Exception as error:
    print(f"MongoDB Connection Error: {error}")

    client = None
    db = None


# --------------------------------------------------
# COLLECTIONS
# --------------------------------------------------

if db is not None:

    users_collection = db["users"]
    media_collection = db["media"]
    history_collection = db["history"]

    # Ensure each media ID is unique.
    try:
        media_collection.create_index(
            "id",
            unique=True,
            name="unique_media_id"
        )

    except PyMongoError as error:
        print(f"Media index creation warning: {error}")

else:

    users_collection = None
    media_collection = None
    history_collection = None


# --------------------------------------------------
# INITIAL USER
# --------------------------------------------------

INITIAL_USER = {
    "name": "Shreya Tambe",
    "role": "Student",
    "email": "shreya.tambe@example.com",
    "avatar": (
        "https://images.unsplash.com/"
        "photo-1534528741775-53994a69daeb"
        "?auto=format&fit=crop&w=300&q=80"
    ),
    "storageUsed": 12.8,
    "storageLimit": 50.0,
    "preferences": {
        "autoSummary": True,
        "highQualityAudio": True,
        "darkMode": True,
        "language": "en"
    },
    "notifications": {
        "emailNotify": True,
        "processingDoneNotify": True
    }
}


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

def init_db():

    if users_collection is None:
        print("Database unavailable. Initial user not created.")
        return

    try:

        if users_collection.count_documents({}) == 0:

            users_collection.insert_one(INITIAL_USER.copy())

            print("Initial user created in MongoDB")

    except PyMongoError as error:

        print(f"Database initialization error: {error}")


init_db()


# ==================================================
# MEDIA FUNCTIONS
# ==================================================

def get_all_media() -> List[Dict[str, Any]]:

    if media_collection is None:
        raise RuntimeError("MongoDB media collection is unavailable.")

    try:

        return list(
            media_collection.find(
                {},
                {"_id": 0}
            ).sort("_id", -1)
        )

    except PyMongoError as error:

        print(f"Error fetching media: {error}")
        raise RuntimeError("Could not retrieve media records.")


def get_media_by_id(
    media_id: str
) -> Optional[Dict[str, Any]]:

    if media_collection is None:
        raise RuntimeError("MongoDB media collection is unavailable.")

    if not media_id:
        return None

    try:

        return media_collection.find_one(
            {"id": media_id},
            {"_id": 0}
        )

    except PyMongoError as error:

        print(f"Error fetching media {media_id}: {error}")
        raise RuntimeError("Could not retrieve the selected video.")


def add_media(
    media_item: Dict[str, Any]
) -> Dict[str, Any]:

    if media_collection is None:
        raise RuntimeError("MongoDB media collection is unavailable.")

    media_id = media_item.get("id")

    if not media_id:
        raise ValueError("Media ID is required.")

    # Insert a new record only.
    # Never replace an existing video's content.
    try:

        media_collection.insert_one(media_item.copy())

        print(f"New media record saved: {media_id}")

        return media_item

    except DuplicateKeyError:

        print(f"Duplicate media ID rejected: {media_id}")

        raise ValueError(
            f"A media record with ID '{media_id}' already exists."
        )

    except PyMongoError as error:

        print(f"Error saving media: {error}")

        raise RuntimeError("Could not save the media record.")


def update_media(
    media_id: str,
    updates: Dict[str, Any]
) -> Optional[Dict[str, Any]]:

    if media_collection is None:
        raise RuntimeError("MongoDB media collection is unavailable.")

    if not media_id:
        return None

    # Do not allow updates to change the record identity.
    updates = updates.copy()
    updates.pop("_id", None)
    updates.pop("id", None)

    try:

        result = media_collection.update_one(
            {"id": media_id},
            {"$set": updates}
        )

        if result.matched_count == 0:
            return None

        return get_media_by_id(media_id)

    except PyMongoError as error:

        print(f"Error updating media {media_id}: {error}")

        raise RuntimeError("Could not update the media record.")


def delete_media(media_id: str) -> bool:

    if media_collection is None:
        raise RuntimeError("MongoDB media collection is unavailable.")

    if not media_id:
        return False

    try:

        result = media_collection.delete_one(
            {"id": media_id}
        )

        return result.deleted_count > 0

    except PyMongoError as error:

        print(f"Error deleting media {media_id}: {error}")

        raise RuntimeError("Could not delete the media record.")


# ==================================================
# HISTORY FUNCTIONS
# ==================================================

def get_history() -> List[Dict[str, Any]]:

    if history_collection is None:
        raise RuntimeError("MongoDB history collection is unavailable.")

    try:

        return list(
            history_collection.find(
                {},
                {"_id": 0}
            ).sort("_id", -1)
        )

    except PyMongoError as error:

        print(f"Error retrieving history: {error}")

        raise RuntimeError("Could not retrieve history.")


def add_history_entry(
    entry: Dict[str, Any]
) -> Dict[str, Any]:

    if history_collection is None:
        raise RuntimeError("MongoDB history collection is unavailable.")

    new_entry = entry.copy()

    new_entry["id"] = str(
        int(datetime.now().timestamp() * 1000)
    )

    new_entry["created_at"] = datetime.now().isoformat()

    try:

        result = history_collection.insert_one(new_entry)

        new_entry.pop("_id", None)

        return new_entry

    except PyMongoError as error:

        print(f"Error saving history: {error}")

        raise RuntimeError("Could not save history entry.")


# ==================================================
# USER FUNCTIONS
# ==================================================

def get_user_profile() -> Dict[str, Any]:

    if users_collection is None:
        return INITIAL_USER.copy()

    try:

        user = users_collection.find_one(
            {},
            {"_id": 0}
        )

        return user if user else INITIAL_USER.copy()

    except PyMongoError as error:

        print(f"Error retrieving user profile: {error}")

        raise RuntimeError("Could not retrieve user profile.")


def update_user_profile(
    user_updates: Dict[str, Any]
) -> Dict[str, Any]:

    if users_collection is None:
        raise RuntimeError("MongoDB user collection is unavailable.")

    updates = user_updates.copy()
    updates.pop("_id", None)

    try:

        users_collection.update_one(
            {},
            {"$set": updates},
            upsert=True
        )

        return get_user_profile()

    except PyMongoError as error:

        print(f"Error updating user profile: {error}")

        raise RuntimeError("Could not update user profile.")


# ==================================================
# LEGACY MIGRATION FUNCTION
# ==================================================
# Kept for compatibility.
# This function is intentionally not called automatically.
# Do not run it to fix the video selection issue.

def migrate_from_json(json_file_path: str = "database.json"):

    import json
    from pathlib import Path

    path = Path(json_file_path)

    if not path.exists():

        print(f"JSON file not found: {json_file_path}")
        return

    with open(path, "r", encoding="utf-8") as file:

        old_data = json.load(file)

    if users_collection is not None and "user" in old_data:

        users_collection.update_one(
            {},
            {"$set": old_data["user"]},
            upsert=True
        )

        print("User migration completed.")

    # Existing media and history are deliberately not deleted
    # or replaced by this compatibility function.
    print(
        "Legacy migration is disabled for media and history "
        "to protect existing records."
    )


if __name__ == "__main__":

    print("Database connection test completed.")

    if db is not None:

        print("MongoDB is available.")

    else:

        print("MongoDB is unavailable.")
