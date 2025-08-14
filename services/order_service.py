"""
Order Service for TPC-C Web Application

This service handles order-related operations and TPC-C transactions.
All business logic is pre-implemented - uses the database connector interface.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class OrderService:
    """Service for order management and TPC-C order transactions"""

    def __init__(self, db_connector):
        self.db = db_connector

    def get_orders(
        self,
        warehouse_id: Optional[int] = None,
        district_id: Optional[int] = None,
        customer_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 50,
        page: int = 1,
    ) -> Dict[str, Any]:
        """Get orders with filtering and pagination"""
        try:
            # Build WHERE conditions
            conditions = []
            params = []

            if warehouse_id:
                conditions.append("o.o_w_id = %s")
                params.append(warehouse_id)

            if district_id:
                conditions.append("o.o_d_id = %s")
                params.append(district_id)

            if customer_id:
                conditions.append("o.o_c_id = %s")
                params.append(customer_id)

            if status == "new":
                conditions.append("no.no_o_id IS NOT NULL")
            elif status == "delivered":
                conditions.append("no.no_o_id IS NULL")

            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

            # Calculate offset for pagination
            offset = (page - 1) * limit

            # Main query with order details
            query = f"""
                SELECT 
                    o.o_id,
                    o.o_w_id,
                    o.o_d_id,
                    o.o_c_id,
                    o.o_entry_d,
                    o.o_carrier_id,
                    o.o_ol_cnt,
                    o.o_all_local,
                    c.c_first,
                    c.c_middle,
                    c.c_last,
                    CASE WHEN no.no_o_id IS NOT NULL THEN 'New' ELSE 'Delivered' END as status,
                    COALESCE(ol_total.total_amount, 0.0) as total_amount
                FROM orders o
                JOIN customer c ON c.c_w_id = o.o_w_id AND c.c_d_id = o.o_d_id AND c.c_id = o.o_c_id
                LEFT JOIN new_order no ON no.no_w_id = o.o_w_id AND no.no_d_id = o.o_d_id AND no.no_o_id = o.o_id
                LEFT JOIN (
                    SELECT ol_w_id, ol_d_id, ol_o_id, SUM(ol_amount) as total_amount
                    FROM order_line
                    GROUP BY ol_w_id, ol_d_id, ol_o_id
                ) ol_total ON ol_total.ol_w_id = o.o_w_id AND ol_total.ol_d_id = o.o_d_id AND ol_total.ol_o_id = o.o_id
                {where_clause}
                ORDER BY o.o_entry_d DESC
                LIMIT %s OFFSET %s
            """

            # Add pagination parameters
            params.extend([limit, offset])

            orders = self.db.execute_query(query, tuple(params))

            # Get total count for pagination
            count_query = f"""
                SELECT COUNT(*) as total
                FROM orders o
                LEFT JOIN new_order no ON no.no_w_id = o.o_w_id AND no.no_d_id = o.o_d_id AND no.no_o_id = o.o_id
                {where_clause}
            """
            count_params = params[:-2]  # Remove limit and offset
            count_result = self.db.execute_query(count_query, tuple(count_params) if count_params else self.db.execute_query(count_query))
            total_count = count_result[0]['total'] if count_result and count_result[0] else 0
            
            # count_result = self.db.execute_query(
            #     count_query, tuple(count_params) if count_params else None
            # )
            # total_count = count_result[0]["total"] if count_result else 0

            # Calculate pagination info
            total_pages = (total_count + limit - 1) // limit
            has_next = page < total_pages
            has_prev = page > 1
            
            # Calculate start and end items
            start_item = (page - 1) * limit + 1
            end_item = min(page * limit, total_count)

            return {
                "orders": orders,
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
                    "district_id": district_id,
                    "customer_id": customer_id,
                    "status": status,
                },
            }

        except Exception as e:
            logger.error(f"Get orders error: {str(e)}")
            return {
                "orders": [],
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

    def get_order_details(
        self, warehouse_id: int, district_id: int, order_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific order"""
        try:
            # Get order header
            order_query = """
                SELECT 
                    o.*,
                    c.c_first,
                    c.c_middle,
                    c.c_last,
                    c.c_phone,
                    CASE WHEN no.no_o_id IS NOT NULL THEN 'New' ELSE 'Delivered' END as status
                FROM orders o
                JOIN customer c ON c.c_w_id = o.o_w_id AND c.c_d_id = o.o_d_id AND c.c_id = o.o_c_id
                LEFT JOIN new_order no ON no.no_w_id = o.o_w_id AND no.no_d_id = o.o_d_id AND no.no_o_id = o.o_id
                WHERE o.o_w_id = %s AND o.o_d_id = %s AND o.o_id = %s
            """

            order_result = self.db.execute_query(
                order_query, (warehouse_id, district_id, order_id)
            )

            if not order_result:
                return None

            order = order_result[0]

            # Get order lines
            lines_query = """
                SELECT 
                    ol.*,
                    i.i_name,
                    i.i_price
                FROM order_line ol
                JOIN item i ON i.i_id = ol.ol_i_id
                WHERE ol.ol_w_id = %s AND ol.ol_d_id = %s AND ol.ol_o_id = %s
                ORDER BY ol.ol_number
            """

            order_lines = self.db.execute_query(
                lines_query, (warehouse_id, district_id, order_id)
            )

            order["order_lines"] = order_lines
            order["total_amount"] = sum(
                float(line.get("ol_amount", 0)) for line in order_lines
            )

            return order

        except Exception as e:
            logger.error(f"Get order details error: {str(e)}")
            return None

    def execute_new_order(
        self,
        warehouse_id: int,
        district_id: int,
        customer_id: int,
        items: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Execute TPC-C New Order Transaction

        This is a simplified version focusing on the database integration.
        In a real implementation, this would include full ACID transaction handling.
        """
        try:
            # Get next order ID (simplified - in production would use proper sequence/auto-increment)
            next_order_query = """
                SELECT COALESCE(MAX(o_id), 0) + 1 as next_order_id
                FROM orders
                WHERE o_w_id = %s AND o_d_id = %s
            """

            next_order_result = self.db.execute_query(
                next_order_query, (warehouse_id, district_id)
            )
            order_id = next_order_result[0]["next_order_id"] if next_order_result else 1

            # Create order header
            order_insert = """
                INSERT INTO orders (o_id, o_w_id, o_d_id, o_c_id, o_entry_d, o_carrier_id, o_ol_cnt, o_all_local)
                VALUES (%s, %s, %s, %s, %s, NULL, %s, 1)
            """

            self.db.execute_query(
                order_insert,
                (
                    order_id,
                    warehouse_id,
                    district_id,
                    customer_id,
                    datetime.now(),
                    len(items),
                ),
            )

            # Create new order entry
            new_order_insert = """
                INSERT INTO new_order (no_o_id, no_d_id, no_w_id)
                VALUES (%s, %s, %s)
            """

            self.db.execute_query(
                new_order_insert, (order_id, district_id, warehouse_id)
            )

            # Create order lines
            total_amount = 0.0
            for i, item in enumerate(items, 1):
                item_id = item["item_id"]
                quantity = item["quantity"]
                supply_warehouse_id = item.get("supply_warehouse_id", warehouse_id)

                # Get item price (simplified)
                item_query = "SELECT i_price FROM item WHERE i_id = %s"
                item_result = self.db.execute_query(item_query, (item_id,))

                if not item_result:
                    raise Exception(f"Item {item_id} not found")

                item_price = float(item_result[0]["i_price"])
                line_amount = item_price * quantity
                total_amount += line_amount

                # Insert order line
                order_line_insert = """
                    INSERT INTO order_line (ol_o_id, ol_d_id, ol_w_id, ol_number, ol_i_id, ol_supply_w_id, 
                                          ol_delivery_d, ol_quantity, ol_amount, ol_dist_info)
                    VALUES (%s, %s, %s, %s, %s, %s, NULL, %s, %s, 'DIST_INFO')
                """

                self.db.execute_query(
                    order_line_insert,
                    (
                        order_id,
                        district_id,
                        warehouse_id,
                        i,
                        item_id,
                        supply_warehouse_id,
                        quantity,
                        line_amount,
                    ),
                )

            return {
                "success": True,
                "order_id": order_id,
                "warehouse_id": warehouse_id,
                "district_id": district_id,
                "customer_id": customer_id,
                "total_amount": total_amount,
                "item_count": len(items),
                "message": f"Order {order_id} created successfully",
            }

        except Exception as e:
            logger.error(f"New order transaction error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to create new order",
            }

    def get_order_status(
        self, warehouse_id: int, district_id: int, customer_id: int
    ) -> Dict[str, Any]:
        """Get order status for a customer (TPC-C Order Status Transaction)"""
        try:
            # Get customer's most recent order
            order_query = """
                SELECT o.*, 
                       CASE WHEN no.no_o_id IS NOT NULL THEN 'New' ELSE 'Delivered' END as status
                FROM orders o
                LEFT JOIN new_order no ON no.no_w_id = o.o_w_id AND no.no_d_id = o.o_d_id AND no.no_o_id = o.o_id
                WHERE o.o_w_id = %s AND o.o_d_id = %s AND o.o_c_id = %s
                ORDER BY o.o_id DESC
                LIMIT 1
            """

            order_result = self.db.execute_query(
                order_query, (warehouse_id, district_id, customer_id)
            )

            if not order_result:
                return {
                    "success": False,
                    "message": "No orders found for customer",
                }

            order = order_result[0]

            # Get order lines for this order
            lines_query = """
                SELECT ol.*, i.i_name
                FROM order_line ol
                JOIN item i ON i.i_id = ol.ol_i_id
                WHERE ol.ol_w_id = %s AND ol.ol_d_id = %s AND ol.ol_o_id = %s
                ORDER BY ol.ol_number
            """

            order_lines = self.db.execute_query(
                lines_query, (warehouse_id, district_id, order["o_id"])
            )

            return {
                "success": True,
                "order": order,
                "order_lines": order_lines,
                "total_amount": sum(
                    float(line.get("ol_amount", 0)) for line in order_lines
                ),
            }

        except Exception as e:
            logger.error(f"Order status error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to get order status",
            }
