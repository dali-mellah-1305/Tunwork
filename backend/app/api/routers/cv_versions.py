"""Routes de l'historique de CV : versions, Annuler / Retablir, propositions.

Toutes les actions qui modifient le CV passent par `/proposals/apply` :
c'est le seul endroit ou une proposition est appliquee, et donc le seul
endroit ou le validateur anti-invention peut etre contourne par oubli. Les
futurs boutons (Contenu, Forme, Erreurs eliminatoires) produisent des
propositions ; ils ne les appliquent pas eux-memes.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.database import get_db
from app.models_mongo.cv_version import CvVersion
from app.models_mongo.user import User
from app.schemas.cv import CvRead
from app.schemas.cv_version import (
    CvHistoryRead,
    CvVersionCreate,
    CvVersionPin,
    CvVersionRead,
    ProposalApplyRequest,
    ProposalApplyResponse,
    ProposalCheckRead,
    ProposalValidateRequest,
    ProposalValidateResponse,
    VersionDiffEntry,
    VersionDiffResponse,
)
from app.services import cv_proposal_service, cv_service, cv_version_service

router = APIRouter(prefix="/cv", tags=["cv-versions"])


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_or_404(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


def _version_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version introuvable.")


def _to_read(version: CvVersion, current_id) -> CvVersionRead:
    return CvVersionRead(
        id=str(version.id),
        parent_id=str(version.parent_id) if version.parent_id else None,
        label=version.label,
        source=version.source,
        pinned=version.pinned,
        is_current=current_id is not None and version.id == current_id,
        created_at=version.created_at,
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


def _current_version_id(db: Database, cv_id: int):
    document = db.cvs.find_one({"_id": cv_id}, {"current_version_id": 1})
    return (document or {}).get("current_version_id")


@router.get("/{cv_id}/versions", response_model=CvHistoryRead, summary="Historique des versions")
def list_versions(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvHistoryRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    current_id = _current_version_id(db, cv.id)
    versions = cv_version_service.list_versions(db, cv.id)
    return CvHistoryRead(
        versions=[_to_read(version, current_id) for version in versions],
        current_version_id=str(current_id) if current_id else None,
        can_undo=cv_version_service.can_undo(db, cv.id),
        can_redo=cv_version_service.can_redo(db, cv.id),
    )


@router.post(
    "/{cv_id}/versions",
    response_model=CvVersionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Enregistrer l'etat courant comme version",
)
def create_version(
    cv_id: int,
    payload: CvVersionCreate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvVersionRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    cv_version_service.begin_change(db, cv.id)
    version = cv_version_service.record_change(db, cv.id, source=payload.source, label=payload.label)
    return _to_read(version, version.id)


@router.post(
    "/{cv_id}/versions/{version_id}/restore",
    response_model=CvRead,
    summary="Restaurer une version",
)
def restore_version(
    cv_id: int,
    version_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        restored = cv_version_service.restore(db, cv.id, cv_version_service.parse_version_id(version_id))
    except cv_version_service.VersionNotFoundError:
        raise _version_not_found()
    return cv_service.to_read_model(restored)


@router.patch(
    "/{cv_id}/versions/{version_id}",
    response_model=CvVersionRead,
    summary="Epingler ou desepingler une version",
)
def pin_version(
    cv_id: int,
    version_id: str,
    payload: CvVersionPin,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CvVersionRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        version = cv_version_service.set_pinned(
            db, cv.id, cv_version_service.parse_version_id(version_id), payload.pinned
        )
    except cv_version_service.VersionNotFoundError:
        raise _version_not_found()
    return _to_read(version, _current_version_id(db, cv.id))


@router.post("/{cv_id}/undo", response_model=CvRead, summary="Annuler la derniere modification")
def undo(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        restored = cv_version_service.undo(db, cv.id)
    except cv_version_service.NothingToUndoError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Aucune modification à annuler."
        )
    except cv_version_service.VersionNotFoundError:
        raise _version_not_found()
    return cv_service.to_read_model(restored)


@router.post("/{cv_id}/redo", response_model=CvRead, summary="Retablir la modification annulee")
def redo(
    cv_id: int, db: Database = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CvRead:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        restored = cv_version_service.redo(db, cv.id)
    except cv_version_service.NothingToRedoError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Aucune modification à rétablir."
        )
    except cv_version_service.VersionNotFoundError:
        raise _version_not_found()
    return cv_service.to_read_model(restored)


@router.get(
    "/{cv_id}/versions/diff",
    response_model=VersionDiffResponse,
    summary="Comparer deux versions",
)
def diff_versions(
    cv_id: int,
    a: str = Query(..., description="Version de reference"),
    b: str = Query(..., description="Version comparee"),
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VersionDiffResponse:
    cv = _get_owned_cv(db, cv_id, current_user)
    try:
        left = cv_version_service.get_version(db, cv.id, cv_version_service.parse_version_id(a))
        right = cv_version_service.get_version(db, cv.id, cv_version_service.parse_version_id(b))
    except cv_version_service.VersionNotFoundError:
        raise _version_not_found()

    changes = cv_proposal_service.diff_versions(left.snapshot, right.snapshot)
    return VersionDiffResponse(changes=[VersionDiffEntry(**change) for change in changes])


@router.post(
    "/{cv_id}/proposals/validate",
    response_model=ProposalValidateResponse,
    summary="Valider des propositions sans les appliquer",
)
def validate_proposals(
    cv_id: int,
    payload: ProposalValidateRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProposalValidateResponse:
    cv = _get_owned_cv(db, cv_id, current_user)
    document = db.cvs.find_one({"_id": cv.id})
    checked = cv_proposal_service.check_all(
        document, [item.model_dump() for item in payload.proposals]
    )
    return ProposalValidateResponse(proposals=[_checked_to_read(item) for item in checked])


@router.post(
    "/{cv_id}/proposals/apply",
    response_model=ProposalApplyResponse,
    summary="Appliquer les propositions retenues",
)
def apply_proposals(
    cv_id: int,
    payload: ProposalApplyRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProposalApplyResponse:
    cv = _get_owned_cv(db, cv_id, current_user)

    _cv, applied, rejected = cv_proposal_service.apply_proposals(
        db,
        cv.id,
        [item.model_dump() for item in payload.proposals],
        payload.proposal_ids,
        source=payload.source,
        label=payload.label,
    )

    current_id = _current_version_id(db, cv.id)
    return ProposalApplyResponse(
        applied=[_checked_to_read(item) for item in applied],
        rejected=[_checked_to_read(item) for item in rejected],
        version_id=str(current_id) if current_id and applied else None,
        can_undo=cv_version_service.can_undo(db, cv.id),
        can_redo=cv_version_service.can_redo(db, cv.id),
    )
