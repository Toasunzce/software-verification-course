import httpx
import pytest
import respx

from app.clients.llm import GroqClient
from app.core.exceptions import DocumentNotFoundError, LLMError
from app.db.models import DocumentRecord
from tests.conftest import GROQ_URL


def test_repository_add_and_get(repo):
    doc = repo.add(DocumentRecord(filename="a.txt", file_path="p"))

    assert repo.get(doc.id).filename == "a.txt"


def test_repository_get_missing_raises(repo):
    with pytest.raises(DocumentNotFoundError):
        repo.get(999)


@respx.mock
def test_groq_returns_text():
    respx.post(GROQ_URL).mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})
    )

    assert GroqClient("k", "m", GROQ_URL).complete("question") == "hi"


@respx.mock
@pytest.mark.parametrize("status", [500, 429])
def test_groq_error_status_raises_llm_error(status):
    respx.post(GROQ_URL).mock(return_value=httpx.Response(status))

    with pytest.raises(LLMError):
        GroqClient("k", "m", GROQ_URL).complete("question")
