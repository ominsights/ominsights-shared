"""Compatibility import path for the MongoClient factory.

New code should import from `shared_layer.mongodb.client_factory`.
"""

from shared_layer.mongodb.client_factory import create_mongo_client

__all__ = ["create_mongo_client"]
