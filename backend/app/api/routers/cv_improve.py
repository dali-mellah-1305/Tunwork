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

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.api.device import get_device_hash
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.ai_quota import QuotaRead
from app.schemas.cv import CvRead, DesignSettings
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
    ai_quota_service,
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
from app.services.ai import usage_context

router = APIRouter(prefix="/cv", tags=["cv-improve"])

# En-tete facultatif portant l'identifiant de generation (idempotence quota,
# voir 3_Essaies.md section G) : QuickImprovePanel declenche /improve/content
# ET /improve/form en parallele pour un seul clic candidat et leur fait
# partager le meme en-tete, afin qu'un seul essai soit reserve pour les deux
# appels. Absent -> chaque requete est traitee comme une action independante.
GENERATION_ID_HEADER = "X-Generation-Id"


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


def _quota_exceeded(state: ai_quota_service.QuotaState) -> HTTPException:
    """429 : quota profil et/ou appareil epuise. Compose AVANT tout appel IA (3_Essaies.md section G)."""
    quota = QuotaRead.from_state(state)
    headers = None
    if quota.next_available_at is not None:
        # Heure locale du serveur : aucune notion de fuseau utilisateur n'existe
        # ailleurs dans ce projet (deploiement mono-fuseau) - voir 3_Essaies.md.
        local_time = quota.next_available_at.astimezone().strftime("%H:%M")
        message = (
            "Limite de génération atteinte. Votre prochaine génération sera "
            "disponible à partir de {0}.".format(local_time)
        )
        retry_after = max(1, int((quota.next_available_at - datetime.now(timezone.utc)).total_seconds()))
        headers = {"Retry-After": str(retry_after)}
    else:
        message = "Limite de génération atteinte. Réessayez dans quelques instants."
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={"message": message, "reason": "RATE_LIMIT_REACHED", "quota": quota.model_dump(mode="json")},
        headers=headers,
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


