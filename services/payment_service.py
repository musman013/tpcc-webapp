"""
Payment Service for TPC-C Web Application

This service handles payment-related operations and TPC-C payment transactions.
All business logic is pre-implemented - uses the database connector interface.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class PaymentService:
    """Service for payment management and TPC-C payment transactions"""

    def __init__(self, db_connector):
        self.db = db_connector

    def get_payment_history(
        self,
        warehouse_id: Optional[int] = None,
        district_id: Optional[int] = None,
        customer_id: Optional[int] = None,
        limit: int = 50,
        page: int = 1,
    ) -> Dict[str, Any]:
        """Get payment history with filtering and pagination"""
        try:
            # Build WHERE conditions
            conditions = []
            params = []

            if warehouse_id:
                conditions.append("h.h_w_id = %s")
                params.append(warehouse_id)

            if district_id:
                conditions.append("h.h_d_id = %s")
                params.append(district_id)

            if customer_id:
                conditions.append("h.h_c_id = %s")
                params.append(customer_id)

            where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

            # Calculate offset for pagination
            offset = (page - 1) * limit

            # Main query with payment details
            query = f"""
                SELECT 
                    h.h_c_id,
                    h.h_c_d_id,
                    h.h_c_w_id,
                    h.h_d_id,
                    h.h_w_id,
                    h.h_date,
                    h.h_amount,
                    h.h_data,
                    c.c_first,
                    c.c_middle,
                    c.c_last,
                    c.c_phone,
                    w.w_name,
                    d.d_name
                FROM history h
                JOIN customer c ON c.c_w_id = h.h_c_w_id AND c.c_d_id = h.h_c_d_id AND c.c_id = h.h_c_id
                JOIN warehouse w ON w.w_id = h.h_w_id
                JOIN district d ON d.d_w_id = h.h_d_id AND d.d_id = h.h_d_id
                {where_clause}
                ORDER BY h.h_date DESC
                LIMIT %s OFFSET %s
            """

            # Add pagination parameters
            params.extend([limit, offset])

            payments = self.db.execute_query(query, tuple(params))

            # Get total count for pagination
            count_query = f"""
                SELECT COUNT(*) as total
                FROM history h
                {where_clause}
            """

            count_params = params[:-2]  # Remove limit and offset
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
                "payments": payments,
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
                },
            }

        except Exception as e:
            logger.error(f"Get payment history error: {str(e)}")
            return {
                "payments": [],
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

    def execute_payment(
        self,
        warehouse_id: int,
        district_id: int,
        customer_id: int,
        amount: float,
    ) -> Dict[str, Any]:
        """
        Execute TPC-C Payment Transaction

        This is a simplified version focusing on the database integration.
        In a real implementation, this would include full ACID transaction handling.
        """
        try:
            # Get customer information
            customer_query = """
                SELECT c_first, c_middle, c_last, c_balance, c_ytd_payment, c_payment_cnt
                FROM customer
                WHERE c_w_id = %s AND c_d_id = %s AND c_id = %s
            """

            customer_result = self.db.execute_query(
                customer_query, (warehouse_id, district_id, customer_id)
            )

            if not customer_result:
                return {
                    "success": False,
                    "message": f"Customer {customer_id} not found",
                }

            customer = customer_result[0]

            # Update customer balance and payment info
            new_balance = float(customer["c_balance"]) - amount
            new_ytd_payment = float(customer["c_ytd_payment"]) + amount
            new_payment_cnt = int(customer["c_payment_cnt"]) + 1

            customer_update = """
                UPDATE customer
                SET c_balance = %s, c_ytd_payment = %s, c_payment_cnt = %s
                WHERE c_w_id = %s AND c_d_id = %s AND c_id = %s
            """

            self.db.execute_query(
                customer_update,
                (
                    new_balance,
                    new_ytd_payment,
                    new_payment_cnt,
                    warehouse_id,
                    district_id,
                    customer_id,
                ),
            )

            # Update warehouse YTD
            warehouse_update = """
                UPDATE warehouse
                SET w_ytd = w_ytd + %s
                WHERE w_id = %s
            """

            self.db.execute_query(warehouse_update, (amount, warehouse_id))

            # Update district YTD
            district_update = """
                UPDATE district
                SET d_ytd = d_ytd + %s
                WHERE d_w_id = %s AND d_id = %s
            """

            self.db.execute_query(district_update, (amount, warehouse_id, district_id))

            # Create history record
            history_data = f"Payment of ${amount:.2f} from Customer {customer_id}"

            history_insert = """
                INSERT INTO history (h_c_id, h_c_d_id, h_c_w_id, h_d_id, h_w_id, h_date, h_amount, h_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """

            self.db.execute_query(
                history_insert,
                (
                    customer_id,
                    district_id,
                    warehouse_id,
                    district_id,
                    warehouse_id,
                    datetime.now(),
                    amount,
                    history_data,
                ),
            )

            return {
                "success": True,
                "customer_id": customer_id,
                "warehouse_id": warehouse_id,
                "district_id": district_id,
                "amount": amount,
                "previous_balance": float(customer["c_balance"]),
                "new_balance": new_balance,
                "customer_name": f"{customer['c_first']} {customer['c_middle']} {customer['c_last']}",
                "message": f"Payment of ${amount:.2f} processed successfully",
            }

        except Exception as e:
            logger.error(f"Payment transaction error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to process payment",
            }

    def get_customer_balance(
        self, warehouse_id: int, district_id: int, customer_id: int
    ) -> Dict[str, Any]:
        """Get customer balance and payment information"""
        try:
            query = """
                SELECT 
                    c_first, c_middle, c_last, c_balance, c_ytd_payment, c_payment_cnt,
                    c_credit_lim, c_discount, c_phone
                FROM customer
                WHERE c_w_id = %s AND c_d_id = %s AND c_id = %s
            """

            result = self.db.execute_query(
                query, (warehouse_id, district_id, customer_id)
            )

            if not result:
                return {
                    "success": False,
                    "message": f"Customer {customer_id} not found",
                }

            customer = result[0]

            return {
                "success": True,
                "customer": customer,
                "customer_name": f"{customer['c_first']} {customer['c_middle']} {customer['c_last']}",
                "balance": float(customer["c_balance"]),
                "ytd_payment": float(customer["c_ytd_payment"]),
                "payment_count": int(customer["c_payment_cnt"]),
            }

        except Exception as e:
            logger.error(f"Get customer balance error: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to get customer balance",
            }

    def get_payment_summary(self, warehouse_id: Optional[int] = None) -> Dict[str, Any]:
        """Get payment summary statistics"""
        try:
            where_clause = "WHERE h_w_id = %s" if warehouse_id else ""
            params = (warehouse_id,) if warehouse_id else None

            query = f"""
                SELECT 
                    COUNT(*) as total_payments,
                    SUM(h_amount) as total_amount,
                    AVG(h_amount) as avg_amount,
                    MIN(h_amount) as min_amount,
                    MAX(h_amount) as max_amount,
                    COUNT(CASE WHEN h_date >= CURRENT_TIMESTAMP - INTERVAL '24 hours' THEN 1 END) as payments_last_24h,
                    SUM(CASE WHEN h_date >= CURRENT_TIMESTAMP - INTERVAL '24 hours' THEN h_amount ELSE 0 END) as amount_last_24h
                FROM history h
                {where_clause}
            """

            result = self.db.execute_query(query, params)

            if result:
                summary = result[0]
                return {
                    "total_payments": summary.get("total_payments", 0),
                    "total_amount": float(summary.get("total_amount", 0.0)),
                    "avg_amount": float(summary.get("avg_amount", 0.0)),
                    "min_amount": float(summary.get("min_amount", 0.0)),
                    "max_amount": float(summary.get("max_amount", 0.0)),
                    "payments_last_24h": summary.get("payments_last_24h", 0),
                    "amount_last_24h": float(summary.get("amount_last_24h", 0.0)),
                }
            else:
                return {
                    "total_payments": 0,
                    "total_amount": 0.0,
                    "avg_amount": 0.0,
                    "min_amount": 0.0,
                    "max_amount": 0.0,
                    "payments_last_24h": 0,
                    "amount_last_24h": 0.0,
                }

        except Exception as e:
            logger.error(f"Get payment summary error: {str(e)}")
            return {
                "total_payments": 0,
                "total_amount": 0.0,
                "avg_amount": 0.0,
                "min_amount": 0.0,
                "max_amount": 0.0,
                "payments_last_24h": 0,
                "amount_last_24h": 0.0,
            }

    def get_recent_payments(
        self, limit: int = 10, warehouse_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get recent payments"""
        try:
            where_clause = "WHERE h.h_w_id = %s" if warehouse_id else ""
            params = [warehouse_id] if warehouse_id else []

            query = f"""
                SELECT 
                    h.h_c_id,
                    h.h_date,
                    h.h_amount,
                    h.h_data,
                    c.c_first,
                    c.c_middle,
                    c.c_last
                FROM history h
                JOIN customer c ON c.c_w_id = h.h_c_w_id AND c.c_d_id = h.h_c_d_id AND c.c_id = h.h_c_id
                {where_clause}
                ORDER BY h.h_date DESC
                LIMIT %s
            """

            params.append(limit)

            return self.db.execute_query(query, tuple(params))

        except Exception as e:
            logger.error(f"Get recent payments error: {str(e)}")
            return []

    def get_top_customers_by_payments(
        self, limit: int = 10, warehouse_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get customers with highest payment amounts"""
        try:
            where_clause = "WHERE c.c_w_id = %s" if warehouse_id else ""
            params = [warehouse_id] if warehouse_id else []

            query = f"""
                SELECT 
                    c.c_id,
                    c.c_w_id,
                    c.c_d_id,
                    c.c_first,
                    c.c_middle,
                    c.c_last,
                    c.c_ytd_payment,
                    c.c_payment_cnt,
                    c.c_balance
                FROM customer c
                {where_clause}
                ORDER BY c.c_ytd_payment DESC
                LIMIT %s
            """

            params.append(limit)

            return self.db.execute_query(query, tuple(params))

        except Exception as e:
            logger.error(f"Get top customers by payments error: {str(e)}")
            return []
