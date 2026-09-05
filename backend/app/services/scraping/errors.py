"""Hierarchie d'erreurs du scraping.

Categories volontairement explicites (voir plan_scraping.md section 9) afin
que `runner.ScrapingService` puisse decider, par type d'erreur, si elle est
retryable, si elle doit interrompre tout le run (source entiere) ou seulement
faire echouer une offre.
"""


class ScrapingError(Exception):
    """Racine commune a toutes les erreurs de scraping."""


class NetworkError(ScrapingError):
    """Erreur reseau transitoire (connexion refusee, DNS, reset...)."""


class ScrapingTimeoutError(ScrapingError):
    """Depassement du delai imparti a une requete."""


class RateLimitError(ScrapingError):
    """Le site source a repondu 429 (Too Many Requests)."""

    def __init__(self, message: str = "", retry_after_seconds: float = 0.0) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ParsingError(ScrapingError):
    """Une offre individuelle n'a pas pu etre extraite correctement."""


class SourceUnavailableError(ScrapingError):
    """La source repond par une erreur serveur persistante (5xx) ou est injoignable."""


class SourceBlockedError(ScrapingError):
    """La source bloque explicitement l'acces (challenge anti-bot, 403 systematique).

    Ne doit JAMAIS declencher de retry ni de contournement : voir
    plan_scraping.md section 4. Produit toujours un run `failed`.
    """


class UnexpectedStructureError(ScrapingError):
    """Le HTML recu ne correspond plus a la structure attendue (site modifie).

    Signal fort qu'il faut re-capturer une fixture et mettre a jour les
    selecteurs de la source concernee (voir scripts/capture_source_fixture.py).
    """


class DatabaseError(ScrapingError):
    """Erreur lors de la persistance des offres ou du run en base."""
