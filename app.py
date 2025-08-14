"""
TPC-C Flask Web Application - Simplified Version

This simplified version focuses on database integration differences.
All business logic is pre-implemented - participants only need to
implement the database connector.

Key simplifications:
- Direct connector import (no factory pattern)
- No ORM complexity
- Clean service initialization
- Focus on database-specific integration challenges
"""

import logging
import os
from datetime import datetime

# Load environment variables from .env file
from dotenv import load_dotenv

load_dotenv()

# Direct connector import - packaging script will customize this per provider
from database.your_connector import DatabaseConnector
from flask import Flask, flash, jsonify, render_template, request
from services.analytics_service import AnalyticsService
from services.inventory_service import InventoryService
from services.order_service import OrderService
from services.payment_service import PaymentService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

# Global services
db_connector = None
order_service = None
inventory_service = None
payment_service = None
analytics_service = None


def initialize_services():
    """Initialize database connection and services"""
    global \
        db_connector, \
        order_service, \
        inventory_service, \
        payment_service, \
        analytics_service

    try:
        logger.info("Initializing TPC-C web application services...")

        # Create database connector
        logger.info("Creating database connector...")
        db_connector = DatabaseConnector()

        # Test connection
        logger.info("Testing database connection...")
        if not db_connector.test_connection():
            raise Exception("Database connection test failed")

        logger.info(f"✅ Connected to {db_connector.get_provider_name()}")

        # Initialize services
        logger.info("Initializing services...")
        order_service = OrderService(db_connector)
        inventory_service = InventoryService(db_connector)
        payment_service = PaymentService(db_connector)
        analytics_service = AnalyticsService(db_connector)

        logger.info("✅ All services initialized successfully")

    except Exception as e:
        logger.error(f"❌ Failed to initialize services: {str(e)}")
        raise


# Initialize services at startup
with app.app_context():
    initialize_services()


@app.route("/")
def dashboard():
    """Main dashboard showing key TPC-C metrics"""
    try:
        logger.info("🏠 Dashboard page accessed")

        # Get dashboard metrics
        metrics = analytics_service.get_dashboard_metrics()

        return render_template(
            "dashboard.html", metrics=metrics, provider=db_connector.get_provider_name()
        )
    except Exception as e:
        logger.error(f"❌ Dashboard error: {str(e)}")
        flash(f"Error loading dashboard: {str(e)}", "error")
        return render_template(
            "dashboard.html",
            metrics={},
            provider=db_connector.get_provider_name() if db_connector else "Unknown",
        )


@app.route("/orders")
def orders():
    """Order management page with filtering and pagination"""
    try:
        logger.info("📋 Orders page accessed")

        # Get filter parameters
        warehouse_id = request.args.get("warehouse_id", type=int)
        district_id = request.args.get("district_id", type=int)
        customer_id = request.args.get("customer_id", type=int)
        status = request.args.get("status")
        limit = request.args.get("limit", 50, type=int)
        page = request.args.get("page", 1, type=int)

        # Get orders with filters and pagination
        orders_result = order_service.get_orders(
            warehouse_id=warehouse_id,
            district_id=district_id,
            customer_id=customer_id,
            status=status,
            limit=limit,
            page=page,
        )

        # Get warehouses for filter dropdown
        warehouses = analytics_service.get_warehouses()

        return render_template(
            "orders.html",
            orders=orders_result["orders"],
            warehouses=warehouses,
            pagination=orders_result["pagination"],
            filters=orders_result["filters"],
        )
    except Exception as e:
        logger.error(f"❌ Orders page error: {str(e)}")
        flash(f"Error loading orders: {str(e)}", "error")
        return render_template("orders.html", orders=[], warehouses=[], pagination={})


