"""Limite la creation de comptes par appareil et par IP.

Le quota de generations IA est lie au compte ET a l'appareil (cookie), mais
un cookie se supprime : creer un compte avec un autre email depuis un
navigateur vierge redonnait des essais. Plafonner les inscriptions rend ce
contournement couteux (voir 3_Essaies.md).

Meme motif que `ai_quota_service` : on INSERE d'abord la reservation, puis on
compte ; des inscriptions simultanees se voient donc les unes les autres et ne
peuvent pas depasser la limite ensemble. Une reservation refusee, ou dont la
creation de compte echoue, est supprimee et ne consomme rien.
"""

import hashlib
import hmac
import ipaddress
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from pymongo.database import Database

from app.core.config import settings

COLLECTION = "signup_attempts"


class SignupLimitReachedError(Exception):
    """Trop de comptes crees depuis cet appareil ou ce reseau sur la fenetre."""


def client_ip_key(host: Optional[str]) -> Optional[str]:
    """Cle stable pour une IP, ou None si elle n'identifie personne.

    None pour un hote non-IP, une adresse loopback ou non specifiee. Une IPv6
    est ramenee a son prefixe /64 (un abonne en controle des milliards) ; une
    IPv4 "mappee" en IPv6 est ramenee a l'IPv4.
    """
    if not host:
        return None
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_unspecified:
        return None
    if ip.version == 6:
        return str(ipaddress.ip_network("{0}/64".format(ip), strict=False).network_address)
    return str(ip)


def _hash_ip(ip_key: str) -> str:
    secret = settings.DEVICE_ID_HMAC_SECRET or settings.JWT_SECRET_KEY
    return hmac.new(secret.encode("utf-8"), "signup-ip:{0}".format(ip_key).encode("utf-8"), hashlib.sha256).hexdigest()


def _over_limit(db: Database, field: str, value: Optional[str], maximum: int, cutoff: datetime) -> bool:
    if value is None or maximum <= 0:
        return False
    count = db[COLLECTION].count_documents({field: value, "created_at": {"$gt": cutoff}})
    return count > maximum


def reserve(db: Database, device_hash: str, host: Optional[str]) -> Optional[Any]:
    """Reserve une inscription, ou leve `SignupLimitReachedError`.

    Retourne l'identifiant de reservation (a passer a `release()` si la
    creation du compte echoue), ou None quand aucune limite n'est active.
    """
    if settings.SIGNUP_MAX_PER_DEVICE <= 0 and settings.SIGNUP_MAX_PER_IP <= 0:
        return None

    ip_key = client_ip_key(host) if settings.SIGNUP_MAX_PER_IP > 0 else None
    ip_hash = _hash_ip(ip_key) if ip_key else None
    now = datetime.now(timezone.utc)
    window = timedelta(hours=settings.SIGNUP_WINDOW_HOURS)

    reservation_id = db[COLLECTION].insert_one(
        {"device_hash": device_hash, "ip_hash": ip_hash, "created_at": now, "expires_at": now + window}
    ).inserted_id

    cutoff = now - window
    if _over_limit(db, "device_hash", device_hash, settings.SIGNUP_MAX_PER_DEVICE, cutoff) or _over_limit(
        db, "ip_hash", ip_hash, settings.SIGNUP_MAX_PER_IP, cutoff
    ):
        db[COLLECTION].delete_one({"_id": reservation_id})
        raise SignupLimitReachedError()
    return reservation_id


def release(db: Database, reservation_id: Optional[Any]) -> None:
    """Rend une reservation dont le compte n'a finalement pas ete cree."""
    if reservation_id is not None:
        db[COLLECTION].delete_one({"_id": reservation_id})
