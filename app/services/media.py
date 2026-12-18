"""Where photo files live on disk and how their addresses map to files.

Kept apart from photo.py so that recipe.py, which removes a deleted recipe's photo,
and photo.py, which reads recipes, do not import each other.
"""

from pathlib import Path

from ..config import get_settings

MEDIA_URL = "/media"  # where app/main.py serves media_dir
PHOTOS = "recipes"  # the folder in media_dir, and in the address


def photos_dir() -> Path:
    return get_settings().media_dir / PHOTOS


def photo_url(name: str) -> str:
    return f"{MEDIA_URL}/{PHOTOS}/{name}"


def remove_photo_file(url: str | None) -> None:
    """Remove the file behind a photo address, if it is one of ours.

    Any other address (none, or one on another site) is left alone. Only the file
    name is taken from the address, so "../" in it cannot reach outside the folder.
    """

    if url is None or not url.startswith(photo_url("")):
        return
    (photos_dir() / Path(url).name).unlink(missing_ok=True)
