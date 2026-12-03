"""OrderService (Port 8001) - Checkout & Order Lifecycle."""
import requests
from shared_db import db_execute  # Connects directly to shared monolith_db

class OrderService:
    def create_order(self, user_id: str, items: list, payment_token: str):
        # 1. Insert order into shared orders table
        order_id = db_execute(
            "INSERT INTO orders (user_id, status, total) VALUES (%s, 'PENDING', %s)",
            (user_id, sum(i["price"] * i["qty"] for i in items))
        )
        # 2. Directly mutate inventory table owned by InventoryService!
        for it in items:
            db_execute(
                "UPDATE inventory_stock SET qty = qty - %s WHERE sku = %s",
                (it["qty"], it["sku"])
            )
        # 3. Synchronous HTTP call to PaymentService (which calls back OrderService!)
        pay_resp = requests.post(
            "http://payment-service:8002/charge",
            json={"order_id": order_id, "token": payment_token}
        )
        # 4. Dual-write: DB commit succeeded, now best-effort publish to Kafka without Outbox
        kafka_publish("order.created", {"order_id": order_id, "user_id": user_id})
        # 5. Synchronous unbounded fan-out to NotificationService for every follower
        followers = db_execute("SELECT follower_id FROM user_followers WHERE user_id = %s", (user_id,))
        for f in followers:
            requests.post("http://notification-service:8004/notify", json={"to": f["follower_id"], "order": order_id})
        return db_execute("SELECT * FROM orders WHERE id = %s", (order_id,))  # Returns raw DB entity incl internal columns
