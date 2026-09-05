"""
Package Scraper pour Keejob et TunisieTravail
"""

from .base import BaseScraper
from .core import KeejobScraper
from .tunisietravail_core import TunisieTravailScraper

__all__ = ["BaseScraper", "KeejobScraper", "TunisieTravailScraper"]
