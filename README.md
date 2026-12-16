# Inventory Management System

A web-based Inventory Management System developed using Python Flask and SQLite to manage products, stock levels, suppliers, users, and inventory transactions.

## Project Overview

The Inventory Management System helps administrators manage inventory operations through a simple and user-friendly web interface. It provides inventory tracking, supplier management, transaction history, and dashboard reports.

## Technologies Used

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, Flask
- **Database:** SQLite
- **Version Control:** Git and GitHub

## Features

1. **User Authentication**
   - Login and logout functionality.
   - Admin and user management.

2. **Dashboard**
   - Total number of products.
   - Available stock information.
   - Low-stock alerts.
   - Inventory valuation.
   - Sales summary.

3. **Inventory Management**
   - Add new products.
   - Update product details.
   - Delete products.
   - Search and filter products.
   - Track stock quantities.

4. **Supplier Management**
   - Add suppliers.
   - Manage supplier information.
   - Store supplier contact details.

5. **Transaction Management**
   - Record inventory transactions.
   - Track stock changes.
   - Maintain transaction audit logs.

6. **CSV Export**
   - Export inventory reports.
   - Download transaction logs.

## Project Folder Structure

```text
inventory_managements/
│
├── app.py
├── auth.py
├── database.py
├── exporter.py
├── services.py
├── main.py
├── requirements.txt
├── inventory_system.db
│
├── templates/
│   ├── login.html
│   ├── dashboard.html
│   ├── inventory.html
│   ├── suppliers.html
│   ├── transactions.html
│   └── users.html
│
└── README.md
```

*Note: The folder structure above illustrates the main project files. Adjust the template filenames if your actual files differ.*

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Pothireddyk07/inventory-management-system.git
```

### 2. Open the project folder

```bash
cd inventory-management-system
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Flask application

```bash
python app.py
```

### 5. Open in your browser

```text
http://127.0.0.1:5000
```

## Database

This project uses SQLite to store inventory records, supplier information, user details, and transaction history.

## Project Objectives

- Simplify inventory management.
- Maintain accurate stock records.
- Improve product and supplier tracking.
- Monitor inventory transactions.
- Generate inventory reports.

## Developer

**Role:** Individual Developer

**Project Type:** Individual Project

## GitHub Repository

[Inventory Management System – Source Code](https://github.com/Pothireddyk07/inventory-management-system)

## Future Enhancements

- Improved dashboard analytics.
- Advanced reporting features.
- Email notifications for low stock.
- Enhanced security and role-based access control.
- Online deployment.

---

**Developed using Python Flask and SQLite.**