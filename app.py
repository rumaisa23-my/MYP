from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import sqlite3
import pdfplumber
import pandas as pd
import os

app = Flask(__name__)
CORS(app)

DB_FILE = "database.db"

# Initialize the database
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT,
            order_number TEXT,
            box_size TEXT,
            quantity INTEGER,
            date TEXT,
            revenue REAL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# Upload PDF endpoint
@app.route("/api/upload", methods=["POST"])
def upload_pdf():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    filepath = os.path.join("uploads", file.filename)
    os.makedirs("uploads", exist_ok=True)
    file.save(filepath)

    # Extract data from PDF
    orders = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            # Simple parsing logic; adjust based on your PDF format
            lines = text.split("\n")
            company = order_number = box_size = date = ""
            quantity = revenue = 0
            for line in lines:
                if "Company:" in line: company = line.replace("Company:", "").strip()
                if "Order Number:" in line: order_number = line.replace("Order Number:", "").strip()
                if "Box Size:" in line: box_size = line.replace("Box Size:", "").strip()
                if "Quantity:" in line: quantity = int(line.replace("Quantity:", "").strip())
                if "Date:" in line: date = line.replace("Date:", "").strip()
                if "Revenue:" in line: revenue = float(line.replace("Revenue:", "").strip())
            if company:
                orders.append((company, order_number, box_size, quantity, date, revenue))

    # Save extracted data to database
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.executemany("""
        INSERT INTO orders (company, order_number, box_size, quantity, date, revenue)
        VALUES (?, ?, ?, ?, ?, ?)
    """, orders)
    conn.commit()
    conn.close()

    return jsonify({"message": "Processed", "orders": len(orders)})

# Get all companies
@app.route("/api/companies")
def get_companies():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT DISTINCT company FROM orders")
    companies = [row[0] for row in c.fetchall()]
    conn.close()
    return jsonify(companies)

# Get orders for a specific company
@app.route("/api/orders/<company>")
def get_orders(company):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE company = ?", (company,))
    rows = c.fetchall()
    conn.close()
    data = [
        {"id": r[0], "company": r[1], "order_number": r[2], "box_size": r[3],
         "quantity": r[4], "date": r[5], "revenue": r[6]}
        for r in rows
    ]
    return jsonify(data)

# Export company orders to Excel
@app.route("/api/export/<company>")
def export_excel(company):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM orders WHERE company = ?", conn, params=(company,))
    conn.close()
    filename = f"{company}_orders.xlsx"
    df.to_excel(filename, index=False)
    return send_file(filename, as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
