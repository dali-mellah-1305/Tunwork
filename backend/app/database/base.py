"""Base declarative commune a tous les modeles."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Classe de base des modeles SQLAlchemy 2.0."""
