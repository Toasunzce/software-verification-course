import hashlib
import uuid

import chromadb
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.clients.llm import GroqClient
from app.core import dependencies as deps
from app.core.config import Settings
from app.db.database import Base, make_engine
from app.main import create_app
from app.ml.vector_store import ChromaVectorStore
from app.repositories.document_repository import DocumentRepository
from app.services.classifier import ClassifierService

GROQ_URL = "https://groq.test/v1/chat/completions"


class FakeEmbedder:
    """Быстрая замена тяжёлой модели: мешок слов в 64-мерном векторе."""

    def embed(self, texts):
        result = []
        for text in texts:
            vec = [0.0] * 64
            for word in text.lower().split():
                vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            result.append([v / norm for v in vec])
        return result


@pytest.fixture
def session():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


@pytest.fixture
def repo(session):
    return DocumentRepository(session)


@pytest.fixture
def client(session, tmp_path):
    embedder = FakeEmbedder()
    store = ChromaVectorStore(chromadb.EphemeralClient(), f"t_{uuid.uuid4().hex}")
    settings = Settings(upload_dir=str(tmp_path), groq_url=GROQ_URL)
    app = create_app()
    app.dependency_overrides.update({
        deps.get_session: lambda: session,
        deps.get_settings: lambda: settings,
        deps.get_embedder: lambda: embedder,
        deps.get_vector_store: lambda: store,
        deps.get_llm_client: lambda: GroqClient("key", "m", GROQ_URL),
        deps.get_classifier: lambda: ClassifierService(embedder, settings.categories),
    })
    return TestClient(app)
