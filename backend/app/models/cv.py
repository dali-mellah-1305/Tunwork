"""Modele CV : document principal construit par le candidat.

Les informations personnelles restent des colonnes directes de `Cv` (pas de
table separee) car elles n'ont pas de cycle de vie independant : elles sont
toujours chargees et enregistrees avec le reste du CV. Les sections
repetables (experiences, formations, ...) sont des tables enfants reliees
par `cv_id`.
"""

from datetime import date
from typing import List, Optional

from sqlalchemy import JSON, Date, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin

CV_NAME_MAX_LENGTH = 150
CV_DEFAULT_NAME = "Mon CV"


class Cv(TimestampMixin, Base):
    """CV d'un candidat : informations personnelles, cible et parametres."""

    __tablename__ = "cvs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(
        String(CV_NAME_MAX_LENGTH),
        nullable=False,
        default=CV_DEFAULT_NAME,
        server_default=text("'Mon CV'"),
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default=text("'draft'")
    )
    language: Mapped[str] = mapped_column(
        String(10), nullable=False, default="fr", server_default=text("'fr'")
    )

    # --- Informations personnelles ---
    first_name: Mapped[Optional[str]] = mapped_column(String(80))
    last_name: Mapped[Optional[str]] = mapped_column(String(80))
    headline: Mapped[Optional[str]] = mapped_column(String(150))
    photo_url: Mapped[Optional[str]] = mapped_column(String(500))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    address: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[Optional[str]] = mapped_column(String(120))
    postal_code: Mapped[Optional[str]] = mapped_column(String(20))
    country: Mapped[Optional[str]] = mapped_column(String(120))
    birth_date: Mapped[Optional[date]] = mapped_column(Date)
    age: Mapped[Optional[int]] = mapped_column(Integer)
    driving_license: Mapped[Optional[str]] = mapped_column(String(50))
    nationality: Mapped[Optional[str]] = mapped_column(String(80))
    region: Mapped[Optional[str]] = mapped_column(String(120))
    website_url: Mapped[Optional[str]] = mapped_column(String(500))
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(500))
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500))
    github_url: Mapped[Optional[str]] = mapped_column(String(500))
    other_links: Mapped[Optional[list]] = mapped_column(JSON)
    visible_optional_fields: Mapped[Optional[list]] = mapped_column(JSON)

    # --- Profil professionnel ---
    professional_summary: Mapped[Optional[str]] = mapped_column(Text)
    professional_objective: Mapped[Optional[str]] = mapped_column(Text)
    years_experience: Mapped[Optional[int]] = mapped_column(Integer)

    # --- Cible (poste vise, utilisee par les fonctionnalites IA) ---
    target_job_title: Mapped[Optional[str]] = mapped_column(String(150))
    target_job_description: Mapped[Optional[str]] = mapped_column(Text)
    target_sector: Mapped[Optional[str]] = mapped_column(String(120))
    target_experience_level: Mapped[Optional[str]] = mapped_column(String(30))

    # --- Mise en forme ---
    design_settings: Mapped[Optional[dict]] = mapped_column(JSON)
    sections_order: Mapped[Optional[list]] = mapped_column(JSON)
    hidden_sections: Mapped[Optional[list]] = mapped_column(JSON)

    experiences: Mapped[List["CvExperience"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvExperience.order_index"
    )
    education_entries: Mapped[List["CvEducation"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvEducation.order_index"
    )
    skills: Mapped[List["CvSkill"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvSkill.order_index"
    )
    languages: Mapped[List["CvLanguage"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvLanguage.order_index"
    )
    certifications: Mapped[List["CvCertification"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvCertification.order_index"
    )
    projects: Mapped[List["CvProject"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvProject.order_index"
    )
    custom_sections: Mapped[List["CvCustomSection"]] = relationship(
        back_populates="cv", cascade="all, delete-orphan", order_by="CvCustomSection.order_index"
    )
    versions: Mapped[List["CvVersion"]] = relationship(back_populates="cv", cascade="all, delete-orphan")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<Cv id={0} user_id={1} name={2}>".format(self.id, self.user_id, self.name)
