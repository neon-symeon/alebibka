"""Recipe photos: from an upload to a square AVIF, with the file and the row in step.

The decisions are in api.md, "Zdjęcie przepisu": a 768 x 768 square cut from the
middle, AVIF, the file named after the slug and the upload time, so a new photo gets
a new address and no cache shows the old one.

The file lives on disk and only its address in the database, so the two can drift
apart. The order keeps them in step: the new file is written first, the row
committed next, and the old file removed last; when the commit fails, the new file
goes, and the old photo stays as it was.
"""

import io
import time

from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener
from sqlmodel import Session

from ..models import Recipe, User
from .errors import NoPhotoError, PhotoTooLargeError, UnsupportedPhotoError
from .media import photo_url, photos_dir, remove_photo_file
from .permissions import ensure_author_or_admin
from .recipe import read_recipe

# iPhones save HEIC; once registered, Image.open reads it like any other format.
# pillow-heif also turns the picture upright by its EXIF orientation when opening.
register_heif_opener()

MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_SIZE = 768  # the side of the square, as on przepisy.lidl.pl
# Pillow's AVIF quality, 0-100: a trade of file size for detail, to be tuned on
# real photos from the server (not measured yet)
PHOTO_QUALITY = 60

# Pillow's format names of what an upload may be, with their media types for the
# 415 response's Accept header
ACCEPTED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "AVIF": "image/avif",
    "HEIF": "image/heic",
    # a JPEG with more pictures inside (CIPA DC-007), e.g. an iPhone photo saved as
    # .JPEG: Pillow names it MPO and opens the main picture first
    "MPO": "image/jpeg",
}


def square_avif(data: bytes) -> bytes:
    """The upload as a PHOTO_SIZE square AVIF, upright and without EXIF.

    PhotoTooLargeError over MAX_PHOTO_BYTES and for a picture Pillow refuses to
    decode as too big for memory (a "decompression bomb": a small file that unpacks
    into billions of pixels). UnsupportedPhotoError for anything but the
    ACCEPTED_FORMATS, told by the content, never by the name or Content-Type.
    """

    if len(data) > MAX_PHOTO_BYTES:
        raise PhotoTooLargeError(
            f"The photo has {len(data)} bytes; at most {MAX_PHOTO_BYTES} are taken."
        )

    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ACCEPTED_FORMATS:
                raise UnsupportedPhotoError(_unsupported(image.format))
            # phones store the picture as the sensor saw it and put the turn needed
            # in EXIF; without this, photos taken upright would lie on their side
            upright = ImageOps.exif_transpose(image)
            photo = _on_white(upright)
    except Image.DecompressionBombError as error:
        raise PhotoTooLargeError(str(error)) from error
    except (UnidentifiedImageError, OSError, SyntaxError) as error:
        # SyntaxError: Pillow's word for a damaged file in some decoders
        raise UnsupportedPhotoError(_unsupported(None)) from error

    square = ImageOps.fit(
        photo, (PHOTO_SIZE, PHOTO_SIZE), method=Image.Resampling.LANCZOS
    )
    # a new image carries no EXIF unless given one: GPS, phone and time stay behind
    output = io.BytesIO()
    square.save(output, "AVIF", quality=PHOTO_QUALITY)

    return output.getvalue()


def save_recipe_photo(
    session: Session, slug: str, data: bytes, alt: str | None, user: User
) -> Recipe | None:
    """Make the photo, save it as the recipe's new one, remove the old file.

    None when there is no recipe with this slug. ForbiddenError before any decoding when the user is neither the author nor an
    admin; the errors of square_avif for a bad upload. The description sent
    replaces the old one: a new photo shows something else. None leaves it empty,
    so the title stands in.
    """

    recipe = read_recipe(session, slug)
    if recipe is None:
        return None
    ensure_author_or_admin(user, recipe.user_id)
    avif = square_avif(data)

    name = f"1x1_{recipe.slug}-{int(time.time())}.avif"
    path = photos_dir() / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(avif)

    # both addresses read now: after a rollback recipe.image_url would load the old
    # one from the database again
    old_url, new_url = recipe.image_url, photo_url(name)
    # a second photo within the same second gets the same name: its file has
    # already replaced the first one and must be neither removed nor kept twice
    replaced = old_url != new_url

    recipe.image_url = new_url
    recipe.image_alt = alt
    session.add(recipe)
    try:
        session.commit()
    except Exception:
        session.rollback()
        if replaced:
            path.unlink(missing_ok=True)
        raise
    session.refresh(recipe)

    if replaced:
        remove_photo_file(old_url)

    return recipe


def delete_recipe_photo(session: Session, slug: str, user: User) -> Recipe | None:
    """Clear the photo and its description, then remove the file.

    None when there is no recipe with this slug, NoPhotoError when it has no photo,
    ForbiddenError when the user is neither the author nor an admin.
    """

    recipe = read_recipe(session, slug)
    if recipe is None:
        return None
    ensure_author_or_admin(user, recipe.user_id)
    if recipe.image_url is None:
        raise NoPhotoError(f"Recipe {recipe.title} has no photo.")

    old_url = recipe.image_url
    recipe.image_url = None
    recipe.image_alt = None
    session.add(recipe)
    session.commit()
    session.refresh(recipe)
    remove_photo_file(old_url)

    return recipe


def _on_white(image: Image.Image) -> Image.Image:
    """RGB, with a transparent background (a PNG cut-out) turned white, not black."""

    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        white = Image.new("RGB", rgba.size, "white")
        white.paste(rgba, mask=rgba.getchannel("A"))
        return white

    return image.convert("RGB")


def _unsupported(found: str | None) -> str:
    accepted = ", ".join(ACCEPTED_FORMATS)
    what = f"a {found} picture" if found else "not a picture Pillow can read"
    return f"The upload is {what}; send one of {accepted}."
