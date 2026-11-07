"""Extraction du texte d'un .doc (Word 97-2003, format binaire OLE), sans binaire externe.

Le texte d'un .doc n'est pas stocke en clair d'un seul tenant : le flux
`WordDocument` contient des fragments, et la "piece table" (structure `Clx`
du flux `0Table`/`1Table`, specification [MS-DOC] 2.9.38) indique, pour
chaque plage de caracteres du document, ou se trouve son fragment et s'il est
encode en 8 bits (cp1252) ou en UTF-16LE. Suivre cette table restitue le texte
exact du document (corps, tableaux, zones de texte, en-tetes et pieds de page),
la ou un simple balayage du binaire melangerait texte et octets de mise en
forme.

Hors perimetre (leve `LegacyDocError`) : fichiers chiffres et formats
anterieurs a Word 97 (Word 6/95, nFib < 0x00C1).
"""

from __future__ import annotations

import io
import re
import struct
from typing import List

import olefile

_WORD_IDENT = 0xA5EC
_MIN_NFIB_WORD97 = 0x00C1
_FLAG_ENCRYPTED = 0x0100
_FLAG_TABLE_1 = 0x0200
# Position de fcClx dans FibRgFcLcb97 (34e paire fc/lcb, [MS-DOC] 2.5.6).
_FC_CLX_INDEX = 33
_IMAGE_STREAMS = ("Data", "WordDocument")
_IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")

# Champs Word : \x13 debut, \x14 separateur, \x15 fin. Le code du champ (entre
# debut et separateur, ex. HYPERLINK "...") est retire, son resultat affiche
# (entre separateur et fin) est conserve.
_FIELD_CODE_RE = re.compile(r"\x13[^\x13\x14\x15]*\x14")
_FIELD_NO_RESULT_RE = re.compile(r"\x13[^\x13\x14\x15]*\x15")
_CONTROL_TRANSLATION = str.maketrans({
    "\r": "\n",      # fin de paragraphe
    "\x0b": "\n",    # saut de ligne manuel
    "\x0c": "\n",    # saut de page / de section
    "\x07": "\n",    # fin de cellule / de ligne de tableau
    "\x1e": "-",     # trait d'union insecable
    "\x1f": "",      # trait d'union conditionnel
    "\xa0": " ",
    "\x15": "",
    "\x01": "",      # objet incorpore
    "\x08": "",      # objet dessine
    "\x05": "",      # marque de commentaire
    "\x02": "",      # appel de note
})


class LegacyDocError(Exception):
    """Le fichier .doc ne peut pas etre lu (corrompu, chiffre ou format pre-Word 97)."""


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _piece_table(table: bytes, fc_clx: int, lcb_clx: int) -> bytes:
    """Renvoie la PlcPcd en ignorant les Prc (modifications de proprietes) qui la precedent."""
    clx = table[fc_clx:fc_clx + lcb_clx]
    position = 0
    while position < len(clx):
        kind = clx[position]
        if kind == 0x01:  # Prc : cbGrpprl (2 octets) puis les donnees
            position += 3 + _u16(clx, position + 1)
        elif kind == 0x02:  # Pcdt : lcb (4 octets) puis la PlcPcd
            size = _u32(clx, position + 1)
            return clx[position + 5:position + 5 + size]
        else:
            break
    raise LegacyDocError("piece table introuvable")


def _clean(text: str) -> str:
    text = _FIELD_CODE_RE.sub("", text)
    text = _FIELD_NO_RESULT_RE.sub("", text)
    text = text.translate(_CONTROL_TRANSLATION)
    text = "".join(char for char in text if char in "\n\t" or ord(char) >= 0x20)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    # Les cellules vides et paragraphes vides produisent des lignes vides en serie.
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def extract_images(content: bytes, limit: int = 10) -> List[bytes]:
    """Images JPEG/PNG incorporees : flux `Data` (images en ligne), `WordDocument` (formes flottantes).

    Reperees par leur signature : chaque morceau court jusqu'a la fin du flux, le
    decodeur s'arretant de lui-meme a la fin de l'image. Les formats Windows
    (EMF, WMF, DIB) ne sont pas repris. Ne leve pas : un .doc sans image lisible
    renvoie une liste vide.
    """
    images: List[bytes] = []
    try:
        with olefile.OleFileIO(io.BytesIO(content)) as ole:
            for stream_name in _IMAGE_STREAMS:
                if not ole.exists(stream_name):
                    continue
                data = ole.openstream(stream_name).read()
                for signature in _IMAGE_SIGNATURES:
                    position = data.find(signature)
                    while position != -1 and len(images) < limit:
                        images.append(data[position:])
                        position = data.find(signature, position + len(signature))
    except Exception:  # OLE malforme : olefile leve des types varies
        return []
    return images


def extract_text(content: bytes) -> str:
    try:
        with olefile.OleFileIO(io.BytesIO(content)) as ole:
            if not ole.exists("WordDocument"):
                raise LegacyDocError("flux WordDocument absent")
            word = ole.openstream("WordDocument").read()
            if len(word) < 0x200 or _u16(word, 0) != _WORD_IDENT:
                raise LegacyDocError("en-tete FIB invalide")
            if _u16(word, 2) < _MIN_NFIB_WORD97:
                raise LegacyDocError("format anterieur a Word 97")
            flags = _u16(word, 0x0A)
            if flags & _FLAG_ENCRYPTED:
                raise LegacyDocError("document chiffre")
            table_name = "1Table" if flags & _FLAG_TABLE_1 else "0Table"
            if not ole.exists(table_name):
                raise LegacyDocError("flux de table absent")
            table = ole.openstream(table_name).read()
    except LegacyDocError:
        raise
    except Exception as exc:  # OLE malforme : olefile leve des types varies
        raise LegacyDocError("conteneur OLE illisible") from exc

    try:
        # FIB : base (32 o), fibRgW (csw x 2 o), fibRgLw (cslw x 4 o), puis fibRgFcLcb.
        csw = _u16(word, 32)
        cslw = _u16(word, 34 + csw * 2)
        rg_fc_lcb = 38 + csw * 2 + cslw * 4
        fc_clx = _u32(word, rg_fc_lcb + _FC_CLX_INDEX * 8)
        lcb_clx = _u32(word, rg_fc_lcb + _FC_CLX_INDEX * 8 + 4)
        plc = _piece_table(table, fc_clx, lcb_clx)
        # PlcPcd : (n + 1) positions de caracteres (4 o) puis n descripteurs Pcd (8 o).
        count = (len(plc) - 4) // 12
        positions = [_u32(plc, index * 4) for index in range(count + 1)]
        parts = []
        for index in range(count):
            fc_value = _u32(plc, (count + 1) * 4 + index * 8 + 2)
            length = positions[index + 1] - positions[index]
            if length <= 0:
                continue
            if fc_value & 0x40000000:  # fCompressed : 1 octet par caractere (cp1252)
                start = (fc_value & 0x3FFFFFFF) // 2
                parts.append(word[start:start + length].decode("cp1252", errors="replace"))
            else:
                start = fc_value & 0x3FFFFFFF
                parts.append(word[start:start + length * 2].decode("utf-16-le", errors="replace"))
    except (struct.error, IndexError) as exc:
        raise LegacyDocError("piece table invalide") from exc

    return _clean("".join(parts))
