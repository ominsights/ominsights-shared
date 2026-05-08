from typing import ClassVar, Optional

from shared_layer.model import MongoModel


class UserDocument(MongoModel):
    _mongo_id_field: ClassVar[Optional[str]] = "user_id"

    user_id: str
    email: str


class AuditDocument(MongoModel):
    _mongo_id_field: ClassVar[Optional[str]] = None

    event_id: str


def test_mongo_model_writes_custom_id_to_mongo_id_without_removing_source_field():
    user = UserDocument(user_id="user-1", email="user@example.com")

    mongo_doc = user.to_mongo_dict()

    assert mongo_doc["_id"] == "user-1"
    assert mongo_doc["user_id"] == "user-1"
    assert mongo_doc["email"] == "user@example.com"


def test_mongo_model_reads_mongo_id_into_custom_field_without_mutating_input():
    raw = {"_id": "user-2", "email": "two@example.com"}

    user = UserDocument.from_mongo_dict(raw)

    assert user == UserDocument(user_id="user-2", email="two@example.com")
    assert raw == {"_id": "user-2", "email": "two@example.com"}


def test_mongo_model_removes_mongo_id_when_no_custom_id_field_is_configured():
    audit = AuditDocument.from_mongo_dict({"_id": "mongo-only", "event_id": "event-1"})

    assert audit == AuditDocument(event_id="event-1")
    assert audit.to_mongo_dict() == {"event_id": "event-1"}
