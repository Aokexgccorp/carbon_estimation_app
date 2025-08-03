from frappe.model.document import Document
import frappe

class CarbonMarketPrice(Document):
    pass

# Monkey patch the table name for ORM
CarbonMarketPrice.meta.db_table = 'carbon_market_price'