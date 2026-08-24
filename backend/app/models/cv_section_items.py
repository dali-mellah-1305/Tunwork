"""Elements repetables d'un CV : experiences, formations, competences, ...

Chaque table possede `cv_id` (suppression en cascade) et `order_index`, qui
porte l'ordre choisi par le candidat. Les listes courtes (missions,
technologies, ...) sont stockees en JSON plutot que normalisees : elles
n'ont pas d'existence propre en dehors de leur element parent.
"""

from datetime import date
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cv import Cv


class CvExperience(TimestampMixin, Base):
    """Experience professionnelle d'un CV."""

    __tablename__ = "cv_experiences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    job_title: Mapped[str] = mapped_column(String(150), nullable=False)
    company: Mapped[str] = mapped_column(String(150), nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(120))
    country: Mapped[Optional[str]] = mapped_column(String(120))
    contract_type: Mapped[Optional[str]] = mapped_column(String(30))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    start_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    missions: Mapped[Optional[list]] = mapped_column(JSON)
    achievements: Mapped[Optional[list]] = mapped_column(JSON)
    technologies: Mapped[Optional[list]] = mapped_column(JSON)

    cv: Mapped["Cv"] = relationship(back_populates="experiences")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvExperience id={0} cv_id={1} job_title={2}>".format(self.id, self.cv_id, self.job_title)


class CvEducation(TimestampMixin, Base):
    """Formation / parcours academique d'un CV."""

    __tablename__ = "cv_education_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    degree: Mapped[str] = mapped_column(String(150), nullable=False)
    institution: Mapped[str] = mapped_column(String(150), nullable=False)
    field_of_study: Mapped[Optional[str]] = mapped_column(String(150))
    city: Mapped[Optional[str]] = mapped_column(String(120))
    country: Mapped[Optional[str]] = mapped_column(String(120))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    start_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    honors: Mapped[Optional[str]] = mapped_column(String(150))
    projects: Mapped[Optional[list]] = mapped_column(JSON)

    cv: Mapped["Cv"] = relationship(back_populates="education_entries")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvEducation id={0} cv_id={1} degree={2}>".format(self.id, self.cv_id, self.degree)


class CvSkill(TimestampMixin, Base):
    """Competence (technique, metier, management, outil, soft skill)."""

    __tablename__ = "cv_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    level: Mapped[Optional[str]] = mapped_column(String(20))
    years_experience: Mapped[Optional[int]] = mapped_column(Integer)

    cv: Mapped["Cv"] = relationship(back_populates="skills")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvSkill id={0} cv_id={1} name={2}>".format(self.id, self.cv_id, self.name)


class CvLanguage(TimestampMixin, Base):
    """Langue parlee, avec son niveau (echelle descriptive ou CECRL)."""

    __tablename__ = "cv_languages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # "descriptive" contient 11 caracteres : 10 tronquait/refusait la valeur
    # par defaut sur PostgreSQL.
    level_scale: Mapped[str] = mapped_column(String(20), nullable=False, default="descriptive")
    level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    cv: Mapped["Cv"] = relationship(back_populates="languages")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvLanguage id={0} cv_id={1} name={2}>".format(self.id, self.cv_id, self.name)


class CvCertification(TimestampMixin, Base):
    """Certification obtenue par le candidat."""

    __tablename__ = "cv_certifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    issuer: Mapped[Optional[str]] = mapped_column(String(150))
    issue_date: Mapped[Optional[date]] = mapped_column(Date)
    issue_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    expiry_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    credential_id: Mapped[Optional[str]] = mapped_column(String(120))
    url: Mapped[Optional[str]] = mapped_column(String(500))

    cv: Mapped["Cv"] = relationship(back_populates="certifications")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvCertification id={0} cv_id={1} name={2}>".format(self.id, self.cv_id, self.name)


class CvProject(TimestampMixin, Base):
    """Projet (personnel, associatif, freelance, academique, ...)."""

    __tablename__ = "cv_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[Optional[str]] = mapped_column(String(150))
    description: Mapped[Optional[str]] = mapped_column(Text)
    technologies: Mapped[Optional[list]] = mapped_column(JSON)
    url: Mapped[Optional[str]] = mapped_column(String(500))
    repository_url: Mapped[Optional[str]] = mapped_column(String(500))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    start_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date_precision: Mapped[Optional[str]] = mapped_column(String(10))
    achievements: Mapped[Optional[list]] = mapped_column(JSON)

    cv: Mapped["Cv"] = relationship(back_populates="projects")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvProject id={0} cv_id={1} name={2}>".format(self.id, self.cv_id, self.name)
