import pytest

from app.core.exceptions import (
    DocumentNotReadyError,
    InvalidTransitionError,
    UnsupportedFileTypeError,
)
from app.db.models import DocumentRecord
from app.db.models import DocumentStatus as S
from app.services.document_service import DocumentService
from app.services.indexing import IndexingService
from app.services.qa import NO_ANSWER, QAService
from app.services.summary import SummaryService


def make_doc(status=S.UPLOADED):
    return DocumentRecord(id=1, filename="a.txt", file_path="/tmp/x.txt", status=status)


@pytest.mark.parametrize("start,target", [
    (S.UPLOADED, S.PROCESSING),
    (S.PROCESSING, S.INDEXED),
    (S.PROCESSING, S.FAILED),
    (S.FAILED, S.PROCESSING),
    (S.INDEXED, S.ARCHIVED),
])
def test_transition_allowed(start, target):
    doc = make_doc(start)

    doc.transition_to(target)

    assert doc.status == target


@pytest.mark.parametrize("start,target", [
    (S.UPLOADED, S.ARCHIVED),
    (S.INDEXED, S.PROCESSING),
    (S.ARCHIVED, S.PROCESSING),
])
def test_transition_forbidden_raises(start, target):
    doc = make_doc(start)

    with pytest.raises(InvalidTransitionError):
        doc.transition_to(target)


def test_upload_unsupported_format_raises_and_saves_nothing(mocker, tmp_path):
    repo = mocker.Mock()

    with pytest.raises(UnsupportedFileTypeError):
        DocumentService(repo, mocker.Mock(), str(tmp_path)).upload("a.exe", b"data")

    repo.add.assert_not_called()


def test_archive_not_indexed_raises(mocker):
    repo = mocker.Mock()
    repo.get.return_value = make_doc(S.UPLOADED)

    with pytest.raises(InvalidTransitionError):
        DocumentService(repo, mocker.Mock(), "x").archive(1)


def test_index_empty_document_marks_failed(mocker):
    repo, splitter = mocker.Mock(), mocker.Mock()
    repo.get.return_value = make_doc()
    repo.save.side_effect = lambda d: d
    splitter.split_documents.return_value = []
    service = IndexingService(
        repo, mocker.Mock(), splitter, mocker.Mock(), mocker.Mock(), mocker.Mock()
    )

    doc = service.index(1)

    assert doc.status == S.FAILED and doc.error


def test_ask_without_hits_skips_llm(mocker):
    embedder, store, llm = mocker.Mock(), mocker.Mock(), mocker.Mock()
    embedder.embed.return_value = [[0.1]]
    store.search.return_value = []

    result = QAService(mocker.Mock(), embedder, store, llm, 4).answer("q")

    assert result.answer == NO_ANSWER
    llm.complete.assert_not_called()


def test_summary_not_indexed_raises(mocker):
    repo = mocker.Mock()
    repo.get.return_value = make_doc(S.UPLOADED)

    with pytest.raises(DocumentNotReadyError):
        SummaryService(repo, mocker.Mock(), mocker.Mock()).summarize(1)


def test_summary_is_generated_once_then_cached(mocker):
    repo, store, llm = mocker.Mock(), mocker.Mock(), mocker.Mock()
    repo.get.return_value = make_doc(S.INDEXED)
    store.get_chunks.return_value = ["a"]
    llm.complete.return_value = "short"
    service = SummaryService(repo, store, llm)

    assert service.summarize(1) == service.summarize(1) == "short"
    llm.complete.assert_called_once()
