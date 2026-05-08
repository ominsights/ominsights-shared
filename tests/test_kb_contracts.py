import pytest
from pydantic import ValidationError

from shared_layer.model.kb_contracts import KBArtifactShape, ResolvedKBContext, StyleExtractionRequest


def test_kb_artifact_shape_values_match_business_service_taxonomy():
    assert {shape.value for shape in KBArtifactShape} == {
        "policy",
        "style_guide",
        "template_schema",
        "checklist",
        "exemplar",
        "terminology",
        "boilerplate",
    }


def test_resolved_kb_context_defaults_to_empty_runtime_buckets():
    context = ResolvedKBContext()

    assert context.policies == []
    assert context.style_guides == []
    assert context.checklists == []
    assert context.terminologies == []
    assert context.templates == []
    assert context.exemplars == []
    assert context.trace == []
    assert context.total_token_cost == 0


def test_style_extraction_request_validates_cross_service_payload_shape():
    request = StyleExtractionRequest(document_text="x" * 100)

    assert request.document_text == "x" * 100
    assert request.document_title == "Uploaded Document"

    with pytest.raises(ValidationError):
        StyleExtractionRequest(document_text="too short")