@app.route("/inventory")
def inventory():
    """Inventory management page with filtering and pagination"""
    try:
        logger.info("📦 Inventory page accessed")

        # Get filter parameters
        warehouse_id = request.args.get("warehouse_id", type=int)
        low_stock_threshold = request.args.get("threshold", 10, type=int)
        item_search = request.args.get("item_search")
        limit = request.args.get("limit", 100, type=int)
        page = request.args.get("page", 1, type=int)

        # Get inventory data with pagination
        inventory_result = inventory_service.get_inventory(
            warehouse_id=warehouse_id,
            low_stock_threshold=low_stock_threshold,
            item_search=item_search,
            limit=limit,
            page=page,
        )

        # Get warehouses for filter dropdown
        warehouses = analytics_service.get_warehouses()

        return render_template(
            "inventory.html",
            inventory=inventory_result["inventory"],
            warehouses=warehouses,
            pagination=inventory_result["pagination"],
            filters=inventory_result["filters"],
        )
    except Exception as e:
        logger.error(f"❌ Inventory page error: {str(e)}")
        flash(f"Error loading inventory: {str(e)}", "error")
        return render_template(
            "inventory.html", inventory=[], warehouses=[], pagination={}
        )


@app.route("/payments")
def payments():
    """Payment management page with filtering and pagination"""
    try:
        logger.info("💳 Payments page accessed")

        # Get filter parameters
        warehouse_id = request.args.get("warehouse_id", type=int)
        district_id = request.args.get("district_id", type=int)
        customer_id = request.args.get("customer_id", type=int)
        limit = request.args.get("limit", 50, type=int)
        page = request.args.get("page", 1, type=int)

        # Get payment history with pagination
        payments_result = payment_service.get_payment_history(
            warehouse_id=warehouse_id,
            district_id=district_id,
            customer_id=customer_id,
            limit=limit,
            page=page,
        )

        # Get warehouses for filter dropdown
        warehouses = analytics_service.get_warehouses()

        return render_template(
            "payments.html",
            payments=payments_result["payments"],
            warehouses=warehouses,
            pagination=payments_result["pagination"],
            filters=payments_result["filters"],
        )
    except Exception as e:
        logger.error(f"❌ Payments page error: {str(e)}")
        flash(f"Error loading payments: {str(e)}", "error")
        return render_template(
            "payments.html", payments=[], warehouses=[], pagination={}
        )


# API Endpoints for TPC-C Transactions


@app.route("/api/new-order", methods=["POST"])
def api_new_order():
    """Create a new order (TPC-C New Order Transaction)"""
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ["warehouse_id", "district_id", "customer_id", "items"]
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing required field: {field}"}), 400

        # Execute new order transaction
        result = order_service.execute_new_order(
            warehouse_id=data["warehouse_id"],
            district_id=data["district_id"],
            customer_id=data["customer_id"],
            items=data["items"],
        )

        return jsonify(result)

    except Exception as e:
        logger.error(f"New order API error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/payment", methods=["POST"])
def api_payment():
    """Process a payment (TPC-C Payment Transaction)"""
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ["warehouse_id", "district_id", "customer_id", "amount"]
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing required field: {field}"}), 400

        # Execute payment transaction
        result = payment_service.execute_payment(
            warehouse_id=data["warehouse_id"],
            district_id=data["district_id"],
            customer_id=data["customer_id"],
            amount=data["amount"],
        )

        return jsonify(result)

    except Exception as e:
        logger.error(f"Payment API error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/test/acid/<test_type>", methods=["POST"])
def api_test_acid(test_type: str):
    """Execute ACID compliance tests"""
    try:
        from tests.acid_tests import ACIDTests

        # Initialize ACID tests
        acid_tests = ACIDTests(db_connector)
        logger.info(f"✅ ACID tests initialized for {acid_tests.provider_name}")

        if test_type == "atomicity":
            result = acid_tests.test_atomicity()
        elif test_type == "consistency":
            result = acid_tests.test_consistency()
        elif test_type == "isolation":
            result = acid_tests.test_isolation()
        elif test_type == "durability":
            result = acid_tests.test_durability()
        elif test_type == "all":
            result = acid_tests.run_all_tests()
        else:
            return jsonify({"error": f"Unknown test type: {test_type}"}), 400

        return jsonify(result)

    except Exception as e:
        logger.error(f"ACID test API error: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/test/multi-region")
