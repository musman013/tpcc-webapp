"""
Analytics Service for TPC-C Web Application

This service contains all the business logic for dashboard metrics and data retrieval.
Participants don't need to modify this - it uses the database connector interface.
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Service for analytics and dashboard metrics"""

    def __init__(self, db_connector):
        self.db = db_connector

    def get_dashboard_metrics(self) -> Dict[str, Any]:
        """
        Get key metrics for the dashboard.

        This uses a single optimized query for performance.
        All business logic is pre-implemented.
        """
        try:
            # Single optimized query for all dashboard metrics
            query = """
            WITH dashboard_metrics AS (
                SELECT 
                    (SELECT COUNT(*) FROM warehouse) as total_warehouses,
                    (SELECT COUNT(*) FROM customer) as total_customers,
                    (SELECT COUNT(*) FROM orders) as total_orders,
                    (SELECT COUNT(*) FROM item) as total_items,
                    (SELECT COUNT(*) FROM new_order) as new_orders,
                    (SELECT COUNT(*) FROM stock WHERE s_quantity < 10) as low_stock_items,
                    (SELECT COUNT(*) FROM orders 
                     WHERE o_entry_d >= CURRENT_TIMESTAMP - INTERVAL '24 hours') as orders_last_24h,
                    (SELECT COALESCE(AVG(ol_amount), 0.0) FROM order_line) as avg_order_value
            )
            SELECT * FROM dashboard_metrics
            """

            results = self.db.execute_query(query)

            if results:
                metrics = results[0]
                return {
                    "total_warehouses": metrics.get("total_warehouses", 0),
                    "total_customers": metrics.get("total_customers", 0),
                    "total_orders": metrics.get("total_orders", 0),
                    "total_items": metrics.get("total_items", 0),
                    "new_orders": metrics.get("new_orders", 0),
                    "low_stock_items": metrics.get("low_stock_items", 0),
                    "orders_last_24h": metrics.get("orders_last_24h", 0),
                    "avg_order_value": float(metrics.get("avg_order_value", 0.0)),
                }
            else:
                return self._get_empty_metrics()

        except Exception as e:
            logger.error(f"Dashboard metrics error: {str(e)}")
            return self._get_empty_metrics()

    def _get_empty_metrics(self) -> Dict[str, Any]:
        """Return empty metrics as fallback"""
        return {
            "total_warehouses": 0,
            "total_customers": 0,
            "total_orders": 0,
            "total_items": 0,
            "new_orders": 0,
            "low_stock_items": 0,
            "orders_last_24h": 0,
            "avg_order_value": 0.0,
        }

    def get_warehouses(self) -> List[Dict[str, Any]]:
        """Get list of warehouses for dropdown filters"""
        try:
            query = "SELECT w_id, w_name FROM warehouse ORDER BY w_id"
            return self.db.execute_query(query)
        except Exception as e:
            logger.error(f"Get warehouses error: {str(e)}")
            return []

    def get_districts(self, warehouse_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get list of districts, optionally filtered by warehouse"""
        try:
            if warehouse_id:
                query = "SELECT d_id, d_name, d_w_id FROM district WHERE d_w_id = %s ORDER BY d_id"
                params = (warehouse_id,)
            else:
                query = (
                    "SELECT d_id, d_name, d_w_id FROM district ORDER BY d_w_id, d_id"
                )
                params = None

            return self.db.execute_query(query, params)
        except Exception as e:
            logger.error(f"Get districts error: {str(e)}")
            return []

    def get_customers(
        self, warehouse_id: Optional[int] = None, district_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get list of customers, optionally filtered by warehouse and district"""
        try:
            conditions = []
            params = []

            if warehouse_id:
                conditions.append("c_w_id = %s")
                params.append(warehouse_id)

            if district_id:
                conditions.append("c_d_id = %s")
                params.append(district_id)

            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

            query = f"""
                SELECT c_id, c_first, c_middle, c_last, c_w_id, c_d_id
                FROM customer
                {where_clause}
                ORDER BY c_w_id, c_d_id, c_id
                LIMIT 100
            """

            return self.db.execute_query(query, tuple(params) if params else None)
        except Exception as e:
            logger.error(f"Get customers error: {str(e)}")
            return []

    def get_order_summary(self, warehouse_id: Optional[int] = None) -> Dict[str, Any]:
        """Get order summary statistics"""
        try:
            where_clause = "WHERE o_w_id = %s" if warehouse_id else ""
            params = (warehouse_id,) if warehouse_id else None

            query = f"""
                SELECT 
                    COUNT(*) as total_orders,
                    COUNT(CASE WHEN no.no_o_id IS NOT NULL THEN 1 END) as new_orders,
                    COUNT(CASE WHEN no.no_o_id IS NULL THEN 1 END) as delivered_orders,
                    AVG(ol_total.total_amount) as avg_order_value
                FROM orders o
                LEFT JOIN new_order no ON no.no_w_id = o.o_w_id AND no.no_d_id = o.o_d_id AND no.no_o_id = o.o_id
                LEFT JOIN (
                    SELECT ol_w_id, ol_d_id, ol_o_id, SUM(ol_amount) as total_amount
                    FROM order_line
                    GROUP BY ol_w_id, ol_d_id, ol_o_id
                ) ol_total ON ol_total.ol_w_id = o.o_w_id AND ol_total.ol_d_id = o.o_d_id AND ol_total.ol_o_id = o.o_id
                {where_clause}
            """

            results = self.db.execute_query(query, params)

            if results:
                result = results[0]
                return {
                    "total_orders": result.get("total_orders", 0),
                    "new_orders": result.get("new_orders", 0),
                    "delivered_orders": result.get("delivered_orders", 0),
                    "avg_order_value": float(result.get("avg_order_value", 0.0)),
                }
            else:
                return {
                    "total_orders": 0,
                    "new_orders": 0,
                    "delivered_orders": 0,
                    "avg_order_value": 0.0,
                }

        except Exception as e:
            logger.error(f"Get order summary error: {str(e)}")
            return {
                "total_orders": 0,
                "new_orders": 0,
                "delivered_orders": 0,
                "avg_order_value": 0.0,
            }

    def get_inventory_summary(
        self, warehouse_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Get inventory summary statistics"""
        try:
            where_clause = "WHERE s_w_id = %s" if warehouse_id else ""
            params = (warehouse_id,) if warehouse_id else None

            query = f"""
                SELECT 
                    COUNT(*) as total_items,
                    COUNT(CASE WHEN s_quantity < 10 THEN 1 END) as low_stock_items,
                    COUNT(CASE WHEN s_quantity = 0 THEN 1 END) as out_of_stock_items,
                    AVG(s_quantity) as avg_stock_level
                FROM stock s
                {where_clause}
            """

            results = self.db.execute_query(query, params)

            if results:
                result = results[0]
                return {
                    "total_items": result.get("total_items", 0),
                    "low_stock_items": result.get("low_stock_items", 0),
                    "out_of_stock_items": result.get("out_of_stock_items", 0),
                    "avg_stock_level": float(result.get("avg_stock_level", 0.0)),
                }
            else:
                return {
                    "total_items": 0,
                    "low_stock_items": 0,
                    "out_of_stock_items": 0,
                    "avg_stock_level": 0.0,
                }

        except Exception as e:
            logger.error(f"Get inventory summary error: {str(e)}")
            return {
                "total_items": 0,
                "low_stock_items": 0,
                "out_of_stock_items": 0,
                "avg_stock_level": 0.0,
            }

    def get_recent_activity(self, limit: int = 10) -> Dict[str, Any]:
        """Get recent activity across the system"""
        try:
            # Recent orders
            recent_orders_query = """
                SELECT 'order' as activity_type, o_id as id, o_entry_d as timestamp,
                       CONCAT('Order #', o_id, ' for Customer ', o_c_id) as description
                FROM orders
                ORDER BY o_entry_d DESC
                LIMIT %s
            """

            # Recent payments
            recent_payments_query = """
                SELECT 'payment' as activity_type, h_c_id as id, h_date as timestamp,
                       CONCAT('Payment $', h_amount, ' from Customer ', h_c_id) as description
                FROM history
                ORDER BY h_date DESC
                LIMIT %s
            """

            recent_orders = self.db.execute_query(recent_orders_query, (limit,))
            recent_payments = self.db.execute_query(recent_payments_query, (limit,))

            # Combine and sort by timestamp
            all_activity = recent_orders + recent_payments
            all_activity.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

            return {
                "recent_activity": all_activity[:limit],
                "recent_orders": recent_orders,
                "recent_payments": recent_payments,
            }

        except Exception as e:
            logger.error(f"Get recent activity error: {str(e)}")
            return {
                "recent_activity": [],
                "recent_orders": [],
                "recent_payments": [],
            }
