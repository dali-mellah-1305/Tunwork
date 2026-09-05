"""
SQLAlchemy ORM model mapping to the existing `job` table in jobs.db.
Column schema matches scraper/database.py exactly.
"""
from sqlalchemy import Column, String, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Job(Base):
    """ORM representation of the `job` table created by scraper/database.py."""

    __tablename__ = "job"

    id = Column(String, primary_key=True, index=True)
    title = Column(Text, nullable=True)
    company = Column(Text, nullable=True)
    location = Column(Text, nullable=True)
    date = Column(String, nullable=True)
    contract_type = Column(String, nullable=True)
    salary = Column(String, nullable=True)
    industry = Column(Text, nullable=True)
    experience = Column(Text, nullable=True)
    education_level = Column(Text, nullable=True)
    reference = Column(String, nullable=True)
    availability = Column(String, nullable=True)
    description_full = Column(Text, nullable=True)
    url = Column(Text, nullable=True)
    source = Column(String, nullable=True)
    scraped_at = Column(String, nullable=True)

    def to_dict(self) -> dict:
        """Return a plain dictionary of all columns."""
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "date": self.date,
            "contract_type": self.contract_type,
            "salary": self.salary,
            "industry": self.industry,
            "experience": self.experience,
            "education_level": self.education_level,
            "reference": self.reference,
            "availability": self.availability,
            "description_full": self.description_full,
            "url": self.url,
            "source": self.source,
            "scraped_at": self.scraped_at,
        }
