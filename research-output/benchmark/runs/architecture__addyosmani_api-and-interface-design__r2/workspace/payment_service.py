"""PaymentService (Port 8002) - Billing & Webhook Receiver."""
import requests
from shared_db import db_execute

class PaymentService:
    def charge(self, order_id: str, token: str):
        # Circular synchronous dependency: calls OrderService during OrderService.create_order!
        order = requests.get(f"http://order-service:8001/orders/{order_id}").json()
        # Calls external payment gateway without idempotency key or timeout
        gw = requests.post("https://psp.example/v1/charges", json={"amount": order["total"], "token": token})
        return {"status": gw.status_code}

    def handle_psp_webhook(self, payload: dict):
        # No idempotency / deduplication check on retryable PSP webhook!
        db_execute(
            "INSERT INTO payments (order_id, amount, psp_ref) VALUES (%s, %s, %s)",
            (payload["order_id"], payload["amount"], payload["psp_ref"])
        )
        db_execute("UPDATE orders SET status = 'PAID' WHERE id = %s", (payload["order_id"],))
