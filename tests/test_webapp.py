"""
Simple test script for TPC-C webapp functionality
Tests basic connectivity and ACID compliance
"""

import logging
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.your_connector import DatabaseConnector

from tests.acid_tests import ACIDTests

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_database_connection():
    """Test basic database connectivity"""
    logger.info("🔌 Testing database connection...")

    try:
        db_connector = DatabaseConnector()

        # Test connection
        if db_connector.test_connection():
            logger.info(
                f"✅ Successfully connected to {db_connector.get_provider_name()}"
            )
            return True
        else:
            logger.error("❌ Database connection test failed")
            return False

    except Exception as e:
        logger.error(f"❌ Database connection error: {str(e)}")
        return False


def test_basic_queries():
    """Test basic database queries"""
    logger.info("📊 Testing basic database queries...")

    try:
        db_connector = DatabaseConnector()

        # Test basic queries on TPC-C tables
        test_queries = [
            ("Warehouse count", "SELECT COUNT(*) as count FROM warehouse"),
            ("Customer count", "SELECT COUNT(*) as count FROM customer LIMIT 1"),
            ("Item count", "SELECT COUNT(*) as count FROM item LIMIT 1"),
        ]

        results = {}
        for test_name, query in test_queries:
            try:
                result = db_connector.execute_query(query)
                count = result[0]["count"] if result else 0
                results[test_name] = count
                logger.info(f"✅ {test_name}: {count}")
            except Exception as e:
                logger.error(f"❌ {test_name} failed: {str(e)}")
                results[test_name] = f"Error: {str(e)}"

        return results

    except Exception as e:
        logger.error(f"❌ Basic queries test error: {str(e)}")
        return {}


def test_acid_compliance():
    """Test ACID compliance"""
    logger.info("🧪 Testing ACID compliance...")

    try:
        db_connector = DatabaseConnector()
        acid_tests = ACIDTests(db_connector)

        # Run all ACID tests
        results = acid_tests.run_all_tests()

        # Log summary
        summary = results.get("summary", {})
        passed = summary.get("passed_tests", 0)
        total = summary.get("total_tests", 0)
        success_rate = summary.get("success_rate", 0)

        logger.info(f"✅ ACID Tests: {passed}/{total} passed ({success_rate:.1f}%)")

        return results

    except Exception as e:
        logger.error(f"❌ ACID compliance test error: {str(e)}")
        return {"error": str(e)}


def main():
    """Run all tests"""
    logger.info("🚀 Starting TPC-C webapp tests...")

    test_results = {"connection": False, "basic_queries": {}, "acid_compliance": {}}

    # Test 1: Database Connection
    test_results["connection"] = test_database_connection()

    if not test_results["connection"]:
        logger.error("❌ Cannot proceed with tests - database connection failed")
        return test_results

    # Test 2: Basic Queries
    test_results["basic_queries"] = test_basic_queries()

    # Test 3: ACID Compliance
    test_results["acid_compliance"] = test_acid_compliance()

    # Summary
    logger.info("📋 Test Summary:")
    logger.info(
        f"  Connection: {'✅ PASS' if test_results['connection'] else '❌ FAIL'}"
    )
    logger.info(
        f"  Basic Queries: {'✅ PASS' if test_results['basic_queries'] else '❌ FAIL'}"
    )

    acid_summary = test_results["acid_compliance"].get("summary", {})
    if acid_summary:
        passed = acid_summary.get("passed_tests", 0)
        total = acid_summary.get("total_tests", 0)
        logger.info(
            f"  ACID Tests: {'✅ PASS' if passed == total else '⚠️ PARTIAL'} ({passed}/{total})"
        )
    else:
        logger.info("  ACID Tests: ❌ FAIL")

    logger.info("🏁 Tests completed!")
    return test_results


if __name__ == "__main__":
    main()
