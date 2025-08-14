"""
Inventory Service for TPC-C Web Application

This service handles inventory-related operations and stock management.
All business logic is pre-implemented - uses the database connector interface.
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class InventoryService:
    """Service for inventory management and stock operations"""

    def __init__(self, db_connector):
        self.db = db_connector

    def get_inventory(
        self,
        warehouse_id: Optional[int] = None,
        low_stock_threshold: int = 10,
        item_search: Optional[str] = None,
        limit: int = 100,
        page: int = 1,
    ) -> Dict[str, Any]:
        """Get inventory with filtering and pagination"""
        try:
            # Build WHERE conditions
            conditions = []
            params = []

            if warehouse_id:
                conditions.append("s.s_w_id = %s")
                params.append(warehouse_id)

            if item_search:
                conditions.append("(i.i_name ILIKE %s OR CAST(i.i_id AS TEXT) LIKE %s)")
                search_pattern = f"%{item_search}%"
                params.extend([search_pattern, search_pattern])

            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

            # Calculate offset for pagination
            offset = (page - 1) * limit

            # Main query with inventory details
            query = f"""
                SELECT 
                    s.s_i_id,
                    s.s_w_id,
                    s.s_quantity,
                    s.s_ytd,
                    s.s_order_cnt,
                    s.s_remote_cnt,
                    i.i_name,
                    i.i_price,
                    i.i_data,
                    w.w_name,
                    CASE 
                        WHEN s.s_quantity = 0 THEN 'Out of Stock'
                        WHEN s.s_quantity < %s THEN 'Low Stock'
                        ELSE 'In Stock'
                    END as stock_status
                FROM stock s
                JOIN item i ON i.i_id = s.s_i_id
                JOIN warehouse w ON w.w_id = s.s_w_id
                {where_clause}
                ORDER BY s.s_quantity ASC, i.i_name ASC
                LIMIT %s OFFSET %s
            """

            # Add threshold and pagination parameters
            params.extend([low_stock_threshold, limit, offset])

            inventory = self.db.execute_query(query, tuple(params))

            # Get total count for pagination
            count_query = f"""
                SELECT COUNT(*) as total
                FROM stock s
                JOIN item i ON i.i_id = s.s_i_id
                {where_clause}
            """

            count_params = params[:-3]  # Remove threshold, limit and offset
            count_result = self.db.execute_query(
                count_query, tuple(count_params) if count_params else None
            )
            total_count = count_result[0]["total"] if count_result else 0

            # Calculate pagination info
            total_pages = (total_count + limit - 1) // limit
            has_next = page < total_pages
            has_prev = page > 1
            
            # Calculate start and end items
            start_item = (page - 1) * limit + 1
            end_item = min(page * limit, total_count)

            return {
                "inventory": inventory,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total_count": total_count,
                    "total_pages": total_pages,
                    "has_next": has_next,
                    "has_prev": has_prev,
                    "start_item": start_item,
                    "end_item": end_item,
                },
                "filters": {
                    "warehouse_id": warehouse_id,
                    "low_stock_threshold": low_stock_threshold,
                    "item_search": item_search,
                },
            }

        except Exception as e:
            logger.error(f"Get inventory error: {str(e)}")
            return {
                "inventory": [],
                "pagination": {
                    "page": 1,
                    "limit": limit,
                    "total_count": 0,
                    "total_pages": 0,
                    "has_next": False,
                    "has_prev": False,
                    "start_item": 0,
                    "end_item": 0,
                },
                "filters": {},
            }

    def get_stock_level(
        self, warehouse_id: int, district_id: int, threshold: int = 20
    ) -> Dict[str, Any]:
        """Get stock level for TPC-C Stock Level Transaction"""
        try:
            # Get the last 20 orders for the district
            stock_level_query = """
                SELECT COUNT(DISTINCT s.s_i_id) as low_stock_count
                FROM stock s
                WHERE s.s_w_id = %s
                AND s.s_quantity < %s
                AND s.s_i_id IN (
                    SELECT DISTINCT ol.ol_i_id
                    FROM order_line ol
                    WHERE ol.ol_w_id = %s
                    AND ol.ol_d_id = %s
                    AND ol.ol_o_id >= (
                        SELECT COALESCE(MAX(o_id), 0) - 19
                        FROM orders
                        WHERE o_w_id = %s AND o_d_id = %s
                    )
                )
            """

            result = self.db.execute_query(
                stock_level_query,
                (
                    warehouse_id,
                    threshold,
                    warehouse_id,
                    district_id,
                    warehouse_id,
                    district_id,
                ),
            )

            low_stock_count = result[0]["low_stock_count"] if result else 0

            return {
                "success": True,
                "warehouse_id": warehouse_id,
                "district_id": district_id,
                "threshold": threshold,
                "low_stock_count": low_stock_count,
                "message": f"Found {low_stock_count} items below threshold {threshold}",
            }

        except Exception as e:
            logger.error(f"Stock level error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to get stock level",
            }

    def get_item_details(
        self, item_id: int, warehouse_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Get detailed information about an item and its stock levels"""
        try:
            # Get item information
            item_query = "SELECT * FROM item WHERE i_id = %s"
            item_result = self.db.execute_query(item_query, (item_id,))

            if not item_result:
                return {
                    "success": False,
                    "message": f"Item {item_id} not found",
                }

            item = item_result[0]

            # Get stock information
            if warehouse_id:
                stock_query = """
                    SELECT s.*, w.w_name
                    FROM stock s
                    JOIN warehouse w ON w.w_id = s.s_w_id
                    WHERE s.s_i_id = %s AND s.s_w_id = %s
                """
                stock_params = (item_id, warehouse_id)
            else:
                stock_query = """
                    SELECT s.*, w.w_name
                    FROM stock s
                    JOIN warehouse w ON w.w_id = s.s_w_id
                    WHERE s.s_i_id = %s
                    ORDER BY s.s_w_id
                """
                stock_params = (item_id,)

            stock_levels = self.db.execute_query(stock_query, stock_params)

            # Calculate total stock across all warehouses
            total_quantity = sum(
                int(stock.get("s_quantity", 0)) for stock in stock_levels
            )
            total_ytd = sum(float(stock.get("s_ytd", 0)) for stock in stock_levels)

            return {
                "success": True,
                "item": item,
                "stock_levels": stock_levels,
                "summary": {
                    "total_quantity": total_quantity,
                    "total_ytd": total_ytd,
                    "warehouse_count": len(stock_levels),
                },
            }

        except Exception as e:
            logger.error(f"Get item details error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to get item details",
            }

    def get_low_stock_items(
        self, warehouse_id: Optional[int] = None, threshold: int = 10
    ) -> List[Dict[str, Any]]:
        """Get items with low stock levels"""
        try:
            where_clause = "WHERE s.s_quantity < %s"
            params = [threshold]

            if warehouse_id:
                where_clause += " AND s.s_w_id = %s"
                params.append(warehouse_id)

            query = f"""
                SELECT 
                    s.s_i_id,
                    s.s_w_id,
                    s.s_quantity,
                    i.i_name,
                    i.i_price,
                    w.w_name
                FROM stock s
                JOIN item i ON i.i_id = s.s_i_id
                JOIN warehouse w ON w.w_id = s.s_w_id
                {where_clause}
                ORDER BY s.s_quantity ASC, i.i_name ASC
                LIMIT 100
            """

            return self.db.execute_query(query, tuple(params))

        except Exception as e:
            logger.error(f"Get low stock items error: {str(e)}")
            return []

    def get_inventory_summary(
        self, warehouse_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Get inventory summary statistics"""
        try:
            where_clause = "WHERE s.s_w_id = %s" if warehouse_id else ""
            params = (warehouse_id,) if warehouse_id else None

            query = f"""
                SELECT 
                    COUNT(*) as total_items,
                    COUNT(CASE WHEN s.s_quantity = 0 THEN 1 END) as out_of_stock,
                    COUNT(CASE WHEN s.s_quantity < 10 THEN 1 END) as low_stock,
                    COUNT(CASE WHEN s.s_quantity >= 10 THEN 1 END) as in_stock,
                    AVG(s.s_quantity) as avg_quantity,
                    SUM(s.s_quantity) as total_quantity,
                    SUM(s.s_ytd) as total_ytd
                FROM stock s
                {where_clause}
            """

            result = self.db.execute_query(query, params)

            if result:
                summary = result[0]
                return {
                    "total_items": summary.get("total_items", 0),
                    "out_of_stock": summary.get("out_of_stock", 0),
                    "low_stock": summary.get("low_stock", 0),
                    "in_stock": summary.get("in_stock", 0),
                    "avg_quantity": float(summary.get("avg_quantity", 0.0)),
                    "total_quantity": summary.get("total_quantity", 0),
                    "total_ytd": float(summary.get("total_ytd", 0.0)),
                }
            else:
                return {
                    "total_items": 0,
                    "out_of_stock": 0,
                    "low_stock": 0,
                    "in_stock": 0,
                    "avg_quantity": 0.0,
                    "total_quantity": 0,
                    "total_ytd": 0.0,
                }

        except Exception as e:
            logger.error(f"Get inventory summary error: {str(e)}")
            return {
                "total_items": 0,
                "out_of_stock": 0,
                "low_stock": 0,
                "in_stock": 0,
                "avg_quantity": 0.0,
                "total_quantity": 0,
                "total_ytd": 0.0,
            }

    def update_stock_quantity(
        self, item_id: int, warehouse_id: int, quantity_change: int
    ) -> Dict[str, Any]:
        """Update stock quantity (simplified version for demonstration)"""
        try:
            # Get current stock
            current_query = (
                "SELECT s_quantity FROM stock WHERE s_i_id = %s AND s_w_id = %s"
            )
            current_result = self.db.execute_query(
                current_query, (item_id, warehouse_id)
            )

            if not current_result:
                return {
                    "success": False,
                    "message": f"Stock record not found for item {item_id} in warehouse {warehouse_id}",
                }

            current_quantity = current_result[0]["s_quantity"]
            new_quantity = max(0, current_quantity + quantity_change)

            # Update stock
            update_query = """
                UPDATE stock 
                SET s_quantity = %s
                WHERE s_i_id = %s AND s_w_id = %s
            """

            self.db.execute_query(update_query, (new_quantity, item_id, warehouse_id))

            return {
                "success": True,
                "item_id": item_id,
                "warehouse_id": warehouse_id,
                "previous_quantity": current_quantity,
                "quantity_change": quantity_change,
                "new_quantity": new_quantity,
                "message": f"Stock updated for item {item_id}",
            }

        except Exception as e:
            logger.error(f"Update stock quantity error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to update stock quantity",
            }
