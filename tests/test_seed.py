"""Auto-seeding, with Pinecone and the embeddings client replaced by fakes."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.core import config
from app.services import seed_service


class FakePinecone:
    """Keeps indexes in memory: name -> {"dimension": int, "vectors": dict}."""

    def __init__(self):
        self.indexes = {}
        self.deleted = []

    def has_index(self, name):
        return name in self.indexes

    def describe_index(self, name):
        return SimpleNamespace(dimension=self.indexes[name]["dimension"])

    def create_index(self, name, dimension, **_):
        self.indexes[name] = {"dimension": dimension, "vectors": {}}

    def delete_index(self, name):
        self.deleted.append(name)
        del self.indexes[name]

    def Index(self, name):
        store = self.indexes[name]["vectors"]
        return SimpleNamespace(
            upsert=lambda vectors: store.update({v["id"]: v for v in vectors}),
            describe_index_stats=lambda: SimpleNamespace(total_vector_count=len(store)),
        )


@pytest.fixture
def fake(monkeypatch):
    pc = FakePinecone()
    embeddings = MagicMock()
    embeddings.embed_documents.side_effect = lambda texts: [[0.1] * 768 for _ in texts]
    monkeypatch.setattr(seed_service, "Pinecone", lambda api_key: pc)
    monkeypatch.setattr(seed_service, "get_embeddings", lambda: embeddings)
    monkeypatch.setattr(seed_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(config, "PINECONE_API_KEY", "test")
    monkeypatch.setattr(config, "AUTO_SEED", True)
    pc.embeddings = embeddings
    return pc


def _vectors(pc):
    return pc.indexes[config.PINECONE_INDEX_NAME]["vectors"]


def test_missing_index_is_created_and_filled(fake):
    seed_service.auto_seed()
    assert fake.indexes[config.PINECONE_INDEX_NAME]["dimension"] == 768
    assert len(_vectors(fake)) > 0
    assert seed_service.seeding_status()["state"] == "done"


def test_empty_index_is_filled(fake):
    fake.create_index(config.PINECONE_INDEX_NAME, 768)
    seed_service.auto_seed()
    assert len(_vectors(fake)) > 0


def test_filled_index_is_left_alone(fake):
    seed_service.auto_seed()
    fake.embeddings.embed_documents.reset_mock()
    seed_service.auto_seed()
    fake.embeddings.embed_documents.assert_not_called()
    assert seed_service.seeding_status()["state"] == "done"


def test_seeding_twice_adds_no_duplicates(fake):
    first = seed_service.seed_index()
    seed_service.seed_index()
    assert len(_vectors(fake)) == first


def test_wrong_dimension_is_recreated(fake):
    fake.create_index(config.PINECONE_INDEX_NAME, 3072)
    seed_service.auto_seed()
    assert fake.deleted == [config.PINECONE_INDEX_NAME]
    assert fake.indexes[config.PINECONE_INDEX_NAME]["dimension"] == 768
    assert len(_vectors(fake)) > 0


def test_failure_is_recorded_not_raised(fake):
    fake.embeddings.embed_documents.side_effect = RuntimeError("secret detail")
    seed_service.auto_seed()
    status = seed_service.seeding_status()
    assert status["state"] == "failed"
    assert "secret detail" not in status["detail"]
    assert fake.embeddings.embed_documents.call_count == 3


def test_auto_seed_can_be_turned_off(fake, monkeypatch):
    monkeypatch.setattr(config, "AUTO_SEED", False)
    seed_service.auto_seed()
    assert fake.indexes == {}
    assert seed_service.seeding_status()["state"] == "disabled"


def test_missing_key_skips_seeding(fake, monkeypatch):
    monkeypatch.setattr(config, "PINECONE_API_KEY", "")
    seed_service.auto_seed()
    assert seed_service.seeding_status()["state"] == "skipped"
    assert "PINECONE_API_KEY" in seed_service.seeding_status()["detail"]
