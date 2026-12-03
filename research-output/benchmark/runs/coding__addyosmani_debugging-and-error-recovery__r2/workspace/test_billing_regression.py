import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineRegressions(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    # --- 1. Proration ---
    def test_proration_31_day_month_exact(self):
        # January has 31 days; 15 days out of 31
        charge = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 1),
            date(2026, 1, 16),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(charge, Decimal("15.00"))

    def test_proration_28_day_non_leap_february(self):
        charge = self.engine.calculate_proration(
            Decimal("28.00"),
            date(2026, 2, 1),
            date(2026, 2, 15),
            date(2026, 2, 1),
            date(2026, 3, 1),
        )
        self.assertEqual(charge, Decimal("14.00"))

    def test_proration_29_day_leap_february(self):
        charge = self.engine.calculate_proration(
            Decimal("29.00"),
            date(2024, 2, 1),
            date(2024, 2, 15),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(charge, Decimal("14.00"))

    def test_proration_30_day_month_full_cycle(self):
        charge = self.engine.calculate_proration(
            Decimal("49.99"),
            date(2026, 4, 1),
            date(2026, 5, 1),
            date(2026, 4, 1),
            date(2026, 5, 1),
        )
        self.assertEqual(charge, Decimal("49.99"))

    def test_proration_clamps_to_cycle_bounds(self):
        # Range extends before cycle start and after cycle end
        charge = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2025, 12, 20),
            date(2026, 2, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(charge, Decimal("31.00"))

        # Partial left overlap: [Jan 1, Jan 11) -> 10 / 31
        left = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2025, 12, 25),
            date(2026, 1, 11),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(left, Decimal("10.00"))

        # Partial right overlap: [Jan 21, Feb 1) -> 11 / 31
        right = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 21),
            date(2026, 2, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(right, Decimal("11.00"))

    def test_proration_disjoint_and_inverted_ranges(self):
        # Completely before cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2025, 12, 1),
                date(2026, 1, 1),
                date(2026, 1, 1),
                date(2026, 2, 1),
            ),
            Decimal("0.00"),
        )
        # Completely after cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 2, 1),
                date(2026, 2, 15),
                date(2026, 1, 1),
                date(2026, 2, 1),
            ),
            Decimal("0.00"),
        )
        # Inverted start > end
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 1, 20),
                date(2026, 1, 10),
                date(2026, 1, 1),
                date(2026, 2, 1),
            ),
            Decimal("0.00"),
        )
        # Degenerate cycle (start >= end)
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 1, 1),
                date(2026, 1, 10),
                date(2026, 1, 5),
                date(2026, 1, 5),
            ),
            Decimal("0.00"),
        )

    # --- 2. Volume discount ---
    def test_volume_discount_tiers_and_boundaries(self):
        # < 10 -> 0% even with subtotal >= 100
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("20.00"), 9)]),
            Decimal("0.00"),
        )
        # 10 (across multiple items) -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([
                LineItem("A", Decimal("10.00"), 4),
                LineItem("B", Decimal("10.00"), 6),
            ]),
            Decimal("5.00"),
        )
        # 49 -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 49)]),
            Decimal("24.50"),
        )
        # 50 -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 50)]),
            Decimal("50.00"),
        )
        # 99 -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 99)]),
            Decimal("99.00"),
        )
        # 100 -> 15%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 100)]),
            Decimal("150.00"),
        )

    def test_volume_discount_minimum_order_floor(self):
        # Quantity >= 100 but subtotal < 100.00 -> 0%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("CHEAP", Decimal("0.99"), 100)]),
            Decimal("0.00"),
        )
        # Exactly 100.00 -> applies
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("EXACT", Decimal("1.00"), 100)]),
            Decimal("15.00"),
        )

    # --- 3. Coupon stacking & discount cap ---
    def test_non_stackable_coupons_pick_best_only(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("PCT10", "percent", Decimal("10"), stackable=False),   # $10
            Coupon("FIX25", "fixed", Decimal("25"), stackable=False),     # $25 (best)
            Coupon("PCT20", "percent", Decimal("20"), stackable=False),   # $20
        ]
        self.assertEqual(
            self.engine.calculate_discounts(Decimal("100.00"), coupons, items),
            Decimal("25.00"),
        )

    def test_stackable_combines_with_best_non_stackable_and_volume(self):
        # 10 items * $10 = $100 -> volume discount 5% = $5
        items = [LineItem("A", Decimal("10.00"), 10)]
        coupons = [
            Coupon("NS10", "percent", Decimal("10"), stackable=False),   # $10
            Coupon("NS15", "fixed", Decimal("15"), stackable=False),     # $15 (best non-stackable)
            Coupon("S5PCT", "percent", Decimal("5"), stackable=True),    # $5
            Coupon("S7FIX", "fixed", Decimal("7"), stackable=True),      # $7
        ]
        # Total = 5 (vol) + 15 (best NS) + 5 + 7 = $32.00 (under $50 cap)
        self.assertEqual(
            self.engine.calculate_discounts(Decimal("100.00"), coupons, items),
            Decimal("32.00"),
        )

    def test_discount_capped_at_max_discount_ratio(self):
        # Coupons alone exceeding cap
        items_small = [LineItem("A", Decimal("100.00"), 1)]
        coupons_big = [
            Coupon("BIG40", "percent", Decimal("40"), stackable=False),  # 40
            Coupon("STACK20", "percent", Decimal("20"), stackable=True), # 20 -> raw 60 > 50 cap
        ]
        self.assertEqual(
            self.engine.calculate_discounts(Decimal("100.00"), coupons_big, items_small),
            Decimal("50.00"),
        )

        # Volume + coupons combined exceeding cap
        items = [LineItem("A", Decimal("10.00"), 100)]  # subtotal 1000, vol = 150
        coupons = [
            Coupon("BIG40", "percent", Decimal("40"), stackable=False),  # 400
            Coupon("STACK10", "percent", Decimal("10"), stackable=True), # 100
        ]
        # Raw = 650, max_discount_ratio = 0.50 -> cap 500.00
        self.assertEqual(
            self.engine.calculate_discounts(Decimal("1000.00"), coupons, items),
            Decimal("500.00"),
        )

    def test_discount_never_exceeds_subtotal_even_if_ratio_gt_one(self):
        engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("HUGE", "fixed", Decimal("200.00"), stackable=False)]
        self.assertEqual(
            engine.calculate_discounts(Decimal("50.00"), coupons, items),
            Decimal("50.00"),
        )

    # --- 4. Idempotent invoice creation ---
    def test_create_invoice_idempotent_same_payload_returns_original(self):
        items = [LineItem("A", Decimal("50.00"), 2)]
        coupons = [Coupon("SAVE10", "percent", Decimal("10"))]
        inv1 = self.engine.create_invoice("idem-1", items, coupons)
        inv2 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            [Coupon("SAVE10", "percent", Decimal("10"))],
        )
        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

        # Next new invoice should have sequential ID without skipping
        inv3 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("10.00"), 1)])
        self.assertEqual(inv3.invoice_id, "INV-00002")

    def test_create_invoice_idempotent_none_vs_empty_coupons(self):
        inv1 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("20.00"), 1)], None)
        inv2 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("20.00"), 1)], [])
        self.assertIs(inv1, inv2)

    def test_create_invoice_idempotency_conflict_raises(self):
        self.engine.create_invoice("idem-conflict", [LineItem("A", Decimal("50.00"), 2)])
        # Different quantity
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-conflict", [LineItem("A", Decimal("50.00"), 3)])
        # Different coupon
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-conflict",
                [LineItem("A", Decimal("50.00"), 2)],
                coupons=[Coupon("OFF5", "fixed", Decimal("5"))],
            )
        # Mutating original item object does not corrupt stored payload
        item = LineItem("B", Decimal("30.00"), 1)
        inv = self.engine.create_invoice("idem-mut", [item])
        item.quantity = 99
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-mut", [item])
        # Original payload still matches
        self.assertIs(inv, self.engine.create_invoice("idem-mut", [LineItem("B", Decimal("30.00"), 1)]))

    # --- 5. Refunds ---
    def test_partial_and_full_refunds_no_penny_drift(self):
        inv = self.engine.create_invoice("ref-1", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal 100, tax 10, total 110
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_total, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_total, Decimal("73.34"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        # Final remaining balance: 36.66 -> exact tax_total (10.00), no penny drift!
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

        # Any further refund must raise ValueError
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.01"))

    def test_over_refund_raises_without_mutating_state(self):
        inv = self.engine.create_invoice("ref-over", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))
        # State remains unchanged after failed refund
        self.assertEqual(inv.refunded_total, Decimal("60.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_refund_non_taxable_invoice_tax_is_zero(self):
        inv = self.engine.create_invoice("ref-nt", [LineItem("BOOK", Decimal("40.00"), 1, taxable=False)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("20.00"))
        self.assertEqual(inv.refunded_tax, Decimal("0.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.engine.refund_invoice(inv.invoice_id, Decimal("20.00"))
        self.assertEqual(inv.refunded_tax, Decimal("0.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_refund_tax_clamped_against_rounding_up_drift(self):
        # subtotal 10.00, tax 1.00, total 11.00
        # 0.06 * (1/11) = 0.00545... -> rounds to 0.01 each refund
        inv = self.engine.create_invoice("ref-clamp", [LineItem("A", Decimal("10.00"), 1)])
        for _ in range(105):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.06"))
        self.assertEqual(inv.refunded_total, Decimal("6.30"))
        self.assertEqual(inv.refunded_tax, Decimal("1.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_end_to_end_mixed_invoice_discounts_idempotency_and_refunds(self):
        # 50 items total: 25 taxable @ $4 ($100), 25 non-taxable @ $4 ($100) -> subtotal $200
        # Volume discount: 50 qty -> 10% of $200 = $20
        # Best non-stackable: max(15% of 200 = $30, fixed $25) = $30
        # Stackable: fixed $10
        # Combined raw discount = 20 + 30 + 10 = $60 (under 50% cap = $100)
        # Taxable proportion = 100 / 200 = 0.5 -> allocated discount = $30 -> taxable after discount = $70
        # Tax = 10% of $70 = $7.00
        # Total = 200 - 60 + 7 = $147.00
        items = [
            LineItem("TAXABLE", Decimal("4.00"), 25, taxable=True),
            LineItem("EXEMPT", Decimal("4.00"), 25, taxable=False),
        ]
        coupons = [
            Coupon("NS15", "percent", Decimal("15"), stackable=False),
            Coupon("NS25", "fixed", Decimal("25"), stackable=False),
            Coupon("S10", "fixed", Decimal("10"), stackable=True),
        ]
        inv = self.engine.create_invoice("e2e-1", items, coupons)
        self.assertEqual(inv.subtotal, Decimal("200.00"))
        self.assertEqual(inv.discount_total, Decimal("60.00"))
        self.assertEqual(inv.tax_total, Decimal("7.00"))
        self.assertEqual(inv.total, Decimal("147.00"))

        # Retry with same payload returns exact same invoice
        inv_retry = self.engine.create_invoice("e2e-1", items, coupons)
        self.assertIs(inv, inv_retry)

        # Partial refund of $49.00 (1/3 of $147.00) -> tax = 7 * 49 / 147 = 2.333... -> $2.33
        self.engine.refund_invoice(inv.invoice_id, Decimal("49.00"))
        self.assertEqual(inv.refunded_total, Decimal("49.00"))
        self.assertEqual(inv.refunded_tax, Decimal("2.33"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        # Remaining refund of $98.00 -> exact tax_total $7.00, status REFUNDED
        self.engine.refund_invoice(inv.invoice_id, Decimal("98.00"))
        self.assertEqual(inv.refunded_total, Decimal("147.00"))
        self.assertEqual(inv.refunded_tax, Decimal("7.00"))
        self.assertEqual(inv.status, "REFUNDED")


if __name__ == "__main__":
    unittest.main()
