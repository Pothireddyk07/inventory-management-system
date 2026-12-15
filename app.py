import os
from functools import wraps
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from auth import authenticate, create_user, seed_default_admin
from database import init_db
from exporter import export_inventory_csv, export_transactions_csv
from services import InventoryService, SupplierService

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-in-production")

# Initialize SQLite tables and default admin on startup
init_db()
seed_default_admin()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = session.get("user")
        if not user or user["role"] != "admin":
            flash("Admin permission required for that action.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = authenticate(username, password)
        if user:
            session["user"] = user
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    analytics = InventoryService.get_analytics()
    low_stock = InventoryService.list_products(low_stock_only=True)
    return render_template(
        "dashboard.html",
        analytics=analytics,
        low_stock=low_stock,
    )


@app.route("/inventory")
@login_required
def inventory():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    low_stock = request.args.get("low_stock") == "1"

    products = InventoryService.list_products(
        search_term=search,
        category=category,
        low_stock_only=low_stock,
    )
    suppliers = SupplierService.list_suppliers()
    return render_template(
        "inventory.html",
        products=products,
        suppliers=suppliers,
        search=search,
        category=category,
        low_stock=low_stock,
    )


@app.route("/inventory/add", methods=["POST"])
@login_required
@admin_required
def add_product():
    try:
        sku = request.form.get("sku", "").strip()
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        cost_price = float(request.form.get("cost_price", 0))
        selling_price = float(request.form.get("selling_price", 0))
        quantity = int(request.form.get("quantity", 0))
        reorder_level = int(request.form.get("reorder_level", 5))
        raw_supplier = request.form.get("supplier_id", "").strip()
        supplier_id = int(raw_supplier) if raw_supplier else None

        if not sku or not name or not category:
            flash("SKU, Name, and Category are required.", "danger")
            return redirect(url_for("inventory"))
        if cost_price < 0 or selling_price < 0 or quantity < 0 or reorder_level < 0:
            flash("Prices, quantity, and reorder level cannot be negative.", "danger")
            return redirect(url_for("inventory"))
    except ValueError:
        flash("Invalid numeric value provided.", "danger")
        return redirect(url_for("inventory"))

    ok, msg = InventoryService.add_product(
        sku,
        name,
        category,
        cost_price,
        selling_price,
        quantity,
        reorder_level,
        supplier_id,
        session["user"]["username"],
    )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory"))


@app.route("/inventory/update", methods=["POST"])
@login_required
@admin_required
def update_product():
    try:
        sku = request.form.get("sku", "").strip()
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        cost_price = float(request.form.get("cost_price", 0))
        selling_price = float(request.form.get("selling_price", 0))
        reorder_level = int(request.form.get("reorder_level", 5))
        raw_supplier = request.form.get("supplier_id", "").strip()
        supplier_id = int(raw_supplier) if raw_supplier else None

        if cost_price < 0 or selling_price < 0 or reorder_level < 0:
            flash("Prices and reorder level cannot be negative.", "danger")
            return redirect(url_for("inventory"))
    except ValueError:
        flash("Invalid numeric value provided.", "danger")
        return redirect(url_for("inventory"))

    ok, msg = InventoryService.update_product(
        sku=sku,
        name=name or None,
        category=category or None,
        cost_price=cost_price,
        selling_price=selling_price,
        reorder_level=reorder_level,
        supplier_id=supplier_id,
        update_supplier=True,
    )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory"))


@app.route("/inventory/delete", methods=["POST"])
@login_required
@admin_required
def delete_product():
    sku = request.form.get("sku", "").strip()
    ok, msg = InventoryService.delete_product(sku)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory"))


@app.route("/inventory/move", methods=["POST"])
@login_required
def move_stock():
    sku = request.form.get("sku", "").strip()
    tx_type = request.form.get("tx_type", "").strip().upper()
    note = request.form.get("note", "").strip()
    try:
        quantity = int(request.form.get("quantity", 0))
    except ValueError:
        flash("Quantity must be a whole number.", "danger")
        return redirect(url_for("inventory"))

    ok, msg = InventoryService.record_transaction(
        sku, tx_type, quantity, session["user"]["username"], note
    )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("inventory"))


@app.route("/transactions")
@login_required
def transactions():
    sku = request.args.get("sku", "").strip()
    logs = InventoryService.get_transaction_history(limit=100, sku=sku)
    return render_template("transactions.html", logs=logs, sku=sku)


@app.route("/suppliers", methods=["GET", "POST"])
@login_required
@admin_required
def suppliers():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        ok, msg = SupplierService.add_supplier(name, email, phone)
        flash(msg, "success" if ok else "danger")
        return redirect(url_for("suppliers"))

    all_suppliers = SupplierService.list_suppliers()
    return render_template("suppliers.html", suppliers=all_suppliers)


@app.route("/users", methods=["GET", "POST"])
@login_required
@admin_required
def users():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "staff").strip().lower()
        ok, msg = create_user(username, password, role)
        flash(msg, "success" if ok else "danger")
        return redirect(url_for("users"))

    return render_template("users.html")


@app.route("/export/inventory")
@login_required
@admin_required
def download_inventory_csv():
    filepath = export_inventory_csv()
    return send_file(filepath, as_attachment=True)


@app.route("/export/transactions")
@login_required
@admin_required
def download_transactions_csv():
    filepath = export_transactions_csv()
    return send_file(filepath, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)