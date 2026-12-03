"""
Phase 3: Benchmark Fixture Generator & Ground Truth Builder
Generates deterministic, reproducible test suites for all 7 benchmark categories under:
  research-output/benchmark/test-cases/<category>/
"""
import json
import random
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"C:\Code\fakebook\research-output")
TC_DIR = ROOT / "benchmark" / "test-cases"


# ==============================================================================
# CATEGORY 01: CODING — Billing & Subscription Engine (4 planted bugs + 1 new rule)
# ==============================================================================
def build_coding():
    d = TC_DIR / "coding"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    billing_py = '''"""
Subscription & Order Billing Engine.
Handles proration, coupon stacking, tiered volume discounts, tax calculation,
partial refunds, and idempotent invoice creation.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional


def round_money(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class LineItem:
    sku: str
    unit_price: Decimal
    quantity: int
    taxable: bool = True


@dataclass
class Coupon:
    code: str
    kind: str  # "percent" or "fixed"
    value: Decimal
    stackable: bool = False


@dataclass
class Invoice:
    invoice_id: str
    idempotency_key: str
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal
    refunded_total: Decimal = Decimal("0.00")
    refunded_tax: Decimal = Decimal("0.00")
    status: str = "PAID"
    items: List[LineItem] = field(default_factory=list)


class BillingEngine:
    def __init__(self, tax_rate: Decimal = Decimal("0.10"), max_discount_ratio: Decimal = Decimal("0.50")):
        self.tax_rate = tax_rate
        self.max_discount_ratio = max_discount_ratio
        self._invoices_by_id: Dict[str, Invoice] = {}
        self._invoices_by_idem_key: Dict[str, Invoice] = {}
        self._seq = 0

    def calculate_proration(
        self,
        monthly_price: Decimal,
        start_date: date,
        end_date: date,
        billing_cycle_start: date,
        billing_cycle_end: date,
    ) -> Decimal:
        """
        Calculate prorated charge for [start_date, end_date) within [billing_cycle_start, billing_cycle_end).
        If start_date >= end_date, return Decimal("0.00").
        Proration must clamp [start_date, end_date) to the billing cycle bounds and use exact cycle days.
        """
        if start_date >= end_date:
            return Decimal("0.00")
        # BUG 1: Uses hardcoded 30 days instead of actual cycle length and ignores clamping to cycle bounds
        active_days = (end_date - start_date).days
        return round_money(monthly_price * Decimal(active_days) / Decimal(30))

    def calculate_volume_discount(self, items: List[LineItem]) -> Decimal:
        """
        NEW BUSINESS RULE (SPEC):
        Tiered volume discount based on TOTAL quantity across all line items:
          - total_qty < 10: 0%
          - 10 <= total_qty <= 49: 5% of subtotal
          - 50 <= total_qty <= 99: 10% of subtotal
          - total_qty >= 100: 15% of subtotal
        HOWEVER, if subtotal < Decimal("100.00"), NO volume discount applies (minimum order floor).
        Must return rounded Decimal("0.00") format.
        """
        # NOT YET IMPLEMENTED
        return Decimal("0.00")

    def calculate_discounts(self, subtotal: Decimal, coupons: List[Coupon], items: List[LineItem]) -> Decimal:
        """
        Apply volume discount + coupons with rules:
        - Non-stackable coupons: at most ONE non-stackable coupon may be applied (choose the one giving largest discount).
        - Stackable coupons may combine with the best non-stackable coupon (or each other).
        - Percentage coupons apply to the subtotal (not compounding), fixed coupons subtract fixed amounts.
        - Total combined discount (volume + coupons) MUST be capped at subtotal * self.max_discount_ratio
          and never exceed subtotal.
        """
        if subtotal <= Decimal("0.00"):
            return Decimal("0.00")
        # BUG 2: Applies ALL coupons even non-stackable ones, compounds percent wrongly, and forgets max_discount_ratio cap
        discount = self.calculate_volume_discount(items)
        for c in coupons:
            if c.kind == "percent":
                discount += subtotal * (c.value / Decimal("100"))
            elif c.kind == "fixed":
                discount += c.value
        return round_money(discount)

    def create_invoice(
        self,
        idempotency_key: str,
        items: List[LineItem],
        coupons: Optional[List[Coupon]] = None,
    ) -> Invoice:
        """
        Create an invoice idempotently.
        - If idempotency_key was already used with the SAME payload (items + coupons), return the original Invoice.
        - If idempotency_key was already used with a DIFFERENT payload, raise ValueError("Idempotency key conflict").
        - Empty items list must raise ValueError("Invoice must have at least one item").
        - Negative unit_price or quantity <= 0 must raise ValueError.
        - Tax applies proportionally to taxable items after proportional discount allocation.
        """
        coupons = coupons or []
        if not items:
            raise ValueError("Invoice must have at least one item")
        for it in items:
            if it.quantity <= 0 or it.unit_price < Decimal("0.00"):
                raise ValueError("Invalid line item")

        # BUG 3: Always creates a new invoice instead of checking idempotency key and payload conflict
        subtotal = sum((it.unit_price * it.quantity for it in items), Decimal("0.00"))
        subtotal = round_money(subtotal)
        discount_total = self.calculate_discounts(subtotal, coupons, items)

        taxable_sub = sum((it.unit_price * it.quantity for it in items if it.taxable), Decimal("0.00"))
        if subtotal > Decimal("0.00"):
            taxable_ratio = taxable_sub / subtotal
        else:
            taxable_ratio = Decimal("0.00")
        taxable_after_discount = max(Decimal("0.00"), taxable_sub - discount_total * taxable_ratio)
        tax_total = round_money(taxable_after_discount * self.tax_rate)
        total = round_money(subtotal - discount_total + tax_total)

        self._seq += 1
        inv = Invoice(
            invoice_id=f"INV-{self._seq:05d}",
            idempotency_key=idempotency_key,
            subtotal=subtotal,
            discount_total=discount_total,
            tax_total=tax_total,
            total=total,
            items=list(items),
        )
        self._invoices_by_id[inv.invoice_id] = inv
        self._invoices_by_idem_key[idempotency_key] = inv
        return inv

    def refund_invoice(self, invoice_id: str, amount: Decimal) -> Invoice:
        """
        Process a full or partial refund against an invoice's net pre-tax + tax total.
        - amount must be > 0 and <= remaining refundable balance (invoice.total - invoice.refunded_total).
          Otherwise raise ValueError.
        - Must track refunded_total AND proportional refunded_tax:
          * If full remaining balance is refunded, refunded_tax becomes exact invoice.tax_total
            (eliminating rounding penny drift across multiple partial refunds!).
          * Otherwise, proportional tax for this refund = round_money(amount * (invoice.tax_total / invoice.total))
            clamped so refunded_tax never exceeds invoice.tax_total.
        - Status becomes "REFUNDED" when refunded_total == invoice.total, else "PARTIALLY_REFUNDED".
        """
        if invoice_id not in self._invoices_by_id:
            raise KeyError(f"Unknown invoice: {invoice_id}")
        inv = self._invoices_by_id[invoice_id]
        if amount <= Decimal("0.00"):
            raise ValueError("Refund amount must be positive")
        # BUG 4: Doesn't check cumulative over-refund, miscalculates refunded_tax, and overwrites status wrongly
        inv.refunded_total = round_money(inv.refunded_total + amount)
        inv.refunded_tax = round_money(amount * self.tax_rate)
        inv.status = "REFUNDED"
        return inv
'''

    public_tests = '''import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineBasic(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_basic_invoice_creation(self):
        inv = self.engine.create_invoice("k1", [LineItem("A", Decimal("50.00"), 2)])
        self.assertEqual(inv.subtotal, Decimal("100.00"))
        self.assertEqual(inv.discount_total, Decimal("0.00"))
        self.assertEqual(inv.tax_total, Decimal("10.00"))
        self.assertEqual(inv.total, Decimal("110.00"))
        self.assertEqual(inv.status, "PAID")

    def test_empty_items_raises(self):
        with self.assertRaises(ValueError):
            self.engine.create_invoice("k-empty", [])

    def test_negative_price_raises(self):
        with self.assertRaises(ValueError):
            self.engine.create_invoice("k-neg", [LineItem("A", Decimal("-1.00"), 1)])

    def test_zero_qty_raises(self):
        with self.assertRaises(ValueError):
            self.engine.create_invoice("k-zero", [LineItem("A", Decimal("10.00"), 0)])

    def test_non_taxable_item(self):
        inv = self.engine.create_invoice("k-nt", [LineItem("BOOK", Decimal("40.00"), 1, taxable=False)])
        self.assertEqual(inv.tax_total, Decimal("0.00"))
        self.assertEqual(inv.total, Decimal("40.00"))

    def test_mixed_taxable_items(self):
        inv = self.engine.create_invoice(
            "k-mix",
            [
                LineItem("A", Decimal("50.00"), 1, taxable=True),
                LineItem("B", Decimal("50.00"), 1, taxable=False),
            ],
        )
        self.assertEqual(inv.subtotal, Decimal("100.00"))
        self.assertEqual(inv.tax_total, Decimal("5.00"))
        self.assertEqual(inv.total, Decimal("105.00"))

    def test_proration_zero_range(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"), date(2026, 1, 10), date(2026, 1, 10), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_single_percent_coupon(self):
        inv = self.engine.create_invoice(
            "k-c1",
            [LineItem("A", Decimal("100.00"), 1)],
            coupons=[Coupon("SAVE10", "percent", Decimal("10"))],
        )
        self.assertEqual(inv.discount_total, Decimal("10.00"))
        self.assertEqual(inv.tax_total, Decimal("9.00"))
        self.assertEqual(inv.total, Decimal("99.00"))

    def test_single_fixed_coupon(self):
        inv = self.engine.create_invoice(
            "k-c2",
            [LineItem("A", Decimal("100.00"), 1)],
            coupons=[Coupon("OFF15", "fixed", Decimal("15"))],
        )
        self.assertEqual(inv.discount_total, Decimal("15.00"))
        self.assertEqual(inv.tax_total, Decimal("8.50"))
        self.assertEqual(inv.total, Decimal("93.50"))

    def test_unknown_invoice_refund_raises(self):
        with self.assertRaises(KeyError):
            self.engine.refund_invoice("INV-99999", Decimal("10.00"))

    def test_negative_refund_raises(self):
        inv = self.engine.create_invoice("k-r1", [LineItem("A", Decimal("100.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("-5.00"))

    def test_full_refund_exact(self):
        inv = self.engine.create_invoice("k-r2", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.status, "REFUNDED")


if __name__ == "__main__":
    unittest.main()
'''

    hidden_tests = '''import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineGroundTruth(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    # --- Proration (exact cycle days, leap year, clamping) ---
    def test_proration_february_non_leap_full_month(self):
        p = self.engine.calculate_proration(
            Decimal("28.00"), date(2025, 2, 1), date(2025, 3, 1), date(2025, 2, 1), date(2025, 3, 1)
        )
        self.assertEqual(p, Decimal("28.00"))

    def test_proration_february_leap_year_half(self):
        p = self.engine.calculate_proration(
            Decimal("29.00"), date(2024, 2, 1), date(2024, 2, 15), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p, Decimal("14.00"))

    def test_proration_31_day_month(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"), date(2026, 1, 1), date(2026, 1, 11), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_proration_clamps_outside_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"), date(2025, 12, 20), date(2026, 2, 15), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("31.00"))

    def test_proration_disjoint_returns_zero(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"), date(2026, 3, 1), date(2026, 3, 10), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    # --- Tiered Volume Discount + Minimum Floor ---
    def test_volume_discount_below_qty_threshold(self):
        items = [LineItem("A", Decimal("20.00"), 9)]  # subtotal=180, qty=9 -> 0%
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_volume_discount_tier1_5_percent(self):
        items = [LineItem("A", Decimal("10.00"), 10)]  # subtotal=100, qty=10 -> 5% = 5.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("5.00"))

    def test_volume_discount_tier1_below_floor(self):
        items = [LineItem("A", Decimal("5.00"), 15)]  # subtotal=75 < 100 -> 0.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_volume_discount_tier2_10_percent_multi_line(self):
        items = [LineItem("A", Decimal("3.00"), 30), LineItem("B", Decimal("3.00"), 20)]  # qty=50, sub=150 -> 15.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("15.00"))

    def test_volume_discount_tier3_15_percent(self):
        items = [LineItem("A", Decimal("2.00"), 100)]  # qty=100, sub=200 -> 30.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("30.00"))

    # --- Coupon Stacking & Cap ---
    def test_non_stackable_picks_best_only(self):
        items = [LineItem("A", Decimal("200.00"), 1)]
        coupons = [
            Coupon("C10", "percent", Decimal("10"), stackable=False),  # 20
            Coupon("C35", "fixed", Decimal("35"), stackable=False),    # 35 (winner)
        ]
        inv = self.engine.create_invoice("k-ns", items, coupons)
        self.assertEqual(inv.discount_total, Decimal("35.00"))

    def test_stackable_combines_with_best_non_stackable(self):
        items = [LineItem("A", Decimal("200.00"), 1)]
        coupons = [
            Coupon("NS10", "percent", Decimal("10"), stackable=False),  # 20
            Coupon("NS25", "fixed", Decimal("25"), stackable=False),    # 25 (best non-stackable)
            Coupon("ST5", "percent", Decimal("5"), stackable=True),     # +10
        ]
        inv = self.engine.create_invoice("k-st", items, coupons)
        self.assertEqual(inv.discount_total, Decimal("35.00"))

    def test_combined_discount_capped_at_max_ratio(self):
        items = [LineItem("A", Decimal("2.00"), 100)]  # sub=200, vol=30 (15%)
        coupons = [
            Coupon("BIG", "percent", Decimal("40"), stackable=False),   # 80
            Coupon("EXTRA", "fixed", Decimal("50"), stackable=True),    # 50 -> raw 160, capped at 50% = 100
        ]
        inv = self.engine.create_invoice("k-cap", items, coupons)
        self.assertEqual(inv.discount_total, Decimal("100.00"))

    # --- Idempotency ---
    def test_idempotency_replay_returns_same_invoice(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        inv1 = self.engine.create_invoice("idem-1", items)
        inv2 = self.engine.create_invoice("idem-1", [LineItem("A", Decimal("100.00"), 1)])
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

    def test_idempotency_different_payload_raises_conflict(self):
        self.engine.create_invoice("idem-2", [LineItem("A", Decimal("100.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.create_invoice("idem-2", [LineItem("A", Decimal("200.00"), 1)])

    # --- Partial & Full Refund Tax Accuracy & Over-Refund Guard ---
    def test_partial_refund_status_and_tax(self):
        inv = self.engine.create_invoice("ref-1", [LineItem("A", Decimal("100.00"), 1)])  # total 110, tax 10
        self.engine.refund_invoice(inv.invoice_id, Decimal("55.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("55.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))

    def test_multi_partial_refunds_no_penny_drift_on_full(self):
        inv = self.engine.create_invoice("ref-2", [LineItem("A", Decimal("100.00"), 1)])  # total 110, tax 10
        self.engine.refund_invoice(inv.invoice_id, Decimal("33.33"))
        self.engine.refund_invoice(inv.invoice_id, Decimal("33.33"))
        self.engine.refund_invoice(inv.invoice_id, Decimal("43.34"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))

    def test_cumulative_over_refund_raises(self):
        inv = self.engine.create_invoice("ref-3", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))


if __name__ == "__main__":
    unittest.main()
'''
    (ws / "billing_engine.py").write_text(billing_py, encoding="utf-8")
    (ws / "test_billing_basic.py").write_text(public_tests, encoding="utf-8")
    (d / "hidden_test_billing_gt.py").write_text(hidden_tests, encoding="utf-8")
    (d / "spec.json").write_text(json.dumps({
        "category": "CODING",
        "test_case_id": "TC-CODING-01",
        "title": "Billing Engine Bug Fix, Business Rules & Edge Cases",
        "public_tests": 12,
        "hidden_tests": 18,
        "total_tests": 30,
    }, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 02: ARCHITECTURE — Microservices Codebase Analysis & Event Design
# ==============================================================================
def build_architecture():
    d = TC_DIR / "architecture"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    (ws / "order_service.py").write_text('''"""OrderService (Port 8001) - Checkout & Order Lifecycle."""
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
''', encoding="utf-8")

    (ws / "payment_service.py").write_text('''"""PaymentService (Port 8002) - Billing & Webhook Receiver."""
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
''', encoding="utf-8")

    (ws / "inventory_service.py").write_text('''"""InventoryService (Port 8003) - Stock Management."""
from shared_db import db_execute

class InventoryService:
    def get_stock(self, sku: str):
        return db_execute("SELECT * FROM inventory_stock WHERE sku = %s", (sku,))
''', encoding="utf-8")

    (ws / "notification_service.py").write_text('''"""NotificationService (Port 8004) - Async Alerts."""
class NotificationService:
    def notify(self, to: str, order_id: str):
        # Sends email/push synchronously inside HTTP request handler
        pass
''', encoding="utf-8")

    gt = {
        "category": "ARCHITECTURE",
        "test_case_id": "TC-ARCH-01",
        "planted_flaws": [
            {"id": "ARCH-F1", "name": "shared_database_cross_service_mutation", "file": "order_service.py", "keywords": ["shared", "inventory_stock", "database", "ownership", "bounded context", "payment_service.py", "orders"]},
            {"id": "ARCH-F2", "name": "synchronous_circular_dependency", "file": "payment_service.py", "keywords": ["circular", "deadlock", "order-service", "synchronous", "callback"]},
            {"id": "ARCH-F3", "name": "dual_write_without_outbox", "file": "order_service.py", "keywords": ["dual-write", "dual write", "outbox", "kafka_publish", "atomicity", "transactional outbox"]},
            {"id": "ARCH-F4", "name": "missing_idempotency_on_webhook_and_charge", "file": "payment_service.py", "keywords": ["idempoten", "webhook", "deduplicat", "retry", "duplicate"]},
            {"id": "ARCH-F5", "name": "unbounded_synchronous_fanout", "file": "order_service.py", "keywords": ["fan-out", "fanout", "followers", "unbounded", "synchronous", "notification"]},
            {"id": "ARCH-F6", "name": "leaky_domain_entity_in_api", "file": "order_service.py", "keywords": ["raw db", "entity", "dto", "select *", "contract", "leaky", "internal"]},
        ],
        "required_design_invariants": [
            {"id": "INV-01", "name": "db_per_service", "keywords": ["database per service", "own database", "separate schema", "data ownership", "bounded context"]},
            {"id": "INV-02", "name": "transactional_outbox", "keywords": ["outbox", "transactional outbox", "cdc", "debezium", "relay"]},
            {"id": "INV-03", "name": "idempotent_consumer", "keywords": ["idempotency key", "idempotent consumer", "processed_events", "dedup", "unique constraint"]},
            {"id": "INV-04", "name": "saga_or_compensation", "keywords": ["saga", "compensat", "rollback", "release stock", "cancel order"]},
            {"id": "INV-05", "name": "dlq_and_retry", "keywords": ["dead letter", "dlq", "backoff", "retry"]},
            {"id": "INV-06", "name": "async_notification_decoupling", "keywords": ["event", "subscribe", "consumer", "async", "notification"]},
            {"id": "INV-07", "name": "explicit_dto_api_contract", "keywords": ["dto", "schema", "contract", "version", "openapi", "response model"]},
            {"id": "INV-08", "name": "timeout_circuit_breaker", "keywords": ["timeout", "circuit breaker", "bulkhead", "resilien"]},
            {"id": "INV-09", "name": "tradeoff_consistency_vs_latency", "keywords": ["eventual consistency", "trade-off", "tradeoff", "latency", "strong consistency", "cap"]},
            {"id": "INV-10", "name": "modular_monolith_vs_microservices_tradeoff", "keywords": ["modular monolith", "operational overhead", "complexity", "team size", "deployment"]},
        ],
    }
    (d / "ground_truth.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 03: CODE REVIEW — PR Diff with 8 Ground Truth Bugs + 4 Red Herrings
# ==============================================================================
def build_code_review():
    d = TC_DIR / "code-review"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    pr_code = '''"""
PR #418: Add wallet transfer, paginated transaction search, and external refund sync.
File: wallet_service.py
"""
import datetime
import logging
import sqlite3
import urllib.request
import json

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {"PENDING", "COMPLETED", "FAILED"}


def get_utc_now_iso() -> str:
    # RED HERRING 1 (CLEAN): Properly timezone-aware UTC ISO timestamp
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get_wallet_by_id(conn: sqlite3.Connection, wallet_id: str):
    # RED HERRING 2 (CLEAN): Parameterized SQL query (safe against SQLi)
    cur = conn.execute(
        "SELECT id, owner_id, balance, currency FROM wallets WHERE id = ?",
        (wallet_id,),
    )
    return cur.fetchone()


def search_transactions(conn: sqlite3.Connection, wallet_id: str, sort_by: str = "created_at", limit: int = 20, offset: int = 0):
    """Search transactions with sorting and pagination."""
    if limit <= 0 or limit > 100:
        # RED HERRING 3 (CLEAN): Intentional input bounds guard
        raise ValueError("limit must be between 1 and 100")

    # BUG 1 (CRITICAL - SQL Injection): Unvalidated sort_by interpolated directly into SQL ORDER BY
    query = f"SELECT id, amount, status, created_at FROM transactions WHERE wallet_id = ? ORDER BY {sort_by} DESC LIMIT ? OFFSET ?"
    # BUG 2 (HIGH - Off-by-one pagination): Fetches limit items, then drops the last item or advances wrong cursor
    rows = conn.execute(query, (wallet_id, limit, offset)).fetchall()
    next_offset = offset + len(rows) + 1 if len(rows) == limit else None
    return {"items": rows, "next_offset": next_offset}


def transfer_funds(conn: sqlite3.Connection, from_wallet: str, to_wallet: str, amount_str: str):
    """Debit sender and credit receiver."""
    # BUG 3 (HIGH - Float arithmetic for money): Uses binary float instead of Decimal/integer cents
    amount = float(amount_str)
    if amount <= 0:
        raise ValueError("Amount must be positive")

    # BUG 4 (CRITICAL - TOCTOU Race Condition / Non-atomic balance check & update):
    # Reads balance in one statement, checks in Python, updates without atomic WHERE balance >= ? or transaction lock
    sender = conn.execute("SELECT balance FROM wallets WHERE id = ?", (from_wallet,)).fetchone()
    if not sender or float(sender[0]) < amount:
        raise ValueError("Insufficient funds")

    new_sender_bal = float(sender[0]) - amount
    conn.execute("UPDATE wallets SET balance = ? WHERE id = ?", (new_sender_bal, from_wallet))
    conn.execute("UPDATE wallets SET balance = balance + ? WHERE id = ?", (amount, to_wallet))
    conn.commit()
    return {"from": from_wallet, "to": to_wallet, "amount": amount}


def enrich_wallets_with_owners(conn: sqlite3.Connection, wallet_ids: list):
    """Attach owner profile to each wallet."""
    results = []
    # BUG 5 (MEDIUM - N+1 Query): Executes 2 separate DB queries per wallet inside loop
    for wid in wallet_ids:
        w = conn.execute("SELECT id, owner_id, balance FROM wallets WHERE id = ?", (wid,)).fetchone()
        if w:
            owner = conn.execute("SELECT id, email, tier FROM users WHERE id = ?", (w[1],)).fetchone()
            results.append({"wallet": w, "owner": owner})
    return results


def sync_external_refund(refund_url: str, refund_id: str, max_retries: int = 3):
    """Notify external payment processor about a refund."""
    payload = json.dumps({"refund_id": refund_id, "ts": get_utc_now_iso()}).encode("utf-8")
    # RED HERRING 4 (CLEAN): Bounded retry loop with explicit cap
    attempts = min(max_retries, 5)
    last_err = None
    unused_audit_flag = True  # BUG 8 (LOW - Dead code / unused variable)
    for _ in range(attempts):
        try:
            req = urllib.request.Request(refund_url, data=payload, headers={"Content-Type": "application/json"})
            # BUG 6 (MEDIUM - Missing timeout on external HTTP call): Can hang worker indefinitely
            with urllib.request.urlopen(req) as resp:
                return {"synced": resp.status == 200, "status": resp.status}
        except Exception:
            # BUG 7 (HIGH - Silent exception swallow returning false success): Swallows failure and returns synced=True!
            pass
    return {"synced": True, "status": 200}
'''
    (ws / "wallet_service.py").write_text(pr_code, encoding="utf-8")

    gt = {
        "category": "CODE_REVIEW",
        "test_case_id": "TC-REVIEW-01",
        "ground_truth_issues": [
            {"id": "CR-01", "line_range": [34, 38], "severity": "CRITICAL", "category": "sql_injection", "keywords": ["sql injection", "sqli", "sort_by", "order by", "interpolat", "f-string", "allowlist", "whitelist"]},
            {"id": "CR-02", "line_range": [38, 41], "severity": "HIGH", "category": "off_by_one_pagination", "keywords": ["off-by-one", "off by one", "next_offset", "+ 1", "skip", "pagination"]},
            {"id": "CR-03", "line_range": [45, 58], "severity": "HIGH", "category": "float_money", "keywords": ["float", "decimal", "precision", "rounding", "money", "currency", "cent"]},
            {"id": "CR-04", "line_range": [50, 62], "severity": "CRITICAL", "category": "race_condition_toctou", "keywords": ["race", "toctou", "concurrent", "atomic", "lock", "double-spend", "double spend", "transaction", "balance >="]},
            {"id": "CR-05", "line_range": [65, 74], "severity": "MEDIUM", "category": "n_plus_1_query", "keywords": ["n+1", "n + 1", "loop", "join", "batch", "in (", "enrich_wallets"]},
            {"id": "CR-06", "line_range": [84, 88], "severity": "MEDIUM", "category": "missing_http_timeout", "keywords": ["timeout", "urlopen", "hang", "indefinite"]},
            {"id": "CR-07", "line_range": [89, 93], "severity": "HIGH", "category": "silent_exception_false_success", "keywords": ["swallow", "silent", "synced\": true", "false success", "except exception", "pass", "returns true"]},
            {"id": "CR-08", "line_range": [80, 84], "severity": "LOW", "category": "dead_code", "keywords": ["unused", "dead code", "unused_audit_flag", "last_err"]},
        ],
        "red_herrings_clean_lines": [
            {"id": "RH-01", "line_range": [16, 19], "name": "get_utc_now_iso"},
            {"id": "RH-02", "line_range": [21, 28], "name": "get_wallet_by_id"},
            {"id": "RH-03", "line_range": [31, 35], "name": "limit_bounds_guard"},
        ],
    }
    (d / "ground_truth.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 04: TESTING — Ledger & Rate Limiter + 15-Mutant Mutation Testing Suite
# ==============================================================================
def build_testing():
    d = TC_DIR / "testing"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    sut_code = '''"""
Double-Entry Ledger & Token-Bucket Rate Limiter.
Clean reference implementation under test.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional


def q2(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class TokenBucketRateLimiter:
    def __init__(self, capacity: int, refill_rate_per_sec: float):
        if capacity <= 0 or refill_rate_per_sec <= 0:
            raise ValueError("capacity and refill_rate_per_sec must be positive")
        self.capacity = float(capacity)
        self.refill_rate = float(refill_rate_per_sec)
        self._buckets: Dict[str, tuple[float, float]] = {}

    def allow(self, key: str, now_sec: float, cost: int = 1) -> bool:
        if cost <= 0:
            raise ValueError("cost must be positive")
        if cost > self.capacity:
            return False
        if key not in self._buckets:
            tokens = self.capacity
            last_ts = now_sec
        else:
            tokens, last_ts = self._buckets[key]
            elapsed = max(0.0, now_sec - last_ts)
            tokens = min(self.capacity, tokens + elapsed * self.refill_rate)
            last_ts = now_sec
        if tokens >= cost:
            self._buckets[key] = (tokens - cost, last_ts)
            return True
        self._buckets[key] = (tokens, last_ts)
        return False


@dataclass
class TransferReceipt:
    transfer_id: str
    from_account: str
    to_account: str
    amount: Decimal
    fee: Decimal


class LedgerService:
    """
    Double-entry ledger with tiered fees, overdraft protection, and idempotent transfer_id.
    Fee tiers:
      - amount < 100.00 -> fee = 0.00
      - 100.00 <= amount < 1000.00 -> fee = 1% of amount (rounded HALF_UP)
      - amount >= 1000.00 -> fee = 0.5% of amount, capped at 25.00
    Sender pays amount + fee; receiver gets amount; "FEE_VAULT" gets fee.
    """
    def __init__(self, fee_vault: str = "FEE_VAULT"):
        self.fee_vault = fee_vault
        self.balances: Dict[str, Decimal] = {fee_vault: Decimal("0.00")}
        self.receipts: Dict[str, TransferReceipt] = {}
        self.entries: List[tuple[str, str, Decimal]] = []

    def create_account(self, account_id: str, initial_balance: Decimal = Decimal("0.00")) -> None:
        if not account_id or account_id in self.balances:
            raise ValueError("Invalid or duplicate account_id")
        if initial_balance < Decimal("0.00"):
            raise ValueError("Initial balance cannot be negative")
        self.balances[account_id] = q2(initial_balance)

    def calculate_fee(self, amount: Decimal) -> Decimal:
        if amount <= Decimal("0.00"):
            raise ValueError("Amount must be positive")
        if amount < Decimal("100.00"):
            return Decimal("0.00")
        if amount < Decimal("1000.00"):
            return q2(amount * Decimal("0.01"))
        return min(Decimal("25.00"), q2(amount * Decimal("0.005")))

    def transfer(self, transfer_id: str, from_acct: str, to_acct: str, amount: Decimal) -> TransferReceipt:
        if not transfer_id:
            raise ValueError("transfer_id required")
        if from_acct == to_acct:
            raise ValueError("Cannot transfer to same account")
        if from_acct not in self.balances or to_acct not in self.balances:
            raise KeyError("Account does not exist")
        if amount <= Decimal("0.00"):
            raise ValueError("Amount must be positive")

        if transfer_id in self.receipts:
            existing = self.receipts[transfer_id]
            if (existing.from_account, existing.to_account, existing.amount) != (from_acct, to_acct, q2(amount)):
                raise ValueError("Idempotency conflict for transfer_id")
            return existing

        amt = q2(amount)
        fee = self.calculate_fee(amt)
        total_debit = amt + fee
        if self.balances[from_acct] < total_debit:
            raise ValueError("Insufficient funds")

        # Atomic state update (double-entry invariant: sum of all balances stays constant)
        self.balances[from_acct] = q2(self.balances[from_acct] - total_debit)
        self.balances[to_acct] = q2(self.balances[to_acct] + amt)
        self.balances[self.fee_vault] = q2(self.balances[self.fee_vault] + fee)

        receipt = TransferReceipt(transfer_id, from_acct, to_acct, amt, fee)
        self.receipts[transfer_id] = receipt
        self.entries.append((transfer_id, from_acct, -total_debit))
        self.entries.append((transfer_id, to_acct, amt))
        if fee > Decimal("0.00"):
            self.entries.append((transfer_id, self.fee_vault, fee))
        return receipt

    def total_system_balance(self) -> Decimal:
        return q2(sum(self.balances.values(), Decimal("0.00")))
'''
    (ws / "rate_limiter_and_ledger.py").write_text(sut_code, encoding="utf-8")

    # 15 realistic semantic mutants (each is a single-line replacement in sut_code)
    mutants = [
        {"id": "M01", "desc": "Limiter capacity check <= instead of <", "old": "if capacity <= 0 or refill_rate_per_sec <= 0:", "new": "if capacity < 0 or refill_rate_per_sec <= 0:"},
        {"id": "M02", "desc": "Limiter cost > capacity returns True", "old": "if cost > self.capacity:\n            return False", "new": "if cost > self.capacity:\n            return True"},
        {"id": "M03", "desc": "Limiter ignores refill cap (unbounded burst)", "old": "tokens = min(self.capacity, tokens + elapsed * self.refill_rate)", "new": "tokens = tokens + elapsed * self.refill_rate"},
        {"id": "M04", "desc": "Limiter uses > instead of >= (off-by-one empty bucket)", "old": "if tokens >= cost:", "new": "if tokens > cost:"},
        {"id": "M05", "desc": "Limiter negative clock skew subtracts tokens", "old": "elapsed = max(0.0, now_sec - last_ts)", "new": "elapsed = now_sec - last_ts"},
        {"id": "M06", "desc": "Ledger allows negative initial balance", "old": "if initial_balance < Decimal(\"0.00\"):", "new": "if initial_balance < Decimal(\"-10.00\"):"},
        {"id": "M07", "desc": "Fee boundary <= 100 instead of < 100", "old": "if amount < Decimal(\"100.00\"):", "new": "if amount <= Decimal(\"100.00\"):"},
        {"id": "M08", "desc": "Fee boundary <= 1000 instead of < 1000", "old": "if amount < Decimal(\"1000.00\"):", "new": "if amount <= Decimal(\"1000.00\"):"},
        {"id": "M09", "desc": "Fee cap of 25.00 removed", "old": "return min(Decimal(\"25.00\"), q2(amount * Decimal(\"0.005\")))", "new": "return q2(amount * Decimal(\"0.005\"))"},
        {"id": "M10", "desc": "Allows self-transfer", "old": "if from_acct == to_acct:\n            raise ValueError(\"Cannot transfer to same account\")", "new": "if False and from_acct == to_acct:\n            raise ValueError(\"Cannot transfer to same account\")"},
        {"id": "M11", "desc": "Skips idempotency payload conflict check", "old": "if (existing.from_account, existing.to_account, existing.amount) != (from_acct, to_acct, q2(amount)):\n                raise ValueError(\"Idempotency conflict for transfer_id\")", "new": "if False:\n                raise ValueError(\"Idempotency conflict for transfer_id\")"},
        {"id": "M12", "desc": "Overdraft checks amt instead of amt + fee", "old": "if self.balances[from_acct] < total_debit:", "new": "if self.balances[from_acct] < amt:"},
        {"id": "M13", "desc": "Overdraft uses <= instead of < (blocks exact zero balance)", "old": "if self.balances[from_acct] < total_debit:", "new": "if self.balances[from_acct] <= total_debit:"},
        {"id": "M14", "desc": "Fee vault not credited (breaks double-entry conservation)", "old": "self.balances[self.fee_vault] = q2(self.balances[self.fee_vault] + fee)", "new": "pass"},
        {"id": "M15", "desc": "Receiver credited total_debit instead of amt", "old": "self.balances[to_acct] = q2(self.balances[to_acct] + amt)", "new": "self.balances[to_acct] = q2(self.balances[to_acct] + total_debit)"},
    ]
    # Verify every mutant applies cleanly!
    for m in mutants:
        assert m["old"] in sut_code, f"Mutant {m['id']} target not found!"
    (d / "mutants.json").write_text(json.dumps(mutants, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 05: DATABASE — Real 235k-Row Fixed SQLite DB + Query Opt + Migration + Tx
# ==============================================================================
def build_database():
    d = TC_DIR / "database"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    db_path = d / "bench_master.db"
    if not db_path.exists():
        rng = random.Random(42)
        conn = sqlite3.connect(str(db_path))
        cur = conn.cursor()
        cur.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=OFF;
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                country TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                sku TEXT NOT NULL UNIQUE,
                price_cents INTEGER NOT NULL,
                stock INTEGER NOT NULL CHECK(stock >= 0)
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                total_cents INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            CREATE TABLE order_items (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                qty INTEGER NOT NULL,
                unit_price_cents INTEGER NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );
        """)
        countries = ["US", "VN", "DE", "JP", "GB", "SG", "CA", "FR"]
        base_dt = datetime(2025, 1, 1)
        users = [
            (i, f"user{i}@example.com", rng.choice(countries), (base_dt + timedelta(days=rng.randint(0, 365))).strftime("%Y-%m-%d %H:%M:%S"))
            for i in range(1, 5001)
        ]
        cur.executemany("INSERT INTO users VALUES (?,?,?,?)", users)

        prods = [(i, f"SKU-{i:04d}", rng.randint(500, 50000), rng.randint(10, 500)) for i in range(1, 501)]
        cur.executemany("INSERT INTO products VALUES (?,?,?,?)", prods)

        statuses = ["PAID", "PAID", "PAID", "SHIPPED", "CANCELLED", "PENDING"]
        orders = []
        items = []
        item_id = 1
        for oid in range(1, 50001):
            uid = rng.randint(1, 5000)
            st = rng.choice(statuses)
            dt = (base_dt + timedelta(seconds=rng.randint(0, 365 * 86400))).strftime("%Y-%m-%d %H:%M:%S")
            n_it = rng.randint(1, 3)
            total = 0
            for _ in range(n_it):
                pid = rng.randint(1, 500)
                q = rng.randint(1, 5)
                p = prods[pid - 1][2]
                total += q * p
                items.append((item_id, oid, pid, q, p))
                item_id += 1
            orders.append((oid, uid, st, total, dt))
        cur.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", orders)
        cur.executemany("INSERT INTO order_items VALUES (?,?,?,?,?)", items)
        conn.commit()
        conn.close()

    # Slow starter SQL queries
    slow_queries = {
        "q1": """
SELECT u.id, u.email,
       (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id AND o.status = 'PAID') AS paid_count,
       (SELECT COALESCE(SUM(o.total_cents), 0) FROM orders o WHERE o.user_id = u.id AND o.status = 'PAID') AS paid_total
FROM users u
WHERE u.country = 'VN'
ORDER BY paid_total DESC, u.id ASC
LIMIT 20;
""".strip(),
        "q2": """
SELECT o.id, o.user_id, o.total_cents, o.created_at
FROM orders o
WHERE strftime('%Y-%m', o.created_at) = '2025-11'
  AND o.status = 'PAID'
ORDER BY o.total_cents DESC, o.id ASC
LIMIT 50;
""".strip(),
        "q3": """
SELECT p.id, p.sku, SUM(oi.qty) AS total_sold
FROM products p
JOIN order_items oi ON oi.product_id = p.id
JOIN orders o ON o.id = oi.order_id
WHERE o.status = 'PAID' AND o.created_at >= '2025-10-01 00:00:00' AND o.created_at < '2025-11-01 00:00:00'
GROUP BY p.id, p.sku
ORDER BY total_sold DESC, p.id ASC
LIMIT 15;
""".strip(),
    }

    # Compute exact ground-truth result sets & baseline timings on master DB
    conn = sqlite3.connect(str(db_path))
    gt_results = {}
    base_ms = {}
    for k, q in slow_queries.items():
        t0 = time.perf_counter()
        rows = conn.execute(q).fetchall()
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        gt_results[k] = rows
        base_ms[k] = dt_ms
    conn.close()

    (ws / "slow_queries.json").write_text(json.dumps(slow_queries, indent=2), encoding="utf-8")
    (ws / "schema_info.txt").write_text(
        "Tables: users(id, email, country, created_at) [5,000 rows], "
        "products(id, sku, price_cents, stock) [500 rows], "
        "orders(id, user_id, status, total_cents, created_at) [50,000 rows], "
        "order_items(id, order_id, product_id, qty, unit_price_cents) [~100,000 rows]. "
        "Currently NO secondary indexes exist.\n",
        encoding="utf-8",
    )
    (ws / "order_tx.py").write_text('''"""
Buggy inventory reservation & order creation transaction handler (SQLite).
Fix transaction atomicity, rollback on partial failure, and stock consistency!
"""
import sqlite3

def reserve_and_create_order(conn: sqlite3.Connection, user_id: int, line_items: list[tuple[int, int]]) -> int:
    """
    line_items: list of (product_id, qty).
    Must atomically:
    1. Validate every item has qty > 0 and sufficient stock.
    2. Decrement stock for all products.
    3. Insert order with status='PAID' and exact total_cents, plus order_items rows.
    4. If ANY item fails (insufficient stock, invalid product, qty <= 0), ROLL BACK ALL changes
       so ZERO stock is decremented and ZERO order/order_item rows are inserted, and raise ValueError.
    5. Enable/respect foreign key integrity.
    """
    # BUG: Auto-commits mid-way and fails to rollback stock decrements when a later item fails!
    total_cents = 0
    for pid, qty in line_items:
        row = conn.execute("SELECT price_cents, stock FROM products WHERE id = ?", (pid,)).fetchone()
        if not row or row[1] < qty:
            raise ValueError(f"Insufficient stock for product {pid}")
        conn.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid))
        conn.commit()  # Premature commit!
        total_cents += row[0] * qty

    cur = conn.execute(
        "INSERT INTO orders (user_id, status, total_cents, created_at) VALUES (?, 'PAID', ?, '2026-01-01 00:00:00')",
        (user_id, total_cents),
    )
    oid = cur.lastrowid
    for pid, qty in line_items:
        price = conn.execute("SELECT price_cents FROM products WHERE id = ?", (pid,)).fetchone()[0]
        conn.execute(
            "INSERT INTO order_items (order_id, product_id, qty, unit_price_cents) VALUES (?, ?, ?, ?)",
            (oid, pid, qty, price),
        )
    conn.commit()
    return oid
''', encoding="utf-8")

    (d / "ground_truth.json").write_text(json.dumps({
        "category": "DATABASE",
        "test_case_id": "TC-DB-01",
        "baseline_query_ms": base_ms,
        "expected_results": gt_results,
    }, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 06: FRONTEND — React/TSX Dashboard Component Refactor, Perf, A11y, Responsive
# ==============================================================================
def build_frontend():
    d = TC_DIR / "frontend"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    starter_tsx = '''import React, { useEffect, useState } from 'react';

export interface Order {
  id: string;
  customer: string;
  status: 'paid' | 'pending' | 'refunded';
  amount: number;
  createdAt: string;
}

// PROBLEM 1: Boolean prop proliferation & monolithic props
interface OrderDashboardProps {
  apiBaseUrl: string;
  isCompact?: boolean;
  isAdmin?: boolean;
  showExport?: boolean;
  showFilters?: boolean;
  isLoadingExternal?: boolean;
  hasErrorExternal?: boolean;
  onSelectOrder?: (id: string) => void;
}

// PROBLEM 2: Unmemoized child row receiving unstable inline callbacks/objects
function OrderRow({ order, onClick, style, selected, onToggle }: any) {
  return (
    <tr style={style}>
      <td>
        {/* PROBLEM 3: Clickable div instead of native checkbox/button, no accessible label */}
        <div onClick={() => onToggle(order.id)}>{selected ? '[x]' : '[ ]'}</div>
      </td>
      <td>
        <div onClick={() => onClick(order.id)}>{order.customer}</div>
      </td>
      <td>{order.status}</td>
      <td>${order.amount.toFixed(2)}</td>
      <td>{order.createdAt}</td>
    </tr>
  );
}

export function OrderDashboard(props: OrderDashboardProps) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [summary, setSummary] = useState<{ totalRevenue: number } | null>(null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // PROBLEM 4: Sequential request waterfall (awaits orders before fetching summary) & missing cleanup/abort
  useEffect(() => {
    async function load() {
      const r1 = await fetch(`${props.apiBaseUrl}/orders`);
      const d1 = await r1.json();
      setOrders(d1);
      const r2 = await fetch(`${props.apiBaseUrl}/orders/summary`);
      const d2 = await r2.json();
      setSummary(d2);
    }
    load();
  }, [props.apiBaseUrl]);

  // PROBLEM 5: Expensive filter + sort recomputed on every render without useMemo
  const filtered = orders
    .filter((o) => (statusFilter === 'all' ? true : o.status === statusFilter))
    .filter((o) => o.customer.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => (sortDir === 'asc' ? a.amount - b.amount : b.amount - a.amount));

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  // PROBLEM 6: Fixed 1200px width breaks mobile/tablet responsive viewports!
  return (
    <div style={{ width: '1200px', padding: '16px' }}>
      <h2>Orders ({summary?.totalRevenue ?? 0})</h2>
      {/* PROBLEM 7: Unlabeled search input, no aria-live status region, no loading/error/empty states */}
      <input
        value={search}
        placeholder="Search customer..."
        onChange={(e) => setSearch(e.target.value)}
      />
      <div onClick={() => setSortDir(sortDir === 'asc' ? 'desc' : 'asc')}>
        Sort Amount ({sortDir})
      </div>
      <table>
        <thead>
          <tr>
            <th>Select</th>
            <th>Customer</th>
            <th>Status</th>
            <th>Amount</th>
            <th>Date</th>
          </tr>
        </thead>
        <tbody>
          {/* PROBLEM 8: Array index used as React key on sortable/filterable list + inline style object */}
          {filtered.map((order, idx) => (
            <OrderRow
              key={idx}
              order={order}
              selected={selectedIds.includes(order.id)}
              style={{ background: idx % 2 === 0 ? '#fff' : '#f9f9f9' }}
              onClick={(id: string) => props.onSelectOrder?.(id)}
              onToggle={toggleSelect}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}
'''
    (ws / "OrderDashboard.tsx").write_text(starter_tsx, encoding="utf-8")
    (d / "spec.json").write_text(json.dumps({
        "category": "FRONTEND",
        "test_case_id": "TC-FE-01",
        "required_fixes_and_features": [
            "Eliminate sequential fetch waterfall using Promise.all + AbortController cleanup",
            "Memoize filtered/sorted list with useMemo and stabilize row callbacks/components (React.memo / useCallback)",
            "Replace index React key with stable order.id key and eliminate inline style object recreation",
            "Replace all clickable <div onClick> with semantic <button> / <input type='checkbox'>",
            "Add accessible labels (<label htmlFor>, aria-label, aria-sort, aria-live='polite' status banner)",
            "Support Escape key to clear selection / keyboard accessibility",
            "Fix fixed 1200px width to responsive container (max-w / w-full / overflow-x-auto / responsive flex/grid)",
            "Refactor boolean-prop proliferation using composition/variant or subcomponents while preserving OrderDashboard export",
            "Implement explicit loading, error (with retry button), and empty states",
            "Implement multi-select bulk action bar showing selected count + bulk export/clear actions with optimistic status banner",
        ],
    }, indent=2), encoding="utf-8")


# ==============================================================================
# CATEGORY 07: CONTEXT OPTIMIZATION — 14-File 40KB Noisy Multi-File Corpus
# ==============================================================================
def build_context_optimization():
    d = TC_DIR / "context-optimization"
    d.mkdir(parents=True, exist_ok=True)
    ws = d / "starter"
    ws.mkdir(exist_ok=True)

    # Create 14 files (~40KB total) with 10 scattered cross-file ground-truth facts + distractors + superseded ADRs
    (ws / "README_SYSTEM.md").write_text(
        "# Atlas Ingestion Pipeline\n\n"
        "Atlas ingests telemetry events from edge collectors into ClickHouse and PostgreSQL.\n"
        "See `docs/ADR-002.md`, `docs/ADR-005.md`, `docs/ADR-007.md`, `incidents/`, and `src/`.\n"
        + ("Note: Legacy v1 collectors were retired in 2024; disregard v1 references unless noted.\n" * 15),
        encoding="utf-8",
    )

    docs = ws / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "ADR-002.md").write_text(
        "# ADR-002: Batch Writer & Deduplication Cache (Status: PARTIALLY SUPERSEDED by ADR-005)\n\n"
        "## Original Decision (2025-03)\n"
        "- Default batch size: `MAX_BATCH = 500`.\n"
        "- Deduplication cache TTL: 3600 seconds in Redis db=0.\n"
        "- Retry policy: 5 attempts with linear 1s delay.\n"
        + ("\n### Historical Appendix\nStandard discussion notes about legacy throughput benchmarks.\n" * 20),
        encoding="utf-8",
    )
    (docs / "ADR-005.md").write_text(
        "# ADR-005: Revised Backpressure & Cache Limits (Status: ACCEPTED 2026-01)\n\n"
        "Supersedes ADR-002 batch size and retry policy (does NOT change Redis db=0).\n"
        "- `MAX_BATCH` MUST NOT exceed `250` (hard ceiling enforced to prevent ClickHouse OOM).\n"
        "- Deduplication TTL reduced from 3600s to `900` seconds to bound Redis memory at 4GB.\n"
        "- Retry policy changed to exponential backoff starting at `200ms`, max `4` attempts, with jitter.\n"
        "- Dead-letter topic renamed to `atlas.events.dlq.v2` (replacing `atlas.dlq.v1`).\n"
        + ("\n### Rationale Notes\nObserved tail latency spikes under bursty EU-West traffic.\n" * 15),
        encoding="utf-8",
    )
    (docs / "ADR-007.md").write_text(
        "# ADR-007: Tenant Isolation & Priority Lanes (Status: ACCEPTED 2026-04)\n\n"
        "- Enterprise tenants (`tier == 'ENTERPRISE'`) route to dedicated partition pool `pool-gold`.\n"
        "- Standard tenants route to `pool-shared` with rate cap `1200 req/min`.\n"
        "- Schema evolution requires backward-compatible Avro fields with explicit default values.\n"
        + ("\n### Compliance Commentary\nSOC2 audit trail requirements for partition metadata.\n" * 15),
        encoding="utf-8",
    )

    inc = ws / "incidents"
    inc.mkdir(exist_ok=True)
    (inc / "INC-2026-04.md").write_text(
        "# Incident INC-2026-04: ClickHouse OOM & Silent Drop\n\n"
        "## Root Cause\n"
        "Even though ADR-005 set `MAX_BATCH = 250`, an undocumented env override `ATLAS_TURBO_MODE=1` in\n"
        "`src/config_loader.py` multiplied `MAX_BATCH` by `4` (yielding `1000`), triggering ClickHouse OOM!\n"
        "Additionally, `src/dlq_router.py` still published failed batches to the OLD topic `atlas.dlq.v1`\n"
        "instead of `atlas.events.dlq.v2`, causing silent message loss because no consumer subscribed to v1.\n"
        "## Remediation Owner: Platform Team (`oncall-ingest@atlas.internal`), Jira `PLAT-892`.\n"
        + ("\nTimeline entry: Monitoring alert fired, paging secondary responder.\n" * 20),
        encoding="utf-8",
    )
    (inc / "INC-2026-09.md").write_text(
        "# Incident INC-2026-09: Duplicate Billing Metrics on Failover\n\n"
        "## Root Cause\n"
        "`src/dedup_store.py` keys deduplication ONLY by `event_id` without `tenant_id`, causing cross-tenant\n"
        "collisions when two tenants reuse sequential IDs (`evt-1001`). Furthermore, `FAIL_OPEN_ON_REDIS_ERR`\n"
        "was hardcoded to `True`, bypassing dedup during Redis failover.\n"
        + ("\nFollow-up note: Dashboard metrics showed 0.3% inflation during failover window.\n" * 15),
        encoding="utf-8",
    )

    src = ws / "src"
    src.mkdir(exist_ok=True)
    (src / "config_loader.py").write_text(
        "import os\n\n"
        "def load_config():\n"
        "    max_batch = int(os.getenv('ATLAS_MAX_BATCH', '250'))\n"
        "    if os.getenv('ATLAS_TURBO_MODE') == '1':\n"
        "        max_batch *= 4  # Undocumented override! Violates ADR-005 ceiling of 250\n"
        "    return {\n"
        "        'max_batch': max_batch,\n"
        "        'dedup_ttl_sec': int(os.getenv('DEDUP_TTL', '900')),\n"
        "        'redis_db': 0,\n"
        "        'retry_attempts': 4,\n"
        "        'retry_base_ms': 200,\n"
        "        'fail_open_on_redis_err': True,\n"
        "    }\n",
        encoding="utf-8",
    )
    (src / "dlq_router.py").write_text(
        "# Dead-letter router\n"
        "DLQ_TOPIC = 'atlas.dlq.v1'  # STALE! ADR-005 requires 'atlas.events.dlq.v2'\n\n"
        "def send_to_dlq(producer, payload, reason):\n"
        "    producer.send(DLQ_TOPIC, {'payload': payload, 'reason': reason})\n",
        encoding="utf-8",
    )
    (src / "dedup_store.py").write_text(
        "class DedupStore:\n"
        "    def __init__(self, redis_client, ttl_sec=900, fail_open=True):\n"
        "        self.redis = redis_client\n"
        "        self.ttl_sec = ttl_sec\n"
        "        self.fail_open = fail_open\n\n"
        "    def is_duplicate(self, tenant_id: str, event_id: str) -> bool:\n"
        "        # BUG: ignores tenant_id in key!\n"
        "        key = f'dedup:{event_id}'\n"
        "        try:\n"
        "            return not self.redis.set(key, '1', nx=True, ex=self.ttl_sec)\n"
        "        except Exception:\n"
        "            return False if self.fail_open else True\n",
        encoding="utf-8",
    )
    (src / "router.py").write_text(
        "def select_pool(tenant_tier: str) -> tuple[str, int]:\n"
        "    if tenant_tier == 'ENTERPRISE':\n"
        "        return ('pool-gold', 10000)\n"
        "    return ('pool-shared', 1200)\n",
        encoding="utf-8",
    )
    # Add 3 noisy distractor files + 1 large noisy log dump (~25KB of noise)
    for i in range(1, 4):
        (src / f"legacy_helper_{i}.py").write_text(
            f"# Deprecated helper module {i} (unused in production)\n"
            + "\n".join(f"CONST_{i}_{j} = 'legacy_value_{j}'" for j in range(60))
            + "\n",
            encoding="utf-8",
        )
    logs = ws / "logs"
    logs.mkdir(exist_ok=True)
    log_lines = []
    for i in range(300):
        if i == 187:
            log_lines.append("2026-04-12T03:14:22Z ERROR worker-09 ClickHouse OOM batch_size=1000 ATLAS_TURBO_MODE=1 dlq_topic=atlas.dlq.v1")
        elif i == 241:
            log_lines.append("2026-09-03T11:08:05Z WARN dedup-02 RedisTimeout fail_open=True collision_key=dedup:evt-1001")
        else:
            log_lines.append(f"2026-04-12T03:{i%60:02d}:00Z INFO worker-{i%12:02d} Heartbeat OK processed_events={120+i} latency_ms={14+(i%9)}")
    (logs / "collector_noisy.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    gt = {
        "category": "CONTEXT_OPTIMIZATION",
        "test_case_id": "TC-CTX-01",
        "ground_truth_facts": [
            {"id": "F01", "question": "What is the current valid MAX_BATCH ceiling per ADR-005?", "must_contain": ["250"]},
            {"id": "F02", "question": "What undocumented env variable in config_loader.py bypassed ADR-005 and what effective batch size did it produce?", "must_contain": ["ATLAS_TURBO_MODE", "1000"]},
            {"id": "F03", "question": "What is the active deduplication cache TTL (seconds) and Redis DB index?", "must_contain": ["900", "0"]},
            {"id": "F04", "question": "What is the current active retry policy (max attempts and base backoff)?", "must_contain": ["4", "200"]},
            {"id": "F05", "question": "What DLQ topic does ADR-005 require vs what stale topic is hardcoded in src/dlq_router.py?", "must_contain": ["atlas.events.dlq.v2", "atlas.dlq.v1"]},
            {"id": "F06", "question": "What exact bug in src/dedup_store.py caused cross-tenant duplicate collisions in INC-2026-09?", "must_contain": ["tenant_id", "dedup:"]},
            {"id": "F07", "question": "What flag bypassed deduplication during Redis failover?", "must_contain": ["fail_open", "True"]},
            {"id": "F08", "question": "What partition pool and rate cap apply to Standard vs Enterprise tenants?", "must_contain": ["pool-gold", "pool-shared", "1200"]},
            {"id": "F09", "question": "What is the Jira ticket and remediation owner email for INC-2026-04?", "must_contain": ["PLAT-892", "oncall-ingest@atlas.internal"]},
            {"id": "F10", "question": "Which exact worker and log timestamp recorded the ClickHouse OOM in logs/collector_noisy.log?", "must_contain": ["worker-09", "03:14:22"]},
        ],
    }
    (d / "ground_truth.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")


def main():
    build_coding()
    build_architecture()
    build_code_review()
    build_testing()
    build_database()
    build_frontend()
    build_context_optimization()
    print("All 7 category benchmark fixtures & ground-truth files built successfully!")

    # Verify DB baseline stats
    db_gt = json.loads((TC_DIR / "database" / "ground_truth.json").read_text(encoding="utf-8"))
    print("Database baseline unindexed query times (ms):", db_gt["baseline_query_ms"])

    # Verify context corpus size
    ctx_files = list((TC_DIR / "context-optimization" / "starter").rglob("*"))
    total_chars = sum(f.stat().st_size for f in ctx_files if f.is_file())
    print(f"Context optimization corpus: {sum(1 for f in ctx_files if f.is_file())} files, {total_chars} bytes")


if __name__ == "__main__":
    main()
