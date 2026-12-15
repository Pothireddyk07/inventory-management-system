import getpass
from typing import Optional

from auth import authenticate, create_user, seed_default_admin
from database import init_db
from exporter import export_inventory_csv, export_transactions_csv
from services import InventoryService, SupplierService


def prompt_non_empty(label: str) -> str:
    while True:
        val = input(label).strip()
        if val:
            return val
        print("Value cannot be empty.")


def prompt_int(
    label: str,
    allow_negative: bool = False,
    allow_blank: bool = False,
) -> Optional[int]:
    while True:
        raw = input(label).strip()
        if allow_blank and raw == "":
            return None
        try:
            val = int(raw)
            if not allow_negative and val < 0:
                print("Value must be 0 or greater.")
                continue
            return val
        except ValueError:
            print("Enter a valid whole number.")


def prompt_float(label: str, allow_blank: bool = False) -> Optional[float]:
    while True:
        raw = input(label).strip()
        if allow_blank and raw == "":
            return None
        try:
            val = float(raw)
            if val < 0:
                print("Value must be 0 or greater.")
                continue
            return val
        except ValueError:
            print("Enter a valid number.")


def display_products(products) -> None:
    if not products:
        print("\nNo products found.")
        return

    line = "-" * 108
    print(f"\n{line}")
    print(
        f"{'SKU':<10} {'Name':<22} {'Category':<14} {'Cost':>8} "
        f"{'Sell':>8} {'Qty':>6} {'Min':>5} {'Supplier':<15} {'Status'}"
    )
    print(line)
    for p in products:
        status = (
            "OUT"
            if p["quantity"] == 0
            else "LOW"
            if p["quantity"] <= p["reorder_level"]
            else "OK"
        )
        print(
            f"{p['sku']:<10} {p['name'][:21]:<22} {p['category'][:13]:<14} "
            f"{p['cost_price']:>8.2f} {p['selling_price']:>8.2f} "
            f"{p['quantity']:>6} {p['reorder_level']:>5} "
            f"{p['supplier_name'][:14]:<15} {status}"
        )
    print(line)


def display_transactions(logs) -> None:
    if not logs:
        print("\nNo transactions found.")
        return

    line = "-" * 105
    print(f"\n{line}")
    print(
        f"{'ID':<5} {'SKU':<10} {'Product':<20} {'Type':<11} "
        f"{'Delta':>6} {'Price':>8} {'User':<10} {'Timestamp':<19} {'Note'}"
    )
    print(line)
    for t in logs:
        print(
            f"{t['id']:<5} {t['sku']:<10} {t['product_name'][:19]:<20} "
            f"{t['tx_type']:<11} {t['quantity_change']:>+6} {t['unit_price']:>8.2f} "
            f"{t['performed_by']:<10} {t['created_at']:<19} {t['note']}"
        )
    print(line)


def handle_add_product(user: dict) -> None:
    print("\n--- Add New Product ---")
    sku = prompt_non_empty("SKU (e.g., LAP001): ")
    name = prompt_non_empty("Product Name: ")
    category = prompt_non_empty("Category: ")
    cost = prompt_float("Cost Price: ")
    sell = prompt_float("Selling Price: ")
    qty = prompt_int("Initial Quantity: ")
    reorder = prompt_int("Reorder Alert Threshold: ")

    suppliers = SupplierService.list_suppliers()
    supplier_id = None
    if suppliers:
        print("\nAvailable Suppliers:")
        for s in suppliers:
            print(f"  [{s['id']}] {s['name']}")
        supplier_id = prompt_int("Supplier ID (leave blank for none): ", allow_blank=True)

    _, msg = InventoryService.add_product(
        sku, name, category, cost, sell, qty, reorder, supplier_id, user["username"]
    )
    print(msg)


def handle_update_product() -> None:
    print("\n--- Update Product ---")
    sku = prompt_non_empty("Enter SKU to update: ")
    existing = InventoryService.get_product_by_sku(sku)
    if not existing:
        print(f"SKU '{sku.upper()}' not found.")
        return

    print(
        f"Current -> Name: {existing['name']} | Category: {existing['category']} | "
        f"Cost: {existing['cost_price']:.2f} | Sell: {existing['selling_price']:.2f} | "
        f"Min: {existing['reorder_level']} | Supplier: {existing['supplier_name']}"
    )
    print("Press Enter to keep existing values.")

    name = input("New Name: ").strip() or None
    category = input("New Category: ").strip() or None
    cost = prompt_float("New Cost Price: ", allow_blank=True)
    sell = prompt_float("New Selling Price: ", allow_blank=True)
    reorder = prompt_int("New Reorder Level: ", allow_blank=True)

    update_supplier = False
    supplier_id = None
    change_sup = input("Change supplier? (y/N): ").strip().lower()
    if change_sup == "y":
        update_supplier = True
        for s in SupplierService.list_suppliers():
            print(f"  [{s['id']}] {s['name']}")
        supplier_id = prompt_int("New Supplier ID (blank to unassign): ", allow_blank=True)

    _, msg = InventoryService.update_product(
        sku, name, category, cost, sell, reorder, supplier_id, update_supplier
    )
    print(msg)


