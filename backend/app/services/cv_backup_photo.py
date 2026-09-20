"""Photos embarquées dans une sauvegarde JSON, sans téléchargement d'URL distante."""
import base64
import binascii
import io
import re
from PIL import Image, UnidentifiedImageError


def decode_photo(value):
    match = re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)', value)
    if not match:
        raise ValueError('Photo JSON invalide (PNG, JPEG ou WEBP attendu).')
    try:
        content = base64.b64decode(re.sub(r'\s', '', match[2]), validate=True)
        if len(content) > 5 * 1024 * 1024:
            raise ValueError('La photo dépasse 5 Mo.')
        with Image.open(io.BytesIO(content)) as image:
            if image.format.lower() != match[1] or image.width * image.height > 25000000:
                raise ValueError('Photo incompatible.')
            image.verify()
    except (binascii.Error, UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Photo illisible.') from exc
    return 'image/' + match[1], content
