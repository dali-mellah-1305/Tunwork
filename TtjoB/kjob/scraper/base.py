from abc import ABC, abstractmethod
from typing import Callable, Any

class BaseScraper(ABC):
    """
    Classe de base pour tous les scrapers.
    Garantit une interface commune pour l'interface utilisateur.
    """
    
    @property
    @abstractmethod
    def source_name(self) -> str:
        """Retourne le nom de la source (ex: 'Keejob', 'TunisieTravail')."""
        pass
        
    @abstractmethod
    def scrape(
        self, 
        pages: int = 3, 
        date_filter: str | None = None, 
        detail_mode: bool = True,
        on_progress: Callable[[float, float, str], Any] | None = None
    ) -> list[dict]:
        """
        Point d'entrée principal pour le scraping.
        
        Args:
            pages: Nombre de pages à scraper.
            date_filter: Date cible au format JJ/MM/AAAA. None pour tout scraper.
            detail_mode: Si True, scrape les détails de chaque offre (si applicable).
            on_progress: Callback optionnel pour la progression (current_step, total_steps, message).
            
        Returns:
            Liste de dictionnaires représentant les offres.
            Chaque dictionnaire doit inclure une clé 'source'.
        """
        pass
        
    @abstractmethod
    def stop(self) -> None:
        """Arrête le scraper en cours d'exécution de manière propre."""
        pass
