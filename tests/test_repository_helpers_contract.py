
from pymongo.errors import OperationFailure

from shared_layer.repositories import (
    ensure_indexes_if_enabled,
    paginated_query,
    safe_create_index,
)


class FakeCursor(list):
    def __init__(self, rows):
        super().__init__(rows)
        self.sort_args = None

    def sort(self, sort):
        self.sort_args = sort
        return self

    def skip(self, count):
        return FakeCursor(self[count:])

    def limit(self, count):
        return FakeCursor(self[:count])


class FakeCollection:
    def __init__(self, rows=None, fail_code=None):
        self.rows = list(rows or [])
        self.fail_code = fail_code
        self.index_calls = []
        self.find_calls = []

    def create_index(self, keys, **kwargs):
        self.index_calls.append((keys, kwargs))
        if self.fail_code is not None:
            raise OperationFailure("index conflict", code=self.fail_code)

    def find(self, query, projection=None):
        self.find_calls.append((query, projection))
        return FakeCursor(self.rows)

    def count_documents(self, query):
        return len(self.rows)


class FakeMongo:
    def __init__(self, *, auto_create_indexes):
        self.auto_create_indexes = auto_create_indexes
        self.ensure_calls = []

    def ensure_collection_exists(self, collection_name, indexes):
        self.ensure_calls.append((collection_name, indexes))


def test_safe_create_index_ignores_existing_index_conflicts():
    collection = FakeCollection(fail_code=85)

    safe_create_index(collection, [("business_id", 1)], unique=True)

    assert collection.index_calls == [([("business_id", 1)], {"unique": True})]


def test_safe_create_index_reraises_unexpected_operation_failure():
    collection = FakeCollection(fail_code=2)

    try:
        safe_create_index(collection, [("business_id", 1)])
    except OperationFailure as exc:
        assert exc.code == 2
    else:
        raise AssertionError("Expected OperationFailure")


def test_ensure_indexes_if_enabled_uses_adapter_flag_by_default():
    disabled = FakeMongo(auto_create_indexes=False)
    enabled = FakeMongo(auto_create_indexes=True)
    indexes = [{"keys": [("business_id", 1)]}]

    ensure_indexes_if_enabled(disabled, "items", indexes)
    ensure_indexes_if_enabled(enabled, "items", indexes)

    assert disabled.ensure_calls == []
    assert enabled.ensure_calls == [("items", indexes)]


def test_ensure_indexes_if_enabled_allows_explicit_gate_override():
    mongo = FakeMongo(auto_create_indexes=True)

    ensure_indexes_if_enabled(mongo, "items", [], enabled=False)

    assert mongo.ensure_calls == []


def test_paginated_query_returns_items_and_total():
    collection = FakeCollection(
        rows=[
            {"_id": "a"},
            {"_id": "b"},
            {"_id": "c"},
        ]
    )

    items, total = paginated_query(
        collection,
        {"business_id": "biz"},
        page=2,
        page_size=1,
        sort=[("created_at", -1)],
        projection={"_id": 1},
    )

    assert items == [{"_id": "b"}]
    assert total == 3
    assert collection.find_calls == [({"business_id": "biz"}, {"_id": 1})]
