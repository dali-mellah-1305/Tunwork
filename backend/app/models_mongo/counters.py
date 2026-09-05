"""Compteurs auto-incrementes.

MongoDB n'a pas d'equivalent natif a `SERIAL`/`AUTOINCREMENT`. Ce module
reproduit le pattern standard (une collection `counters`, un `$inc`
atomique) pour que `users._id` et `cvs._id` restent des entiers : le JWT
(`sub`), les routes (`cv_id: int`) et le frontend (`Cv.id`/`User.id` types
`number`) en dependent, et rien ne justifie de les casser pour cette
migration.
"""

from pymongo import ReturnDocument
from pymongo.database import Database


def next_id(db: Database, counter_name: str) -> int:
    """Retourne le prochain entier de la sequence `counter_name` (cree si absente)."""
    document = db.counters.find_one_and_update(
        {"_id": counter_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return document["seq"]
