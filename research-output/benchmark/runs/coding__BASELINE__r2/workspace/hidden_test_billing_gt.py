import unittest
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
