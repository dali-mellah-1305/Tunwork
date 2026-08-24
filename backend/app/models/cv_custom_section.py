"""Sections personnalisees d'un CV.

Un seul modele generique couvre tous les catalogues "autres sections"
(benevolat, associations, publications, conferences, prix, centres
d'interet, references, formations complementaires, activites) ainsi que les
sections entierement libres, via le discriminant `kind`. Le frontend adapte
l'affichage au `kind` (par exemple : les centres d'interet n'affichent que
`title`, sous forme de tag).
"""

from datetime import date
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cv import Cv


class CvCustomSection(TimestampMixin, Base):
    """Section additionnelle du CV (benevolat, publications, interets, ...)."""

    __tablename__ = "cv_custom_sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))

    cv: Mapped["Cv"] = relationship(back_populates="custom_sections")
    entries: Mapped[List["CvCustomSectionEntry"]] = relationship(
        back_populates="custom_section",
        cascade="all, delete-orphan",
        order_by="CvCustomSectionEntry.order_index",
    )

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvCustomSection id={0} cv_id={1} kind={2}>".format(self.id, self.cv_id, self.kind)


class CvCustomSectionEntry(TimestampMixin, Base):
    """Element d'une section personnalisee (une mission benevole, une reference, ...)."""

    __tablename__ = "cv_custom_section_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    custom_section_id: Mapped[int] = mapped_column(
        ForeignKey("cv_custom_sections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    title: Mapped[Optional[str]] = mapped_column(String(200))
    subtitle: Mapped[Optional[str]] = mapped_column(String(200))
    organization: Mapped[Optional[str]] = mapped_column(String(150))
    location: Mapped[Optional[str]] = mapped_column(String(150))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    description: Mapped[Optional[str]] = mapped_column(Text)
    url: Mapped[Optional[str]] = mapped_column(String(500))
    extra: Mapped[Optional[dict]] = mapped_column(JSON)

    custom_section: Mapped["CvCustomSection"] = relationship(back_populates="entries")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvCustomSectionEntry id={0} custom_section_id={1}>".format(self.id, self.custom_section_id)
