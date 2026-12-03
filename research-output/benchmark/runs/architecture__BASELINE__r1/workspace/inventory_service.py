"""InventoryService (Port 8003) - Stock Management."""
from shared_db import db_execute

class InventoryService:
    def get_stock(self, sku: str):
        return db_execute("SELECT * FROM inventory_stock WHERE sku = %s", (sku,))
