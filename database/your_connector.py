import logging
import os
from typing import Any, Dict, List, Optional
import psycopg2
from psycopg2.extras import DictCursor
from psycopg2.extensions import connection as PgConnection
from urllib.parse import urlparse

from .base_connector import BaseDatabaseConnector

logger = logging.getLogger(__name__)


class DatabaseConnector(BaseDatabaseConnector):
    """
    CockroachDB Database Connector
    
    Uses the connection string from environment variables
    """
    
    def __init__(self):
        """
        Initialize CockroachDB connection using connection string from .env
        """
        super().__init__()
        
        # Get connection string from environment
        self.connection_string = os.getenv('COCKROACHDB_CONNECTION_STRING')
        
        if not self.connection_string:
            raise ValueError("COCKROACHDB_CONNECTION_STRING environment variable must be set")
        
        # Parse connection string for logging (don't log password)
        parsed = urlparse(self.connection_string)
        safe_conn_str = (
            f"postgresql://{parsed.username}:***@{parsed.hostname}:{parsed.port}{parsed.path}"
            f"?{parsed.query}" if parsed.query else ""
        )
        logger.info(f"Connecting to CockroachDB at: {safe_conn_str}")
        
        # Initialize connection
        self.connection: Optional[PgConnection] = None
        self.connect()
        
        logger.info("CockroachDB connector initialized")
    
    def connect(self):
        """Establish a new database connection using the connection string"""
        try:
            self.connection = psycopg2.connect(self.connection_string)
            # Set some reasonable timeouts
            self.connection.set_session(autocommit=False)
            logger.info("Successfully connected to CockroachDB")
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to CockroachDB: {e}")
            raise
    
    def get_provider_name(self) -> str:
        """Return the database provider name"""
        return "CockroachDB"
    
    def test_connection(self) -> bool:
        """
        Test database connectivity
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        try:
            if not self.connection or self.connection.closed:
                self.connect()
                
            with self.connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                if result and result[0] == 1:
                    logger.info("✅ CockroachDB connection test passed")
                    return True
                
            logger.error("❌ CockroachDB connection test failed")
            return False
            
        except Exception as e:
            logger.error(f"❌ CockroachDB connection test failed: {str(e)}")
            return False
    
    def execute_query(self, query: str, params=None) -> List[Dict]:
        """Execute SQL query with automatic transaction recovery"""
        try:
            if not self.connection or self.connection.closed:
                self.connect()

            with self.connection.cursor(cursor_factory=DictCursor) as cursor:
                try:
                    cursor.execute(query, params)
                    if cursor.description:  # If it's a SELECT query
                        return [dict(row) for row in cursor.fetchall()]
                    self.connection.commit()  # Explicit commit for write operations
                    return []
                except Exception as e:
                    self.connection.rollback()  # Explicit rollback on failure
                    logger.error(f"Query failed: {str(e)}")
                    raise
        except Exception as e:
            logger.error(f"Connection error: {str(e)}")
            raise
    
    def execute_in_transaction(self, operations: List) -> Any:
        """Execute multiple operations in a transaction with proper error handling"""
        if not self.connection or self.connection.closed:
            self.connect()

        result = None
        try:
            with self.connection:
                with self.connection.cursor() as cursor:
                    for op in operations:
                        query = op[0] if isinstance(op, tuple) else op
                        params = op[1] if isinstance(op, tuple) and len(op) > 1 else None
                        cursor.execute(query, params)
                        if cursor.description and cursor.rowcount > 0:
                            result = cursor.fetchone()
            return result
        except Exception as e:
            logger.error(f"Transaction failed: {str(e)}")
            if not self.connection.closed:
                self.connection.rollback()
            raise
    
    def close(self):
        """Close the database connection"""
        if self.connection and not self.connection.closed:
            self.connection.close()
            logger.info("Closed CockroachDB connection")
    
    def __del__(self):
        """Destructor to ensure connection is closed"""
        self.close()
    

    def close_connection(self):
        """Close the database connection"""
        if self.connection and not self.connection.closed:
            self.connection.close()
            logger.info("Closed database connection")