"""Routes des quatre boutons d'amelioration du CV.

Repartition volontaire du travail :

- Design  : aucun appel IA, application immediate et versionnee.
- Audit   : detection entierement deterministe, jamais de score produit par
            un modele (un score qui bouge sans que le CV bouge detruit la
            confiance).
- Forme   : passe deterministe puis, seulement si necessaire, passe modele.
- Contenu : passe modele seule.

Contenu, Forme et Audit ne modifient RIEN : ils produisent des propositions,
que le candidat applique via `/proposals/apply` (voir `cv_versions.py`).
Design est la seule action qui ecrit directement - elle ne fait que deplacer
des reglages de mise en forme, sans jamais toucher au contenu.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.cv import CvRead
from app.schemas.cv_improve import (
    AuditFixRequest,
    AuditFixResponse,
    AuditResponse,
    ContrastCheckResponse,
    ImproveContentRequest,
    ImproveFormRequest,
    ImproveResponse,
    MissingInfoRead,
    StyleUpdateRequest,
)
from app.schemas.cv_version import ProposalCheckRead
from app.services import (
    ats_service,
    cv_audit_service,
    cv_formatting,
    cv_proposal_service,
    cv_scorecard_service,
    cv_service,
    cv_style_catalog,
    cv_template_catalog,
    cv_version_service,
)
from app.services.ai import improve_options
from app.services.ai import service as ai_service

router = APIRouter(prefix="/cv", tags=["cv-improve"])


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_or_404(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Le service IA est momentanément indisponible.",
    )


def _checked_to_read(item: cv_proposal_service.CheckedProposal) -> ProposalCheckRead:
    proposal = item.proposal
    return ProposalCheckRead(
        id=proposal["id"],
        target=proposal["target"],
        section_label=item.section_label,
        option_key=proposal.get("option_key"),
        before=proposal.get("before"),
        after=proposal.get("after"),
        reason=proposal.get("reason"),
        auto_applicable=proposal.get("auto_applicable", False),
        blocked=item.blocked,
        blocked_reasons=item.reasons,
    )


def _validated(db: Database, cv_id: int, proposals: List[Dict[str, Any]]) -> List[ProposalCheckRead]:
    """Passe le lot au validateur anti-invention avant tout affichage."""
    document = db.cvs.find_one({"_id": cv_id})
    return [_checked_to_read(item) for item in cv_proposal_service.check_all(document, proposals)]


# ---------------------------------------------------------------------------
# Bouton 1 - Design
# ---------------------------------------------------------------------------


@router.get("/{cv_id}/style/catalog", summary="Catalogue des reglages de mise en forme")
def style_catalog(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    _get_owned_cv(db, cv_id, current_user)
    return cv_style_catalog.catalog()


@router.get(
    "/{cv_id}/style/contrast",
    response_model=ContrastCheckResponse,
    summary="Verifier le contraste WCAG d'une couleur",
)
def style_contrast(
    cv_id: int,
    color: str = Query(..., description="Couleur au format #rrggbb"),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ContrastCheckResponse:
    _get_owned_cv(db, cv_id, current_user)
    if not cv_style_catalog.HEX_RE.match(color):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La couleur doit être au format hexadécimal (#rrggbb).",
        )
    return ContrastCheckResponse(**cv_style_catalog.accessible_variant(color))


@router.patch("/{cv_id}/style", response_model=CvRead, summary="Appliquer des reglages de mise en forme")
def update_style(
    cv_id: int,
    payload: StyleUpdateRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvRead:
    """Ecrit directement : le panneau Design ne passe pas par des propositions.

    Un reglage de mise en forme est immediatement visible et sans risque
    factuel - le soumettre a une revue avant/apres n'apporterait rien. Il reste
    versionne, donc annulable comme le reste.

    `template_id` (etape "Choisir le modele de CV") applique le PRESET du
    modele choisi dans `design_settings` avant d'y fusionner un eventuel
    `design_settings` explicite de la meme requete - le modele pose une base,
    l'utilisateur peut l'affiner dans le meme geste (voir plan4.md §8.3).
    """
    cv = _get_owned_cv(db, cv_id, current_user)

    updates: Dict[str, Any] = {}
    design_patch: Dict[str, Any] = {}
    chosen_template_name: Optional[str] = None

    if payload.template_id is not None:
        if not cv_template_catalog.is_known_template(payload.template_id):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Modèle de CV inconnu."
            )
        template = cv_template_catalog.get_template(payload.template_id)
        updates["template_id"] = payload.template_id
        design_patch.update(template["design_preset"])
        chosen_template_name = template["name"]

    if payload.design_settings is not None:
        design_patch.update(payload.design_settings.model_dump(exclude_unset=True))

    if design_patch:
        merged = dict(cv.design_settings or {})
        merged.update(design_patch)
        updates["design_settings"] = merged

    if payload.sections_order is not None:
        updates["sections_order"] = list(payload.sections_order)
    if payload.hidden_sections is not None:
        updates["hidden_sections"] = list(payload.hidden_sections)

    if not updates:
        return cv_service.to_read_model(cv)

    default_label = "Modèle « {0} » appliqué".format(chosen_template_name) if chosen_template_name else "Mise en forme modifiée"

    cv_version_service.begin_change(db, cv.id)
    db.cvs.update_one({"_id": cv.id}, {"$set": updates})
    cv_version_service.record_change(db, cv.id, source="design", label=payload.label or default_label)

    return cv_service.to_read_model(cv_service.get_cv_owned(db, cv.id, current_user.id))


# ---------------------------------------------------------------------------
# Bouton 2 - Contenu
# ---------------------------------------------------------------------------


@router.get("/{cv_id}/options/content", summary="Catalogue des options de contenu")
def content_options(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    cv = _get_owned_cv(db, cv_id, current_user)
    catalog = improve_options.content_catalog()
    # Les experiences sont listees pour permettre un ciblage element par
    # element ("retravailler seulement mon poste actuel").
    catalog["experiences"] = [
        {
            "order_index": exp.order_index,
            "label": "{0} — {1}".format(exp.job_title, exp.company),
            "is_current": exp.is_current,
        }
        for exp in cv.experiences
    ]
    return catalog


@router.post("/{cv_id}/improve/content", response_model=ImproveResponse, summary="Ameliorer le contenu")
def improve_content(
    cv_id: int,
    payload: ImproveContentRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImproveResponse:
    cv = _get_owned_cv(db, cv_id, current_user)

    try:
        proposals, missing = ai_service.improve(
            cv,
            kind="content",
            sections=list(payload.sections),
            option_keys=list(payload.options),
            parameters={
                "intensity": payload.intensity,
                "tone": payload.tone,
                "length": payload.length,
            },
            experience_indexes=payload.experience_indexes,
            free_note=payload.free_note,
            job_description=payload.job_description,
            target_role=payload.target_role,
        )
    except ai_service.AIServiceUnavailableError:
        raise _unavailable()

    return ImproveResponse(
        proposals=_validated(db, cv.id, proposals),
        missing_info=[MissingInfoRead(**item) for item in missing],
        deterministic_count=0,
    )


# ---------------------------------------------------------------------------
# Bouton 3 - Forme
# ---------------------------------------------------------------------------


@router.get("/{cv_id}/options/form", summary="Catalogue des options de forme")
def form_options(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    _get_owned_cv(db, cv_id, current_user)
    return improve_options.form_catalog()


@router.post("/{cv_id}/improve/form", response_model=ImproveResponse, summary="Ameliorer la forme")
def improve_form(
    cv_id: int,
    payload: ImproveFormRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImproveResponse:
    """Deux passes : coherence typographique en code, puis redaction par le modele.

    Si le modele est indisponible mais que des options deterministes ont ete
    cochees, on renvoie quand meme leurs corrections plutot que d'echouer :
    c'est precisement le genre de fonctionnalite qui doit continuer a marcher.
    """
    cv = _get_owned_cv(db, cv_id, current_user)

    deterministic = cv_formatting.build_proposals(cv, list(payload.options))

    ai_proposals: List[Dict[str, Any]] = []
    missing: List[Dict[str, str]] = []
    ai_available = True
    try:
        ai_proposals, missing = ai_service.improve(
            cv,
            kind="form",
            sections=list(payload.sections),
            option_keys=list(payload.options),
            parameters={
                "bullet_length": payload.bullet_length,
                "vocabulary": payload.vocabulary,
                "register": payload.register_level,
            },
            experience_indexes=payload.experience_indexes,
            free_note=payload.free_note,
        )
    except ai_service.AIServiceUnavailableError:
        if not deterministic:
            raise _unavailable()
        ai_available = False

    # Les corrections sures d'abord : le frontend les pre-coche et les regroupe.
    return ImproveResponse(
        proposals=_validated(db, cv.id, deterministic + ai_proposals),
        missing_info=[MissingInfoRead(**item) for item in missing],
        deterministic_count=len(deterministic),
        ai_available=ai_available,
    )


# ---------------------------------------------------------------------------
# Bouton 4 - Erreurs eliminatoires
# ---------------------------------------------------------------------------


@router.get("/{cv_id}/audit", response_model=AuditResponse, summary="Auditer le CV")
def audit_cv(
    cv_id: int,
    country: Optional[str] = Query(None, description="Pays de candidature (FR, DE, TN, UK, US, CA, INT)"),
    job_description: Optional[str] = Query(
        None, max_length=5000, description="Offre d'emploi facultative : active les sous-scores Pertinence/Personnalisation"
    ),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AuditResponse:
    cv = _get_owned_cv(db, cv_id, current_user)

    if country and country not in cv_audit_service.COUNTRY_LABELS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Pays de candidature inconnu."
        )

    # Memoriser le choix evite de le redemander a chaque ouverture du panneau.
    if country and country != getattr(cv, "country_profile", None):
        db.cvs.update_one({"_id": cv.id}, {"$set": {"country_profile": country}})

    audit_report = cv_audit_service.audit(cv, country)
    # `job_description` conditionne uniquement matched/missing_keywords (voir
    # `ats_service.analyze`, qui les laisse vides sans offre) : les autres
    # signaux (resultats chiffres, chronologie) sont toujours calcules.
    ats_report = ats_service.analyze(cv, job_description or "")
    sub_scores = cv_scorecard_service.build_scorecard(cv, audit_report, ats_report)

    return AuditResponse(
        **audit_report,
        sub_scores=sub_scores,
        matched_keywords=ats_report["matched_keywords"],
        missing_keywords=ats_report["missing_keywords"],
        has_quantified_results=ats_report["has_quantified_results"],
        chronology_consistent=ats_report["chronology_consistent"],
    )


@router.post("/{cv_id}/audit/fix", response_model=AuditFixResponse, summary="Corriger des anomalies")
def audit_fix(
    cv_id: int,
    payload: AuditFixRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AuditFixResponse:
    """Convertit les anomalies auto-corrigeables en propositions standard.

    N'ecrit rien : les propositions repartent vers `/proposals/apply`, comme
    celles des boutons Contenu et Forme.
    """
    cv = _get_owned_cv(db, cv_id, current_user)
    proposals = cv_audit_service.auto_fix_proposals(cv, list(payload.issue_ids), payload.country)
    return AuditFixResponse(proposals=_validated(db, cv.id, proposals))
