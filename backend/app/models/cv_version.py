"""Instantanes d'un CV, permettant de restaurer une version anterieure.

Un instantane est cree explicitement par le candidat (action "Enregistrer une
version"), jamais automatiquement a chaque sauvegarde automatique : cela
eviterait une explosion du nombre de lignes sans valeur ajoutee.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.cv import Cv


class CvVersion(Base):
    """Instantane immuable du contenu d'un CV a un instant donne."""

    __tablename__ = "cv_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[Optional[str]] = mapped_column(String(150))
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    cv: Mapped["Cv"] = relationship(back_populates="versions")

    def __repr__(self) -> str:  # pragma: no cover - aide au debug uniquement
        return "<CvVersion id={0} cv_id={1}>".format(self.id, self.cv_id)
