import httpx
import pytest
import respx

from tests.conftest import GROQ_URL

TEXT = "python is a programming language used for software"

CONTENT = TEXT.encode()
def upload(client, name="a.txt", content=CONTENT):
    return client.post("/documents", files={"file": (name, content)})


def test_lifecycle_upload_index_search_archive_delete(client):
    doc_id = upload(client).json()["id"]

    indexed = client.post(f"/documents/{doc_id}/index").json()
    found = client.post("/search", json={"query": "python"}).json()
    archived = client.post(f"/documents/{doc_id}/archive").json()
    after_archive = client.post("/search", json={"query": "python"}).json()
    deleted = client.delete(f"/documents/{doc_id}")

    assert indexed["status"] == "indexed"
    assert found[0]["document_id"] == doc_id
    assert archived["status"] == "archived"
    assert after_archive == []
    assert deleted.status_code == 204
    assert client.get(f"/documents/{doc_id}").status_code == 404


def test_failed_index_then_retry_succeeds(client, tmp_path):
    doc_id = upload(client).json()["id"]
    path = next(tmp_path.iterdir())
    path.write_text("", encoding="utf-8")

    failed = client.post(f"/documents/{doc_id}/index").json()
    path.write_text(TEXT, encoding="utf-8")
    retried = client.post(f"/documents/{doc_id}/index").json()

    assert failed["status"] == "failed"
    assert retried["status"] == "indexed"


def test_archive_before_index_returns_409(client):
    doc_id = upload(client).json()["id"]

    assert client.post(f"/documents/{doc_id}/archive").status_code == 409


@respx.mock
def test_ask_returns_502_when_groq_fails(client):
    doc_id = upload(client).json()["id"]
    client.post(f"/documents/{doc_id}/index")
    respx.post(GROQ_URL).mock(return_value=httpx.Response(500))

    response = client.post("/ask", json={"question": "what is python"})

    assert response.status_code == 502
    assert "detail" in response.json()


@pytest.mark.parametrize("payload,expected", [
    ({"query": ""}, 422),
    ({"query": "x", "top_k": 0}, 422),
    ({"query": "x", "top_k": 21}, 422),
    ({"query": "x", "top_k": 20}, 200),
])
def test_search_validation(client, payload, expected):
    assert client.post("/search", json=payload).status_code == expected


def test_upload_unsupported_format_returns_415(client):
    assert upload(client, name="a.exe").status_code == 415


@pytest.mark.xfail(strict=True, reason="ISSUE-1: пустой файл принимается")
def test_upload_empty_file_returns_422(client):
    assert upload(client, content=b"").status_code == 422


@pytest.mark.xfail(strict=True, reason="ISSUE-2: несуществующий document_id даёт 200")
def test_search_unknown_document_returns_404(client):
    assert client.post(
        "/search", json={"query": "x", "document_id": 999}
    ).status_code == 404
