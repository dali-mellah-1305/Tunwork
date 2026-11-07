import pytest
from app.schemas.cv_import import CvImportDraft, CvImportExperience, CvImportFieldEvidence
from app.services import cv_import_service as service


@pytest.mark.parametrize("source,expected,precision", [
    ("2022", "2022-01-01", "year"),
    ("Janvier 2022", "2022-01-01", "month"),
    ("Mars 2024", "2024-03-01", "month"),
    ("January 2022", "2022-01-01", "month"),
    ("March 2024", "2024-03-01", "month"),
    ("01/2022", "2022-01-01", "month"),
    ("Depuis 2023", "2023-01-01", "year"),
    ("Since 2023", "2023-01-01", "year"),
    ("13/2022", None, None),
    ("2024-02-31", None, None),
    ("Present", None, None),
])
def test_source_date_precision_is_not_invented(source, expected, precision):
    assert service._normalize_partial_date(source) == (expected, precision)


def test_duplicate_removal_keeps_correct_nested_evidence():
    first = CvImportExperience(job_title="Engineer", company="Acme", start_date="2022-01-01",
                               technologies=["Python", "python", "SQL"])
    second = CvImportExperience(job_title="Engineer", company="Acme", start_date="2024-01-01",
                                technologies=["Java"])
    draft = CvImportDraft(raw_text="UNCHANGED", ai_structured=True, experiences=[first, first.model_copy(), second],
                          skills=["Python", "python", "SQL"])
    sql = CvImportFieldEvidence(block_id="p1:b02", source_text="SQL")
    java = CvImportFieldEvidence(block_id="p1:b03", source_text="Java")
    evidence = {"$.experiences[0].technologies[2]": sql,
                "$.experiences[2].technologies[0]": java, "$.skills[2]": sql}
    result, proofs = service._deduplicate_draft(draft, evidence)
    assert len(result.experiences) == 2  # same employer, distinct dates retained
    assert result.experiences[0].technologies == ["Python", "SQL"]
    assert proofs["$.experiences[0].technologies[1]"].block_id == "p1:b02"
    assert proofs["$.experiences[1].technologies[0]"].block_id == "p1:b03"
    assert proofs["$.skills[1]"].source_text == "SQL"
    assert result.raw_text == "UNCHANGED"


def test_cleanup_preserves_raw_document_and_evidence_positions():
    source = {"skills": ["  Py\u200bthon  ", "SQL"], "description": "  First  line\n Second line "}
    cleaned = service._normalise_extracted_strings(source)
    assert cleaned["skills"] == ["Python", "SQL"]
    assert cleaned["description"] == "First line\nSecond line"
    assert source["skills"][0] != "Python"


@pytest.mark.parametrize("start,sp,end,ep,expected", [
    ("2022-01-01", "month", "2024-03-01", "month", 26),
    ("2022-01-31", "day", "2022-03-01", "day", 1),
    ("2022-01-01", "year", "2024-03-01", "month", None),
    ("2024-01-01", "month", "2022-01-01", "month", None),
])
def test_duration_requires_sufficient_date_precision(start, sp, end, ep, expected):
    assert service._duration_months(start, sp, end, ep, False) == expected
