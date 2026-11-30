"""Profil rasmini tayyorlash: kvadrat qilib qirqish, 400×400, JPEG."""
import io
import uuid

from django.core.files.base import ContentFile

MAX_UPLOAD = 5 * 1024 * 1024
SIZE = 400


class AvatarError(ValueError):
    pass


def process_avatar(uploaded):
    from PIL import Image, ImageOps, UnidentifiedImageError

    if uploaded.size > MAX_UPLOAD:
        raise AvatarError("Rasm hajmi 5 MB dan oshmasligi kerak.")
    try:
        img = Image.open(uploaded)
        img.verify()
        uploaded.seek(0)
        img = Image.open(uploaded)
    except (UnidentifiedImageError, OSError) as exc:
        raise AvatarError("Fayl rasm emas yoki buzilgan. JPG, PNG yoki WEBP yuklang.") from exc
    img = ImageOps.exif_transpose(img).convert("RGB")
    img = ImageOps.fit(img, (SIZE, SIZE), Image.LANCZOS, centering=(0.5, 0.4))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, optimize=True)
    return ContentFile(buf.getvalue(), name=f"{uuid.uuid4().hex[:12]}.jpg")


def remove_avatar(user):
    if user.avatar:
        user.avatar.storage.delete(user.avatar.name)
        user.avatar = None
        user.save(update_fields=["avatar"])