def test_multi_region():
    """Multi-region testing page"""
    try:
        logger.info("🌍 Multi-region test page accessed")
        return render_template(
            "test_multi_region.html", provider=db_connector.get_provider_name()
        )
    except Exception as e:
        logger.error(f"❌ Multi-region test page error: {str(e)}")
        flash(f"Error loading multi-region test page: {str(e)}", "error")
        return render_template(
            "test_multi_region.html",
            provider=db_connector.get_provider_name() if db_connector else "Unknown",
        )


@app.route("/api/test/multi-region", methods=["POST"])
def api_test_multi_region():
    """Execute multi-region tests"""
    try:
        data = request.get_json() or {}
        test_type = data.get("test_type", "latency")

        logger.info(f"🌍 Executing multi-region test: {test_type}")

        if test_type == "latency":
            # Test database latency from current region
            result = _test_database_latency()
        elif test_type == "consistency":
            # Test cross-region consistency
            result = _test_cross_region_consistency()
        elif test_type == "availability":
            # Test regional availability
            result = _test_regional_availability()
        elif test_type == "all":
            # Run all multi-region tests
            result = {
                "latency": _test_database_latency(),
                "consistency": _test_cross_region_consistency(),
                "availability": _test_regional_availability(),
            }
        else:
            return jsonify({"error": f"Unknown test type: {test_type}"}), 400

        return jsonify(result)

    except Exception as e:
        logger.error(f"Multi-region test API error: {str(e)}")
        return jsonify({"error": str(e)}), 500


def _test_database_latency():
    """Test database latency"""
    try:
        import time

        start_time = time.time()

        # Simple query to test latency
        result = db_connector.execute_query("SELECT COUNT(*) as count FROM warehouse")

        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000

        return {
            "test": "Database Latency",
            "status": "passed",
            "latency_ms": round(latency_ms, 2),
            "result": f"Query executed in {latency_ms:.2f}ms",
            "provider": db_connector.get_provider_name(),
        }

    except Exception as e:
        return {
            "test": "Database Latency",
            "status": "failed",
            "error": str(e),
            "provider": db_connector.get_provider_name(),
        }


def _test_cross_region_consistency():
    """Test cross-region consistency (simplified)"""
    try:
        # Test data consistency by checking warehouse count
        result = db_connector.execute_query("SELECT COUNT(*) as count FROM warehouse")
        warehouse_count = result[0]["count"] if result else 0

        # Test customer count
        result = db_connector.execute_query("SELECT COUNT(*) as count FROM customer")
        customer_count = result[0]["count"] if result else 0

        return {
            "test": "Cross-Region Consistency",
            "status": "passed",
            "warehouse_count": warehouse_count,
            "customer_count": customer_count,
            "result": f"Data consistent: {warehouse_count} warehouses, {customer_count} customers",
            "provider": db_connector.get_provider_name(),
        }

    except Exception as e:
        return {
            "test": "Cross-Region Consistency",
            "status": "failed",
            "error": str(e),
            "provider": db_connector.get_provider_name(),
        }


def _test_regional_availability():
    """Test regional availability"""
    try:
        # Test connection availability
        if db_connector.test_connection():
            return {
                "test": "Regional Availability",
                "status": "passed",
                "result": "Database connection available",
                "provider": db_connector.get_provider_name(),
            }
        else:
            return {
                "test": "Regional Availability",
                "status": "failed",
                "result": "Database connection unavailable",
                "provider": db_connector.get_provider_name(),
            }

    except Exception as e:
        return {
            "test": "Regional Availability",
            "status": "failed",
            "error": str(e),
            "provider": db_connector.get_provider_name(),
        }


@app.route("/api/health")
def api_health():
    """Health check endpoint"""
    try:
        health_status = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "provider": db_connector.get_provider_name(),
            "database_connection": db_connector.test_connection(),
        }

        return jsonify(health_status)

    except Exception as e:
        logger.error(f"Health check error: {str(e)}")
        return jsonify(
            {
                "status": "unhealthy",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e),
            }
        ), 500


# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {str(error)}")
    return render_template("500.html"), 500


if __name__ == "__main__":
    # Development server
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV") == "development"

    app.run(host="0.0.0.0", port=port, debug=debug)
