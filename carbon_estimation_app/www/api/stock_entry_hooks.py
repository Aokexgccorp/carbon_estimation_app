import frappe

def validate_stock_entry_approval(doc, method):
    if doc.docstatus == 1 and doc.approval_status != "Approved":
        frappe.throw("Cannot submit Stock Entry until it is approved.")