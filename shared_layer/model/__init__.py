# shared_layer/model/__init__.py
"""
Shared models for OmInsights services.

Available:
- MongoModel: Base model with MongoDB serialization (to_mongo_dict / from_mongo_dict)
"""

from shared_layer.model.mongo_mixin import MongoModel

__all__ = ["MongoModel"]
