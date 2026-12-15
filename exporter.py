import csv
from datetime import datetime
from pathlib import Path

from services import InventoryService

EXPORT_DIR = Path(__file__).parent / "exports"


def _ensure_export_dir() -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    return EXPORT_DIR


def export_inventory_csv() -> Path:
    """Export all inventory items with valuation metrics to a CSV file."""
    out_dir = _ensure_export_dir()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = out_dir / f"inventory_report_{stamp}.csv"

    products = InventoryService.list_products()
    headers = [
        "SKU",
        "Name",
        "Category",
        "Supplier",
        "Cost Price",
        "Selling Price",
        "Quantity",
        "Reorder Level",
        "Stock Value (Cost)",
        "Stock Value (Retail)",
        "Status",
        "Last Updated",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for p in products:
            status = (
                "OUT OF STOCK"
                if p["quantity"] == 0
                else "LOW STOCK"
                if p["quantity"] <= p["reorder_level"]
                else "IN STOCK"
            )
            writer.writerow(
                [
                    p["sku"],
                    p["name"],
                    p["category"],
                    p["supplier_name"],
                    f"{p['cost_price']:.2f}",
                    f"{p['selling_price']:.2f}",
                    p["quantity"],
                    p["reorder_level"],
                    f"{p['quantity'] * p['cost_price']:.2f}",
                    f"{p['quantity'] * p['selling_price']:.2f}",
                    status,
                    p["updated_at"],
                ]
            )
    return filepath


def export_transactions_csv(limit: int = 10_000) -> Path:
    """Export stock movement audit logs to a CSV file."""
    out_dir = _ensure_export_dir()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = out_dir / f"transactions_log_{stamp}.csv"

    logs = InventoryService.get_transaction_history(limit=limit)
    headers = [
        "Tx ID",
        "SKU",
        "Product Name",
        "Type",
        "Qty Change",
        "Unit Price",
        "Total Value",
        "Performed By",
        "Note",
        "Timestamp",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        for t in logs:
            writer.writerow(
                [
                    t["id"],
                    t["sku"],
                    t["product_name"],
                    t["tx_type"],
                    t["quantity_change"],
                    f"{t['unit_price']:.2f}",
                    f"{abs(t['quantity_change']) * t['unit_price']:.2f}",
                    t["performed_by"],
                    t["note"],
                    t["created_at"],
                ]
            )
    return filepath