def handle_stock_movement(user: dict, tx_type: str) -> None:
    print(f"\n--- Record {tx_type} ---")
    sku = prompt_non_empty("Product SKU: ")
    allow_neg = tx_type == "ADJUSTMENT"
    label = "Quantity Change (+/-): " if allow_neg else "Quantity: "
    qty = prompt_int(label, allow_negative=allow_neg)
    note = input("Note (optional): ").strip()
    _, msg = InventoryService.record_transaction(sku, tx_type, qty, user["username"], note)
    print(msg)


def handle_suppliers() -> None:
    print("\n--- Suppliers ---")
    suppliers = SupplierService.list_suppliers()
    if suppliers:
        for s in suppliers:
            print(f"[{s['id']}] {s['name']} | Email: {s['email'] or '-'} | Phone: {s['phone'] or '-'}")
    else:
        print("No suppliers registered yet.")

    if input("\nAdd a new supplier? (y/N): ").strip().lower() == "y":
        name = prompt_non_empty("Supplier Name: ")
        email = input("Email (optional): ").strip()
        phone = input("Phone (optional): ").strip()
        _, msg = SupplierService.add_supplier(name, email, phone)
        print(msg)


def handle_analytics() -> None:
    data = InventoryService.get_analytics()
    print("\n=== ANALYTICS DASHBOARD ===")
    print(f"Total Unique SKUs      : {data['total_skus']}")
    print(f"Total Units in Stock   : {data['total_units']}")
    print(f"Inventory Cost Value   : ${data['total_cost']:,.2f}")
    print(f"Inventory Retail Value : ${data['total_retail']:,.2f}")
    print(f"Projected Gross Profit : ${data['projected_profit']:,.2f}")
    print(f"Low-Stock SKUs         : {data['low_stock_count']} (Out of stock: {data['out_of_stock_count']})")
    print(f"Total Units Sold       : {data['units_sold']}")
    print(f"Total Sales Revenue    : ${data['total_revenue']:,.2f}")

    if data["top_sellers"]:
        print("\nTop Selling Products:")
        for idx, item in enumerate(data["top_sellers"], start=1):
            print(
                f"  {idx}. {item['name']} ({item['sku']}) — "
                f"{item['units_sold']} units | ${item['revenue']:,.2f}"
            )


def handle_exports() -> None:
    inv_path = export_inventory_csv()
    tx_path = export_transactions_csv()
    print(f"\nInventory report exported to : {inv_path}")
    print(f"Transactions log exported to : {tx_path}")


def handle_create_user() -> None:
    print("\n--- Create User ---")
    username = prompt_non_empty("Username: ")
    password = getpass.getpass("Password (min 6 chars): ")
    role = prompt_non_empty("Role (admin/staff): ").lower()
    _, msg = create_user(username, password, role)
    print(msg)


def login_prompt() -> Optional[dict]:
    print("=== INVENTORY MANAGEMENT SYSTEM LOGIN ===")
    for attempt in range(3):
        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")
        user = authenticate(username, password)
        if user:
            print(f"\nLogged in as {user['username']} [{user['role'].upper()}].")
            return user
        remaining = 2 - attempt
        print(f"Invalid credentials. Attempts remaining: {remaining}")
    return None


def main() -> None:
    init_db()
    seed_default_admin()

    user = login_prompt()
    if not user:
        print("Too many failed login attempts. Exiting.")
        return

    is_admin = user["role"] == "admin"

    while True:
        print(f"\n=== MAIN MENU ({user['username']} | {user['role'].upper()}) ===")
        print("1. View All Inventory")
        print("2. Search / Filter Inventory")
        print("3. View Low-Stock Alerts")
        print("4. Record Sale")
        print("5. Record Restock")
        print("6. Record Stock Adjustment")
        print("7. View Transaction History")
        if is_admin:
            print("8. Add Product")
            print("9. Update Product")
            print("10. Delete Product")
            print("11. Manage Suppliers")
            print("12. Analytics Dashboard")
            print("13. Export CSV Reports")
            print("14. Create User Account")
        print("0. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            display_products(InventoryService.list_products())
        elif choice == "2":
            term = input("Search SKU, name, or category (blank for all): ")
            cat = input("Exact category filter (optional): ")
            display_products(InventoryService.list_products(search_term=term, category=cat))
        elif choice == "3":
            display_products(InventoryService.list_products(low_stock_only=True))
        elif choice == "4":
            handle_stock_movement(user, "SALE")
        elif choice == "5":
            handle_stock_movement(user, "RESTOCK")
        elif choice == "6":
            handle_stock_movement(user, "ADJUSTMENT")
        elif choice == "7":
            sku_filter = input("Filter by SKU (blank for all): ")
            display_transactions(InventoryService.get_transaction_history(sku=sku_filter))
        elif choice == "8" and is_admin:
            handle_add_product(user)
        elif choice == "9" and is_admin:
            handle_update_product()
        elif choice == "10" and is_admin:
            sku = prompt_non_empty("Enter SKU to delete: ")
            confirm = input(f"Confirm deletion of '{sku.upper()}'? (y/N): ").strip().lower()
            if confirm == "y":
                _, msg = InventoryService.delete_product(sku)
                print(msg)
        elif choice == "11" and is_admin:
            handle_suppliers()
        elif choice == "12" and is_admin:
            handle_analytics()
        elif choice == "13" and is_admin:
            handle_exports()
        elif choice == "14" and is_admin:
            handle_create_user()
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("Invalid option or insufficient permissions.")


if __name__ == "__main__":
    main()