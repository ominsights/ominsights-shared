from types import SimpleNamespace

from shared_layer.adapters.mongodb_adapter import MongoDBAdapter


class FakeCursor(list):
    def limit(self, limit):
        return FakeCursor(self[:limit])


class FakeCollection:
    def __init__(self):
        self.documents = []
        self.last_find_one = None
        self.last_update = None
        self.deleted_queries = []
        self.created_indexes = []
        self.aggregate_pipeline = None

    def insert_one(self, document):
        self.documents.append(document)
        return SimpleNamespace(inserted_id=document.get("_id", "generated-id"))

    def find_one(self, query, projection=None):
        self.last_find_one = (query, projection)
        return self.documents[0] if self.documents else None

    def update_one(self, query, update, upsert=True):
        self.last_update = (query, update, upsert)
        return SimpleNamespace(matched_count=1, modified_count=1, upserted_id=None)

    def delete_one(self, query):
        self.deleted_queries.append(query)
        return SimpleNamespace(deleted_count=1)

    def bulk_write(self, operations, ordered=False):
        self.last_bulk_write = (operations, ordered)
        return SimpleNamespace(inserted_count=1, modified_count=2, deleted_count=3, upserted_ids={1: "new"})

    def find(self, query, projection=None):
        self.last_find = (query, projection)
        return FakeCursor(self.documents)

    def aggregate(self, pipeline):
        self.aggregate_pipeline = pipeline
        return [{"count": len(self.documents)}]

    def create_index(self, keys, unique=False):
        self.created_indexes.append((keys, unique))


class FakeDB:
    def __init__(self):
        self.collections = {}
        self.created_collections = []

    def __getitem__(self, name):
        self.collections.setdefault(name, FakeCollection())
        return self.collections[name]

    def list_collection_names(self):
        return list(self.collections)

    def create_collection(self, name):
        self.created_collections.append(name)
        self.collections.setdefault(name, FakeCollection())


def make_adapter() -> tuple[MongoDBAdapter, FakeDB]:
    adapter = object.__new__(MongoDBAdapter)
    adapter.db = FakeDB()
    adapter.auto_create_indexes = True
    return adapter, adapter.db


def test_mongodb_adapter_uses_shared_client_factory(monkeypatch):
    calls = []

    class FakeAdmin:
        def command(self, name):
            calls.append(("command", name))

    class FakeClient:
        admin = FakeAdmin()

        def __getitem__(self, db_name):
            calls.append(("db", db_name))
            return FakeDB()

    def fake_create_mongo_client(**kwargs):
        calls.append(("factory", kwargs))
        return FakeClient()

    monkeypatch.setattr("shared_layer.adapters.mongodb_adapter.create_mongo_client", fake_create_mongo_client)

    adapter = MongoDBAdapter(mongo_uri="mongodb://example", db_name="db-name")

    assert adapter.db is not None
    assert calls[0] == (
        "factory",
        {"uri": "mongodb://example", "tls": True, "min_pool_size": 5},
    )
    assert ("db", "db-name") in calls
    assert ("command", "ping") in calls


def test_mongodb_adapter_crud_contract_without_live_mongodb():
    adapter, db = make_adapter()
    collection = db["items"]

    assert adapter.insert_one("items", {"_id": "doc-1", "name": "alpha"}) == "doc-1"
    assert adapter.find_one("items", {"_id": "doc-1"}) == {"_id": "doc-1", "name": "alpha"}
    assert collection.last_find_one == ({"_id": "doc-1"}, None)

    assert adapter.update_one("items", {"_id": "doc-1"}, {"name": "beta"}, upsert=False) is True
    assert collection.last_update == ({"_id": "doc-1"}, {"$set": {"name": "beta"}}, False)

    assert adapter.delete_one("items", {"_id": "doc-1"}) is True
    assert collection.deleted_queries == [{"_id": "doc-1"}]


def test_mongodb_adapter_collection_query_and_batch_contracts():
    adapter, db = make_adapter()
    db["items"].documents.extend([{"_id": "a"}, {"_id": "b"}])

    adapter.ensure_collection_exists(
        "created",
        indexes=[{"keys": [("business_id", 1)], "unique": True}],
    )
    assert "created" in db.created_collections
    assert db["created"].created_indexes == [([("business_id", 1)], True)]

    assert adapter.find_many("items", {}, limit=1) == [{"_id": "a"}]
    assert adapter.aggregate("items", [{"$count": "total"}]) == [{"count": 2}]
    assert adapter.batch_write("items", ["operation"]) == {
        "inserted": 1,
        "modified": 2,
        "deleted": 3,
        "upserted": 1,
    }


def test_mongodb_adapter_summary_helpers_support_session_and_legacy_shapes():
    adapter, db = make_adapter()

    assert adapter.upsert_summary(
        "summaries",
        business_id="biz-1",
        data_type="general",
        summaries={"session_id": "sess-1", "user_id": "user-1", "summary": "hello"},
    )
    session_query, session_update, _ = db["summaries"].last_update
    assert session_query == {
        "business_id": "biz-1",
        "data_type": "general",
        "session_id": "sess-1",
        "user_id": "user-1",
    }
    assert session_update["$set"]["summary"] == "hello"

    assert adapter.upsert_summary(
        "summaries",
        business_id="biz-1",
        data_type="general",
        summaries={"summary": "legacy"},
    )
    legacy_query, legacy_update, _ = db["summaries"].last_update
    assert legacy_query == {"business_id": "biz-1", "data_type": "general"}
    assert legacy_update["$set"]["summaries"] == {"summary": "legacy"}
