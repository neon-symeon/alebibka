"""square_avif: any accepted upload becomes a 768 x 768 AVIF, upright, without EXIF.

The pictures are drawn here, so no photo file is needed: a left half red and a right
half blue show which way the picture was turned.
"""

import io

import pytest
from PIL import ExifTags, Image
from pillow_heif import register_heif_opener

from app.services import PhotoTooLargeError, UnsupportedPhotoError, square_avif
from app.services.photo import MAX_PHOTO_BYTES, PHOTO_SIZE

register_heif_opener()

RED, BLUE = (255, 0, 0), (0, 0, 255)


def red_and_blue(
    width: int = 1200, height: int = 800, mode: str = "RGB"
) -> Image.Image:
    """Left half red, right half blue."""
    image = Image.new(mode, (width, height), RED)
    image.paste(BLUE, (width // 2, 0, width, height))
    return image


def encoded(image: Image.Image, fmt: str, **options: object) -> bytes:
    data = io.BytesIO()
    image.save(data, fmt, **options)
    return data.getvalue()


def opened(avif: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(avif))
    image.load()
    return image


def is_near(
    photo: Image.Image, xy: tuple[int, int], colour: tuple[int, int, int]
) -> bool:
    """AVIF is lossy: a pure colour comes back a few steps off."""
    pixel = photo.getpixel(xy)
    assert isinstance(pixel, tuple)
    return all(abs(a - b) <= 40 for a, b in zip(pixel[:3], colour, strict=True))


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "AVIF", "HEIF"])
def test_every_accepted_format_becomes_a_square_avif(fmt: str) -> None:
    photo = opened(square_avif(encoded(red_and_blue(), fmt)))

    assert photo.format == "AVIF"
    assert photo.size == (PHOTO_SIZE, PHOTO_SIZE)


def test_a_jpeg_with_more_pictures_inside_gives_the_main_one() -> None:
    """MPO: a JPEG followed by more pictures, e.g. from an iPhone; Pillow opens it
    as MPO, not JPEG. The main picture (the first) becomes the photo."""
    main, extra = red_and_blue(), Image.new("RGB", (1200, 800), (0, 255, 0))
    upload = encoded(main, "MPO", save_all=True, append_images=[extra])
    assert Image.open(io.BytesIO(upload)).format == "MPO"

    photo = opened(square_avif(upload))

    assert is_near(photo, (50, 384), RED)
    assert is_near(photo, (718, 384), BLUE)


def test_the_square_is_cut_from_the_middle_not_squeezed() -> None:
    """Of 1200 x 800 the middle 800 x 800 stays (x 200-1000).

    A red band on the left third (x 0-400) keeps x 200-400, a quarter of the square:
    up to about x 192 after scaling. Squeezed instead, it would reach x 256.
    """
    banded = Image.new("RGB", (1200, 800), BLUE)
    banded.paste(RED, (0, 0, 400, 800))

    photo = opened(square_avif(encoded(banded, "PNG")))

    assert is_near(photo, (150, 384), RED)
    assert is_near(photo, (230, 384), BLUE)


def test_a_small_picture_is_enlarged_to_the_square() -> None:
    photo = opened(square_avif(encoded(red_and_blue(120, 80), "PNG")))

    assert photo.size == (PHOTO_SIZE, PHOTO_SIZE)


def test_a_photo_is_turned_upright_by_its_exif() -> None:
    """Orientation 6: turn 90 degrees clockwise to view, so the left half goes on top."""
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6

    photo = opened(square_avif(encoded(red_and_blue(), "JPEG", exif=exif.tobytes())))

    assert is_near(photo, (700, 50), RED)  # top: was the left half
    assert is_near(photo, (50, 700), BLUE)  # bottom: was the right half


def test_a_heic_is_turned_upright_once_not_twice() -> None:
    """pillow-heif turns the picture when opening and clears the orientation, so the
    EXIF turn that follows must find nothing left to do."""
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6

    photo = opened(square_avif(encoded(red_and_blue(), "HEIF", exif=exif.tobytes())))

    assert is_near(photo, (700, 50), RED)
    assert is_near(photo, (50, 700), BLUE)


def test_exif_with_the_place_and_the_phone_is_not_kept() -> None:
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "Apple"
    exif[ExifTags.Base.Model] = "iPhone 13 Pro"
    exif.get_ifd(ExifTags.IFD.GPSInfo)[ExifTags.GPS.GPSLatitude] = (52.0, 13.0, 0.0)
    upload = encoded(red_and_blue(), "JPEG", exif=exif.tobytes())
    assert Image.open(io.BytesIO(upload)).getexif()[ExifTags.Base.Model]  # it is there

    photo = opened(square_avif(upload))

    assert not photo.getexif()
    assert "exif" not in photo.info


def test_a_transparent_background_becomes_white() -> None:
    cut_out = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
    cut_out.paste((255, 0, 0, 255), (300, 300, 500, 500))

    photo = opened(square_avif(encoded(cut_out, "PNG")))

    assert is_near(photo, (20, 20), (255, 255, 255))
    assert is_near(photo, (384, 384), RED)


@pytest.mark.parametrize(
    "upload",
    [
        b"just some text",
        b"",
        encoded(red_and_blue(), "GIF"),
        encoded(red_and_blue(), "JPEG")[:2000],  # cut off mid-way
    ],
    ids=["text", "empty", "gif", "truncated-jpeg"],
)
def test_anything_but_an_accepted_picture_is_unsupported(upload: bytes) -> None:
    with pytest.raises(UnsupportedPhotoError):
        square_avif(upload)


def test_the_name_says_nothing_only_the_content_counts() -> None:
    """A GIF stays a GIF whatever it is called: square_avif never sees the name."""
    with pytest.raises(UnsupportedPhotoError, match="GIF"):
        square_avif(encoded(red_and_blue(), "GIF"))


def test_an_upload_over_10_mb_is_too_large() -> None:
    upload = encoded(red_and_blue(), "PNG")
    upload += b"\0" * (MAX_PHOTO_BYTES + 1 - len(upload))

    with pytest.raises(PhotoTooLargeError):
        square_avif(upload)


def test_an_upload_of_exactly_10_mb_is_taken() -> None:
    """A PNG ignores bytes after its end, so padding keeps it readable."""
    upload = encoded(red_and_blue(), "PNG")
    upload += b"\0" * (MAX_PHOTO_BYTES - len(upload))

    assert opened(square_avif(upload)).size == (PHOTO_SIZE, PHOTO_SIZE)


def test_a_decompression_bomb_is_too_large(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pillow refuses over twice MAX_IMAGE_PIXELS; a low limit stands in for a bomb."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)

    with pytest.raises(PhotoTooLargeError):
        square_avif(encoded(red_and_blue(), "PNG"))
