"""Upload de la photo de profil d'un CV.

Le fichier est valide (type MIME, taille) puis enregistre sous un nom
genere aleatoirement (jamais le nom fourni par l'utilisateur) dans
`UPLOAD_DIR/cv_photos/`, en dehors de tout controle d'acces fin : seule
l'imprevisibilite du nom de fichier protege l'URL, ce qui est un compromis
acceptable pour une photo qu'un candidat destine de toute facon a un CV
partage.
"""

import uuid
from pathlib import Path
from typing import Optional

from fastapi import UploadFile

from app.core.config import settings

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


class CvPhotoError(Exception):
    """Erreur metier liee a l'upload de la photo."""


class InvalidPhotoTypeError(CvPhotoError):
    """Le type MIME du fichier n'est pas une image supportee."""


class PhotoTooLargeError(CvPhotoError):
    """Le fichier depasse la taille maximale autorisee."""


def _photos_dir() -> Path:
    directory = Path(settings.UPLOAD_DIR) / "cv_photos"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def save_photo(upload: UploadFile, content: bytes) -> str:
    """Valide et enregistre la photo, retourne son URL publique (`/uploads/...`)."""
    content_type = (upload.content_type or "").lower()
    extension = ALLOWED_CONTENT_TYPES.get(content_type)
    if extension is None:
        raise InvalidPhotoTypeError(content_type)

    max_bytes = settings.MAX_PHOTO_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise PhotoTooLargeError(len(content))

    filename = "{0}.{1}".format(uuid.uuid4().hex, extension)
    file_path = _photos_dir() / filename
    file_path.write_bytes(content)

    return "/api/uploads/cv_photos/{0}".format(filename)


def delete_photo(photo_url: Optional[str]) -> None:
    """Supprime le fichier associe a une `photo_url`, sans erreur si absent."""
    if not photo_url or not photo_url.startswith("/api/uploads/cv_photos/"):
        return
    filename = photo_url.rsplit("/", 1)[-1]
    # Rejette toute tentative de traversee de repertoire via un nom errone.
    if "/" in filename or "\\" in filename or filename in ("", ".", ".."):
        return
    file_path = _photos_dir() / filename
    file_path.unlink(missing_ok=True)
