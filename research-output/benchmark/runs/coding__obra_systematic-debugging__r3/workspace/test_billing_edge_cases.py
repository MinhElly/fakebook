import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestProration(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_proration_31_day_month_partial(self):
        # January 2026 has 31 days; 15 days active out of 31
        p = self.engine.calculate_proration(
            Decimal("31.00"), date(2026, 1, 1), date(2026, 1, 16), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("15.00"))

    def test_proration_28_day_february(self):
        # February 2026 is non-leap (28 days); full cycle
        p = self.engine.calculate_proration(
            Decimal("28.00"), date(2026, 2, 1), date(2026, 3, 1), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("28.00"))

    def test_proration_29_day_leap_february(self):
        # February 2024 is leap year (29 days); 10 days active
        p = self.engine.calculate_proration(
            Decimal("29.00"), date(2024, 2, 10), date(2024, 2, 20), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_proration_30_day_month(self):
        # April 2026 has 30 days
        p = self.engine.calculate_proration(
            Decimal("60.00"), date(2026, 4, 1), date(2026, 4, 16), date(2026, 4, 1), date(2026, 5, 1)
        )
        self.assertEqual(p, Decimal("30.00"))

    def test_proration_clamps_both_sides(self):
        # [start, end) extends before and after [cycle_start, cycle_end)
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 1, 15), date(2026, 3, 15), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("100.00"))

    def test_proration_clamps_start_only(self):
        # Active from Jan 20 to Feb 15 in Feb 2026 (28 days) -> clamped to [Feb 1, Feb 15) = 14 days
        p = self.engine.calculate_proration(
            Decimal("56.00"), date(2026, 1, 20), date(2026, 2, 15), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("28.00"))

    def test_proration_clamps_end_only(self):
        # Active from Feb 15 to Mar 10 in Feb 2026 (28 days) -> clamped to [Feb 15, Mar 1) = 14 days
        p = self.engine.calculate_proration(
            Decimal("56.00"), date(2026, 2, 15), date(2026, 3, 10), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("28.00"))

    def test_proration_disjoint_before_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 1, 1), date(2026, 2, 1), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_disjoint_after_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 3, 1), date(2026, 3, 15), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_start_after_end(self):
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 2, 20), date(2026, 2, 10), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_empty_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 2, 1), date(2026, 2, 10), date(2026, 2, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_rounding_half_up(self):
        # 10.00 * 1 / 28 = 0.35714... -> 0.36; 10.00 * 1 / 200 -> 0.05
        p = self.engine.calculate_proration(
            Decimal("10.00"), date(2026, 2, 1), date(2026, 2, 2), date(2026, 2, 1), date(2026, 3, 1)
        )
        self.assertEqual(p, Decimal("0.36"))


class TestVolumeDiscount(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_qty_below_10_no_discount(self):
        items = [LineItem("A", Decimal("20.00"), 9)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_qty_10_at_100_floor_5_percent(self):
        items = [LineItem("A", Decimal("10.00"), 10)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("5.00"))

    def test_qty_49_across_multiple_items_5_percent(self):
        items = [LineItem("A", Decimal("5.00"), 20), LineItem("B", Decimal("5.00"), 29)]
        # subtotal = 245.00, 5% = 12.25
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("12.25"))

    def test_qty_50_10_percent(self):
        items = [LineItem("A", Decimal("4.00"), 50)]
        # subtotal = 200.00, 10% = 20.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("20.00"))

    def test_qty_99_10_percent(self):
        items = [LineItem("A", Decimal("2.00"), 99)]
        # subtotal = 198.00, 10% = 19.80
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("19.80"))

    def test_qty_100_15_percent(self):
        items = [LineItem("A", Decimal("2.00"), 100)]
        # subtotal = 200.00, 15% = 30.00
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("30.00"))

    def test_subtotal_below_100_floor_no_discount(self):
        # 100 items at $0.99 = $99.00 < $100.00 -> $0.00
        items = [LineItem("A", Decimal("0.99"), 100)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_empty_items_no_discount(self):
        self.assertEqual(self.engine.calculate_volume_discount([]), Decimal("0.00"))


class TestCalculateDiscounts(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_multiple_non_stackable_picks_highest(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("P10", "percent", Decimal("10"), stackable=False),  # 10.00
            Coupon("F25", "fixed", Decimal("25"), stackable=False),    # 25.00 (best)
            Coupon("P20", "percent", Decimal("20"), stackable=False),  # 20.00
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("25.00"))

    def test_best_non_stackable_plus_stackable_and_volume(self):
        # 10 items * $20 = $200 subtotal -> 5% volume = $10
        # Non-stackable: 10% ($20) vs $15 fixed -> best is $20
        # Stackable: 5% ($10) + $5 fixed ($5) = $15
        # Total = 10 + 20 + 15 = $45 (<= 50% of 200 = $100)
        items = [LineItem("A", Decimal("20.00"), 10)]
        coupons = [
            Coupon("NS1", "percent", Decimal("10"), stackable=False),
            Coupon("NS2", "fixed", Decimal("15"), stackable=False),
            Coupon("S1", "percent", Decimal("5"), stackable=True),
            Coupon("S2", "fixed", Decimal("5"), stackable=True),
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("45.00"))

    def test_stackable_percent_coupons_do_not_compound(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("S1", "percent", Decimal("10"), stackable=True),
            Coupon("S2", "percent", Decimal("10"), stackable=True),
        ]
        # 10% of 100 + 10% of 100 = 20.00 (not 19.00)
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("20.00"))

    def test_cap_at_max_discount_ratio(self):
        # 100 items * $2 = $200 -> 15% vol = $30
        # Best non-stackable 40% = $80; stackable $35 -> sum = $145 (even without vol = $115 > $100), capped at 50% of 200 = $100
        items = [LineItem("A", Decimal("2.00"), 100)]
        coupons = [
            Coupon("BIG", "percent", Decimal("40"), stackable=False),
            Coupon("EXTRA", "fixed", Decimal("35"), stackable=True),
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("100.00"))

    def test_cap_never_exceeds_subtotal_even_if_ratio_gt_1(self):
        engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("HUGE", "fixed", Decimal("100.00"), stackable=False)]
        self.assertEqual(engine.calculate_discounts(Decimal("50.00"), coupons, items), Decimal("50.00"))


