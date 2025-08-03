import os
import frappe

def execute():
    """Execute SQL script to create carbon_project and carbon_market_price tables."""
    app_path = frappe.get_app_path('carbon_estimation_app')
    sql_path = os.path.join(app_path, 'scripts', 'create_tables.sql')
    print(sql_path)
    if not os.path.exists(sql_path):
        frappe.throw("SQL file missing: create_tables.sql")

    with open(sql_path, 'r') as f:
        sql = f.read()
        statements = [s.strip() for s in sql.split(';') if s.strip()]
        for stmt in statements:
            try:
                frappe.db.sql(stmt)
            except Exception as e:
                frappe.log_error(f"Failed SQL statement:\n{stmt}", f"Patch error: {e}")
        frappe.db.commit()

    frappe.logger().info("Created carbon_project and carbon_market_price tables.")
