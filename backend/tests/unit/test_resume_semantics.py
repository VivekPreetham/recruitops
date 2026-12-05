from app.agents.resume_semantics import extract_semantics, try_extract_semantics
from app.schemas.resume_semantics import SemanticResume
from tests.helpers import FakeLLM


def test_empty_text_skips_llm():
    llm = FakeLLM([SemanticResume()])
    assert extract_semantics("  ", llm=llm).projects == []
    assert llm.calls == 0


def test_llm_failure_does_not_raise():
    llm = FakeLLM([RuntimeError("provider down")])
    assert try_extract_semantics("Built an API", llm=llm).projects == []
