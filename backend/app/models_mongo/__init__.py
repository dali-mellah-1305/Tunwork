"""Modeles de domaine (Pydantic) pour la persistance MongoDB.

Chaque modele reprend les noms de champs des anciennes classes SQLAlchemy
(`app/models/*.py`) afin que `CvRead.model_validate(cv)` et les services qui
lisent un objet `Cv` par attribut (job_matching, ats_service, ...)
continuent de fonctionner sans modification.
"""

from app.models_mongo.admin_notification import AdminNotification
from app.models_mongo.cv import (
    Cv,
    CvCertification,
    CvCustomSection,
    CvCustomSectionEntry,
    CvEducation,
    CvExperience,
    CvLanguage,
    CvProject,
    CvSkill,
)
from app.models_mongo.cv_version import CvVersion
from app.models_mongo.job_offer import JobOffer
from app.models_mongo.scraping_run import ScrapingRun
from app.models_mongo.user import User

__all__ = [
    "User",
    "Cv",
    "CvExperience",
    "CvEducation",
    "CvSkill",
    "CvLanguage",
    "CvCertification",
    "CvProject",
    "CvCustomSection",
    "CvCustomSectionEntry",
    "CvVersion",
    "JobOffer",
    "ScrapingRun",
    "AdminNotification",
]