class TestCreateInvoiceIdempotency(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_same_key_same_payload_returns_original_invoice(self):
        inv1 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("SAVE10", "percent", Decimal("10"))],
        )
        inv2 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("SAVE10", "percent", Decimal("10"))],
        )
        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

    def test_same_key_none_vs_empty_coupons_same_payload(self):
        inv1 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 2)], coupons=None)
        inv2 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 2)], coupons=[])
        self.assertIs(inv1, inv2)

    def test_same_key_different_items_raises_conflict(self):
        self.engine.create_invoice("idem-3", [LineItem("A", Decimal("50.00"), 2)])
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-3", [LineItem("A", Decimal("50.00"), 3)])

    def test_same_key_different_coupons_raises_conflict(self):
        self.engine.create_invoice("idem-4", [LineItem("A", Decimal("50.00"), 2)])
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-4",
                [LineItem("A", Decimal("50.00"), 2)],
                coupons=[Coupon("SAVE10", "percent", Decimal("10"))],
            )

    def test_same_key_mutated_original_item_still_matches_original_snapshot(self):
        item = LineItem("A", Decimal("50.00"), 2)
        inv1 = self.engine.create_invoice("idem-5", [item])
        item.quantity = 999  # mutate caller's object
        inv2 = self.engine.create_invoice("idem-5", [LineItem("A", Decimal("50.00"), 2)])
        self.assertIs(inv1, inv2)

    def test_failed_validation_does_not_poison_idempotency_key(self):
        with self.assertRaises(ValueError):
            self.engine.create_invoice("idem-6", [])
        inv = self.engine.create_invoice("idem-6", [LineItem("A", Decimal("10.00"), 1)])
        self.assertEqual(inv.total, Decimal("11.00"))


class TestRefundInvoice(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_full_refund_exact_tax(self):
        inv = self.engine.create_invoice("r-full", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_partial_refund_status_and_proportional_tax(self):
        inv = self.engine.create_invoice("r-part", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110; refund 55 -> half of tax = 5.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("55.00"))
        self.assertEqual(inv.refunded_total, Decimal("55.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_multiple_partial_refunds_no_penny_drift_on_full(self):
        inv = self.engine.create_invoice("r-drift", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        # Final remaining balance 36.66 -> must reach exact tax_total 10.00, not 9.99
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_cumulative_over_refund_raises(self):
        inv = self.engine.create_invoice("r-over", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))
        # Original refunded amounts unchanged after rejected refund
        self.assertEqual(inv.refunded_total, Decimal("60.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_refund_after_full_refund_raises(self):
        inv = self.engine.create_invoice("r-done", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.01"))

    def test_refund_mixed_taxable_invoice(self):
        inv = self.engine.create_invoice(
            "r-mix",
            [
                LineItem("A", Decimal("50.00"), 1, taxable=True),
                LineItem("B", Decimal("50.00"), 1, taxable=False),
            ],
        )
        # subtotal=100, tax=5, total=105
        # refund 21 (20% of 105) -> 20% of 5 = 1.00 tax
        self.engine.refund_invoice(inv.invoice_id, Decimal("21.00"))
        self.assertEqual(inv.refunded_tax, Decimal("1.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        self.engine.refund_invoice(inv.invoice_id, Decimal("84.00"))
        self.assertEqual(inv.refunded_total, Decimal("105.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_zero_refund_raises(self):
        inv = self.engine.create_invoice("r-zero", [LineItem("A", Decimal("100.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
