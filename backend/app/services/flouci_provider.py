"""Flouci v2 adapter. No business logic and no provider payloads in logs.

Sources: https://docs.flouci.com/api-reference/generate-transaction and
https://docs.flouci.com/api-reference/verify-transaction (2026-09-12).
"""

from dataclasses import dataclass
import re
from typing import Protocol
from urllib.parse import urlparse, quote

import httpx

from app.core.config import settings


class ProviderError(Exception):
    """A sanitized, potentially ambiguous provider/network failure."""


@dataclass(frozen=True)
class GeneratedPayment:
    payment_id: str
    url: str


@dataclass(frozen=True)
class VerifiedPayment:
    status: str
    amount: int
    reference: str


class PaymentProvider(Protocol):
    def create(self, reference: str, amount: int, callback_token: str) -> GeneratedPayment: ...
    def verify(self, payment_id: str) -> VerifiedPayment: ...


class FlouciPaymentProvider:
    base_url = "https://developers.flouci.com/api/v2"

    def __init__(self):
        if not settings.FLOUCI_PUBLIC_KEY or not settings.FLOUCI_PRIVATE_KEY:
            raise ProviderError("Le paiement n'est pas encore configuré.")
        for url in (settings.BILLING_PUBLIC_URL, settings.BILLING_API_PUBLIC_URL):
            parsed = urlparse(url)
            if not parsed.netloc or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
                raise ProviderError("Configuration des URL de paiement invalide.")
            if parsed.scheme != "https" and (settings.is_production or parsed.hostname not in {"localhost", "127.0.0.1"}):
                raise ProviderError("HTTPS est obligatoire pour le paiement.")
        if settings.is_production and not settings.AUTH_COOKIE_SECURE:
            raise ProviderError("Le cookie sécurisé est obligatoire en production.")

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            with httpx.Client(timeout=15, follow_redirects=False) as client:
                response = client.request(method, self.base_url + path, headers={
                    "Authorization": f"Bearer {settings.FLOUCI_PUBLIC_KEY}:{settings.FLOUCI_PRIVATE_KEY}",
                }, **kwargs)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError()
                return data
        except (httpx.HTTPError, ValueError, TypeError):
            raise ProviderError("Flouci est momentanément indisponible. Vérifiez le paiement avant de réessayer.") from None

    def create(self, reference: str, amount: int, callback_token: str) -> GeneratedPayment:
        front = settings.BILLING_PUBLIC_URL.rstrip("/")
        api = settings.BILLING_API_PUBLIC_URL.rstrip("/")
        data = self._request("POST", "/generate_payment", json={
            "amount": str(amount), "developer_tracking_id": reference,
            "accept_card": settings.FLOUCI_ACCEPT_CARD,
            "success_link": f"{front}/payment/return?transaction={reference}&result=success",
            "fail_link": f"{front}/payment/return?transaction={reference}&result=fail",
            "webhook": f"{api}{settings.API_PREFIX}/billing/callback/{reference}/{callback_token}",
            "session_timeout_secs": 1200,
        })
        result = data.get("result")
        if not isinstance(result, dict) or result.get("success") is not True:
            raise ProviderError("La création du paiement n'a pas été confirmée.")
        payment_id, url = result.get("payment_id"), result.get("link")
        if not isinstance(payment_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", payment_id) or not isinstance(url, str):
            raise ProviderError("Réponse de paiement invalide.")
        try:
            parsed = urlparse(url)
            valid = (parsed.scheme == "https" and parsed.hostname in {"flouci.com", "www.flouci.com", "developers.flouci.com"}
                     and not parsed.username and not parsed.password and parsed.port in (None, 443))
        except ValueError:
            valid = False
        if not valid:
            raise ProviderError("URL de paiement invalide.")
        if result.get("developer_tracking_id") != reference:
            raise ProviderError("Référence de paiement invalide.")
        return GeneratedPayment(payment_id, url)

    def verify(self, payment_id: str) -> VerifiedPayment:
        data = self._request("GET", "/verify_payment/" + quote(payment_id, safe=""))
        result = data.get("result")
        if data.get("success") is not True or not isinstance(result, dict):
            raise ProviderError("Le paiement n'a pas pu être vérifié.")
        amount = result.get("amount")
        if type(amount) is not int or amount <= 0 or not isinstance(result.get("developer_tracking_id"), str):
            raise ProviderError("Réponse de vérification invalide.")
        if result.get("status") not in {"SUCCESS", "PENDING", "EXPIRED", "FAILURE"}:
            raise ProviderError("Statut Flouci non reconnu ; vérification manuelle nécessaire.")
        return VerifiedPayment(result["status"], amount, result["developer_tracking_id"])


def get_payment_provider() -> PaymentProvider:
    return FlouciPaymentProvider()
