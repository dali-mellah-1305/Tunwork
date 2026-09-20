"""Schemas de la consommation de tokens IA (espace administrateur)."""

from typing import List

from pydantic import BaseModel


class AiUsagePeriodTotals(BaseModel):
    """Totaux agreges par MongoDB pour une periode donnee (aujourd'hui ou ce mois)."""

    input_tokens: int
    output_tokens: int
    total_tokens: int
    calls: int


class AiUsageSummary(BaseModel):
    """Consommation totale, tous candidats et tous modeles confondus."""

    today: AiUsagePeriodTotals
    month: AiUsagePeriodTotals


class AiUsageCandidateRow(BaseModel):
    user_id: int
    full_name: str
    email: str
    today_tokens: int
    week_tokens: int
    month_tokens: int


class PaginatedAiUsageByCandidate(BaseModel):
    """Page de consommation par candidat (meme forme que `PaginatedUsers`)."""

    items: List[AiUsageCandidateRow]
    total: int
    page: int
    page_size: int


class AiUsageModelRow(BaseModel):
    provider: str
    model: str
    today_tokens: int
    month_tokens: int
    is_cavi_model: bool = False
    is_configured: bool = False


class AiUsageByModelSeries(BaseModel):
    items: List[AiUsageModelRow]
