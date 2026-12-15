import sqlite3
from datetime import datetime
from typing import Optional

from database import get_connection


class SupplierService:
    @staticmethod
    def add_supplier(name: str, email: str = "", phone: str = "") -> tuple[bool, str]:
        clean_name = name.strip()
        if not clean_name:
            return False, "Supplier name cannot be empty."
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO suppliers (name, email, phone) VALUES (?, ?, ?)",
                    (clean_name, email.strip(), phone.strip()),
                )
            return True, f"Supplier '{clean_name}' added."
        except sqlite3.IntegrityError:
            return False, f"Supplier '{clean_name}' already exists."

    @staticmethod
    def list_suppliers() -> list[sqlite3.Row]:
        with get_connection() as conn:
            return conn.execute(
                "SELECT id, name, email, phone FROM suppliers ORDER BY name ASC"
            ).fetchall()


class InventoryService:
    @staticmethod
    def add_product(
        sku: str,
        name: str,
        category: str,
        cost_price: float,
        selling_price: float,
        quantity: int,
        reorder_level: int,
        supplier_id: Optional[int],
        username: str,
    ) -> tuple[bool, str]:
        clean_sku = sku.strip().upper()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with get_connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO products (
                        sku, name, category, cost_price, selling_price,
                        quantity, reorder_level, supplier_id, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_sku,
                        name.strip(),
                        category.strip(),
                        round(cost_price, 2),
                        round(selling_price, 2),
                        quantity,
                        reorder_level,
                        supplier_id,
                        now,
                    ),
                )
                product_id = cursor.lastrowid
                if quantity > 0:
                    conn.execute(
                        """
                        INSERT INTO transactions (
                            product_id, tx_type, quantity_change, unit_price,
                            performed_by, note, created_at
                        )
                        VALUES (?, 'RESTOCK', ?, ?, ?, 'Initial stock', ?)
                        """,
                        (product_id, quantity, round(cost_price, 2), username, now),
                    )
            return True, f"Product '{name.strip()}' ({clean_sku}) added successfully."
        except sqlite3.IntegrityError as exc:
            if "FOREIGN KEY" in str(exc):
                return False, "Invalid supplier ID."
            return False, f"SKU '{clean_sku}' already exists."

    @staticmethod
    def get_product_by_sku(sku: str) -> Optional[sqlite3.Row]:
        with get_connection() as conn:
            return conn.execute(
                """
                SELECT p.*, COALESCE(s.name, 'Unassigned') AS supplier_name
                FROM products p
                LEFT JOIN suppliers s ON p.supplier_id = s.id
                WHERE p.sku = ?
                """,
                (sku.strip().upper(),),
            ).fetchone()

    @staticmethod
    def list_products(
        search_term: str = "",
        category: str = "",
        low_stock_only: bool = False,
    ) -> list[sqlite3.Row]:
        query = """
            SELECT p.*, COALESCE(s.name, 'Unassigned') AS supplier_name
            FROM products p
            LEFT JOIN suppliers s ON p.supplier_id = s.id
            WHERE 1=1
        """
        params: list = []

        if search_term.strip():
            like = f"%{search_term.strip()}%"
            query += " AND (p.sku LIKE ? OR p.name LIKE ? OR p.category LIKE ?)"
            params.extend([like, like, like])

        if category.strip():
            query += " AND LOWER(p.category) = LOWER(?)"
            params.append(category.strip())

        if low_stock_only:
            query += " AND p.quantity <= p.reorder_level"

        query += " ORDER BY p.name ASC"

        with get_connection() as conn:
            return conn.execute(query, params).fetchall()

    @staticmethod
    def update_product(
        sku: str,
        name: Optional[str] = None,
        category: Optional[str] = None,
        cost_price: Optional[float] = None,
        selling_price: Optional[float] = None,
        reorder_level: Optional[int] = None,
        supplier_id: Optional[int] = None,
        update_supplier: bool = False,
    ) -> tuple[bool, str]:
        product = InventoryService.get_product_by_sku(sku)
        if not product:
            return False, f"SKU '{sku.upper()}' not found."

        new_name = name.strip() if name else product["name"]
        new_cat = category.strip() if category else product["category"]
        new_cost = round(cost_price, 2) if cost_price is not None else product["cost_price"]
        new_sell = round(selling_price, 2) if selling_price is not None else product["selling_price"]
        new_reorder = reorder_level if reorder_level is not None else product["reorder_level"]
        new_supplier = supplier_id if update_supplier else product["supplier_id"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with get_connection() as conn:
                conn.execute(
                    """
                    UPDATE products
                    SET name = ?, category = ?, cost_price = ?, selling_price = ?,
                        reorder_level = ?, supplier_id = ?, updated_at = ?
                    WHERE sku = ?
                    """,
                    (
                        new_name,
                        new_cat,
                        new_cost,
                        new_sell,
                        new_reorder,
                        new_supplier,
                        now,
                        sku.strip().upper(),
                    ),
                )
            return True, f"Updated '{sku.upper()}' successfully."
        except sqlite3.IntegrityError:
            return False, "Update failed: invalid supplier ID."

    @staticmethod
    def delete_product(sku: str) -> tuple[bool, str]:
        clean_sku = sku.strip().upper()
        with get_connection() as conn:
            cursor = conn.execute("DELETE FROM products WHERE sku = ?", (clean_sku,))
            if cursor.rowcount == 0:
                return False, f"SKU '{clean_sku}' not found."
        return True, f"Deleted product '{clean_sku}' and its transaction history."

    @staticmethod
    def record_transaction(
        sku: str,
        tx_type: str,
        quantity: int,
        username: str,
        note: str = "",
    ) -> tuple[bool, str]:
        """Atomically update stock and write an audit log entry."""
        clean_sku = sku.strip().upper()
        if tx_type not in ("RESTOCK", "SALE", "ADJUSTMENT"):
            return False, "Invalid transaction type."

        with get_connection() as conn:
            product = conn.execute(
                "SELECT id, name, quantity, cost_price, selling_price FROM products WHERE sku = ?",
                (clean_sku,),
            ).fetchone()

            if not product:
                return False, f"SKU '{clean_sku}' not found."

            if tx_type == "SALE":
                if quantity <= 0:
                    return False, "Sale quantity must be greater than zero."
                if product["quantity"] < quantity:
                    return (
                        False,
                        f"Insufficient stock. Available: {product['quantity']}, requested: {quantity}.",
                    )
                delta = -quantity
                unit_price = product["selling_price"]
            elif tx_type == "RESTOCK":
                if quantity <= 0:
                    return False, "Restock quantity must be greater than zero."
                delta = quantity
                unit_price = product["cost_price"]
            else:  # ADJUSTMENT (can be positive or negative)
                if quantity == 0:
                    return False, "Adjustment delta cannot be zero."
                if product["quantity"] + quantity < 0:
                    return False, "Adjustment would result in negative stock."
                delta = quantity
                unit_price = product["cost_price"]

            new_qty = product["quantity"] + delta
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            conn.execute(
                "UPDATE products SET quantity = ?, updated_at = ? WHERE id = ?",
                (new_qty, now, product["id"]),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    product_id, tx_type, quantity_change, unit_price,
                    performed_by, note, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product["id"],
                    tx_type,
                    delta,
                    unit_price,
                    username,
                    note.strip(),
                    now,
                ),
            )

        return (
            True,
            f"{tx_type} recorded for '{product['name']}' ({clean_sku}). New stock: {new_qty}.",
        )

    @staticmethod
    def get_transaction_history(limit: int = 30, sku: str = "") -> list[sqlite3.Row]:
        query = """
            SELECT t.id, p.sku, p.name AS product_name, t.tx_type,
                   t.quantity_change, t.unit_price, t.performed_by, t.note, t.created_at
            FROM transactions t
            JOIN products p ON t.product_id = p.id
        """
        params: list = []
        if sku.strip():
            query += " WHERE p.sku = ?"
            params.append(sku.strip().upper())

        query += " ORDER BY t.id DESC LIMIT ?"
        params.append(limit)

        with get_connection() as conn:
            return conn.execute(query, params).fetchall()

    @staticmethod
    def get_analytics() -> dict:
        with get_connection() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_skus,
                    COALESCE(SUM(quantity), 0) AS total_units,
                    COALESCE(SUM(quantity * cost_price), 0.0) AS total_cost,
                    COALESCE(SUM(quantity * selling_price), 0.0) AS total_retail,
                    SUM(CASE WHEN quantity <= reorder_level THEN 1 ELSE 0 END) AS low_stock_count,
                    SUM(CASE WHEN quantity = 0 THEN 1 ELSE 0 END) AS out_of_stock_count
                FROM products
                """
            ).fetchone()

            sales = conn.execute(
                """
                SELECT
                    COALESCE(SUM(ABS(quantity_change)), 0) AS units_sold,
                    COALESCE(SUM(ABS(quantity_change) * unit_price), 0.0) AS total_revenue
                FROM transactions
                WHERE tx_type = 'SALE'
                """
            ).fetchone()

            top_sellers = conn.execute(
                """
                SELECT
                    p.sku,
                    p.name,
                    SUM(ABS(t.quantity_change)) AS units_sold,
                    SUM(ABS(t.quantity_change) * t.unit_price) AS revenue
                FROM transactions t
                JOIN products p ON t.product_id = p.id
                WHERE t.tx_type = 'SALE'
                GROUP BY p.id
                ORDER BY units_sold DESC
                LIMIT 5
                """
            ).fetchall()

        total_cost = summary["total_cost"]
        total_retail = summary["total_retail"]

        return {
            "total_skus": summary["total_skus"],
            "total_units": summary["total_units"],
            "total_cost": total_cost,
            "total_retail": total_retail,
            "projected_profit": total_retail - total_cost,
            "low_stock_count": summary["low_stock_count"] or 0,
            "out_of_stock_count": summary["out_of_stock_count"] or 0,
            "units_sold": sales["units_sold"],
            "total_revenue": sales["total_revenue"],
            "top_sellers": top_sellers,
        }