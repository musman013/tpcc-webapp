"""
Base Database Connector Interface for TPC-C Web Application

This defines the minimal interface that participants need to implement
to connect their assigned database provider to the TPC-C web application.

FOCUS: Only implement the parts that are DIFFERENT between database providers:
- Connection setup and authentication
- Parameter binding syntax
- Connection management

All business logic is already implemented in the service layer.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple


class BaseDatabaseConnector(ABC):
    """
    Base class for database connectors.

    Participants need to implement these 4 methods to connect their database
    to the TPC-C web application. Focus on the database-specific parts:
    - Authentication and connection setup
    - Parameter binding and query execution
    - Connection lifecycle management
    """

    @abstractmethod
    def __init__(self, **kwargs):
        """
        Initialize database connection.

        This is where you handle:
        - Reading connection parameters from environment variables
        - Setting up authentication (IAM, service accounts, certificates, etc.)
        - Establishing the database connection
        - Configuring connection pools if needed

        Each database provider has different requirements:
        - Aurora DSQL: AWS IAM authentication, cluster endpoints
        - Google Spanner: Service account keys, project/instance/database IDs
        - NeonDB: PostgreSQL connection strings, SSL configuration
        - CockroachDB: Certificate-based auth, cluster topology
        """
        pass

    @abstractmethod
    def test_connection(self) -> bool:
        """
        Test if the database connection is working.

        Returns:
            bool: True if connection is successful, False otherwise

        This should:
        - Execute a simple query (like SELECT 1)
        - Handle provider-specific connection verification
        - Return True/False based on success
        """
        pass

    @abstractmethod
    def execute_query(
        self, sql: str, params: Optional[Tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a SQL query with parameters.

        This is the core method that handles database-specific differences:
        - Parameter binding syntax (%s vs ? vs named parameters)
        - Result set handling and conversion to dictionaries
        - Error handling and exception translation

        Args:
            sql (str): SQL query string with parameter placeholders
            params (Optional[Tuple]): Query parameters

        Returns:
            List[Dict[str, Any]]: Query results as list of dictionaries

        Example:
            results = connector.execute_query(
                "SELECT * FROM warehouse WHERE w_id = %s",
                (warehouse_id,)
            )
        """
        pass

    @abstractmethod
    def close_connection(self):
        """
        Clean up database connection.

        This should:
        - Close database connections properly
        - Clean up connection pools
        - Handle provider-specific cleanup requirements
        """
        pass

    def get_provider_name(self) -> str:
        """
        Get the name of the database provider.

        Returns:
            str: Human-readable provider name
        """
        return self.__class__.__name__.replace("Connector", "")


class DatabaseError(Exception):
    """Base exception for database-related errors"""

    pass


class ConnectionError(DatabaseError):
    """Exception raised when database connection fails"""

    pass


class QueryError(DatabaseError):
    """Exception raised when query execution fails"""

    pass
