"""
Database package for TPC-C Web Application

This package contains the database connector interface and implementation.
Participants need to implement the connector for their assigned database provider.
"""

from .base_connector import (
    BaseDatabaseConnector,
    ConnectionError,
    DatabaseError,
    QueryError,
)
from .your_connector import DatabaseConnector

__all__ = [
    "BaseDatabaseConnector",
    "DatabaseConnector",
    "DatabaseError",
    "ConnectionError",
    "QueryError",
]