@router.get(
    "/{cv_id}/style/preview",
    response_model=DesignSettings,
    summary="Simuler les reglages qu'appliquerait un modele (sans rien ecrire)",
)
def style_preview(
    cv_id: int,
    template_id: str = Query(..., description="Modele dont on veut simuler l'application."),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DesignSettings:
    """Reponse au bouton "Aperçu" de la bibliotheque de modeles.

    Un modele n'est PAS seulement un composant de rendu : son identite
    visuelle vient aussi de son preset de `design_settings` (couleurs,
    polices, colonnes, frise...). Un apercu qui ne changerait que
    `template_id` afficherait donc le bon gabarit avec l'ancien habillage -
    trois modeles d'une meme famille y paraitraient identiques.

    Cette route renvoie les reglages FUSIONNES via
    `cv_template_catalog.design_settings_for`, la meme fonction qu'utilise
    `PATCH /{cv_id}/style` pour ecrire : l'apercu montre donc exactement ce
    que "Sélectionner" produira, sans rien enregistrer ni versionner tant que
    le candidat n'a pas confirme.
    """
    cv = _get_owned_cv(db, cv_id, current_user)
    if not cv_template_catalog.is_known_template(template_id):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Modèle de CV inconnu.")
    return DesignSettings.model_validate(cv_template_catalog.design_settings_for(cv.design_settings, template_id))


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
        # Un modele retire du catalogue reste lisible/exportable par les CV
        # qui l'utilisent deja (cf. `get_template`), mais ne doit plus pouvoir
        # etre CHOISI - sinon un lien d'apercu perime le reactiverait de fait.
        if not cv_template_catalog.is_active_template(db, payload.template_id):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Ce modèle n'est plus disponible dans la bibliothèque.",
            )
        template = cv_template_catalog.get_template(payload.template_id)
        updates["template_id"] = payload.template_id
        # `design_preset` : meme accesseur que celui derriere
        # GET /style/preview, donc ce qui est ecrit ici est exactement ce que
        # le candidat a vu en apercu avant de confirmer.
        design_patch.update(cv_template_catalog.design_preset(payload.template_id))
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
    request: Request,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> ImproveResponse:
    cv = _get_owned_cv(db, cv_id, current_user)

    # Verifie AVANT toute reservation : si aucun palier n'est configure,
    # aucun appel reseau n'aura lieu (voir ai_service._complete_with_model),
    # donc aucun essai ne doit etre consomme (3_Essaies.md section 7).
    if not ai_service.is_configured():
        raise _unavailable()

    generation_id = request.headers.get(GENERATION_ID_HEADER) or str(uuid4())
    try:
        quota_state = ai_quota_service.reserve_attempt(
            db, current_user.id, device_hash, generation_id, "improve_content"
        )
    except ai_quota_service.QuotaExceededError as exc:
        raise _quota_exceeded(exc.state)

    try:
        with usage_context.track(db, user_id=current_user.id, feature="improve_content", cv_id=cv_id):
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
        # Le fournisseur a ete contacte (au moins une fois dans la chaine de
        # fallback) : des tokens ont pu etre factures, l'essai reste consomme.
        ai_quota_service.finalize_attempt(db, generation_id, "failed")
        raise _unavailable()

    ai_quota_service.finalize_attempt(db, generation_id, "succeeded")

    return ImproveResponse(
        proposals=_validated(db, cv.id, proposals),
        missing_info=[MissingInfoRead(**item) for item in missing],
        deterministic_count=0,
        quota=QuotaRead.from_state(quota_state),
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
    request: Request,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
    device_hash: str = Depends(get_device_hash),
) -> ImproveResponse:
    """Deux passes : coherence typographique en code, puis redaction par le modele.

    Si le modele est indisponible mais que des options deterministes ont ete
    cochees, on renvoie quand meme leurs corrections plutot que d'echouer :
    c'est precisement le genre de fonctionnalite qui doit continuer a marcher.

    Quota : QuickImprovePanel declenche ce bouton ET `/improve/content` en
    parallele pour un seul clic candidat (voir GENERATION_ID_HEADER) - un
    essai n'est reserve que si le modele est effectivement sollicite. Si l'IA
    n'est pas configuree mais que des corrections deterministes existent, la
    reponse reste 200 sans consommer d'essai (aucun appel reseau n'a lieu).
    """
    cv = _get_owned_cv(db, cv_id, current_user)

    deterministic = cv_formatting.build_proposals(cv, list(payload.options))

    ai_proposals: List[Dict[str, Any]] = []
    missing: List[Dict[str, str]] = []
    ai_available = True
    quota_state: Optional[ai_quota_service.QuotaState] = None

    if not ai_service.is_configured():
        if not deterministic:
            raise _unavailable()
        ai_available = False
        quota_state = ai_quota_service.peek_quota(db, current_user.id, device_hash)
    else:
        generation_id = request.headers.get(GENERATION_ID_HEADER) or str(uuid4())
        try:
            quota_state = ai_quota_service.reserve_attempt(
                db, current_user.id, device_hash, generation_id, "improve_form"
            )
        except ai_quota_service.QuotaExceededError as exc:
            raise _quota_exceeded(exc.state)

        try:
            with usage_context.track(db, user_id=current_user.id, feature="improve_form", cv_id=cv_id):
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
            ai_quota_service.finalize_attempt(db, generation_id, "succeeded")
        except ai_service.AIServiceUnavailableError:
            ai_quota_service.finalize_attempt(db, generation_id, "failed")
            if not deterministic:
                raise _unavailable()
            ai_available = False

    # Les corrections sures d'abord : le frontend les pre-coche et les regroupe.
    return ImproveResponse(
        proposals=_validated(db, cv.id, deterministic + ai_proposals),
        missing_info=[MissingInfoRead(**item) for item in missing],
        deterministic_count=len(deterministic),
        ai_available=ai_available,
        quota=QuotaRead.from_state(quota_state) if quota_state is not None else None,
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
