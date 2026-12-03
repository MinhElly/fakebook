import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestProrationBugs(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_proration_31_day_cycle_full_month(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 1),
            date(2026, 2, 1),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("31.00"))

    def test_proration_28_day_february(self):
        p = self.engine.calculate_proration(
            Decimal("28.00"),
            date(2025, 2, 1),
            date(2025, 2, 15),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p, Decimal("14.00"))

    def test_proration_29_day_leap_year_february(self):
        p = self.engine.calculate_proration(
            Decimal("29.00"),
            date(2024, 2, 1),
            date(2024, 2, 11),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_proration_30_day_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"),
            date(2026, 4, 1),
            date(2026, 4, 16),
            date(2026, 4, 1),
            date(2026, 5, 1),
        )
        self.assertEqual(p, Decimal("15.00"))

    def test_proration_clamps_before_and_after_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2025, 12, 20),
            date(2026, 2, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("31.00"))

    def test_proration_clamps_partial_overlap_start(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2025, 12, 25),
            date(2026, 1, 11),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_proration_clamps_partial_overlap_end(self):
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 22),
            date(2026, 2, 15),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_proration_disjoint_before_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"),
            date(2025, 12, 1),
            date(2026, 1, 1),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_disjoint_after_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"),
            date(2026, 2, 1),
            date(2026, 2, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_inverted_dates(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"),
            date(2026, 1, 20),
            date(2026, 1, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("0.00"))

    def test_proration_invalid_empty_cycle(self):
        p = self.engine.calculate_proration(
            Decimal("30.00"),
            date(2026, 1, 1),
            date(2026, 1, 10),
            date(2026, 1, 1),
            date(2026, 1, 1),
        )
        self.assertEqual(p, Decimal("0.00"))


class TestVolumeDiscountBugs(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_volume_discount_under_10_is_zero(self):
        items = [LineItem("A", Decimal("20.00"), 9)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_volume_discount_tier_10_to_49_is_5_percent(self):
        items_10 = [LineItem("A", Decimal("10.00"), 10)]
        self.assertEqual(self.engine.calculate_volume_discount(items_10), Decimal("5.00"))
        items_49 = [LineItem("A", Decimal("10.00"), 49)]
        self.assertEqual(self.engine.calculate_volume_discount(items_49), Decimal("24.50"))

    def test_volume_discount_tier_50_to_99_is_10_percent(self):
        items_50 = [LineItem("A", Decimal("2.00"), 50)]
        self.assertEqual(self.engine.calculate_volume_discount(items_50), Decimal("10.00"))
        items_99 = [LineItem("A", Decimal("2.00"), 99)]
        self.assertEqual(self.engine.calculate_volume_discount(items_99), Decimal("19.80"))

    def test_volume_discount_tier_100_plus_is_15_percent(self):
        items_100 = [LineItem("A", Decimal("1.00"), 100)]
        self.assertEqual(self.engine.calculate_volume_discount(items_100), Decimal("15.00"))

    def test_volume_discount_minimum_subtotal_floor(self):
        items_below = [LineItem("A", Decimal("0.99"), 100)]  # subtotal 99.00 < 100.00
        self.assertEqual(self.engine.calculate_volume_discount(items_below), Decimal("0.00"))
        items_99_99 = [LineItem("A", Decimal("9.999"), 10)]  # subtotal 99.99 < 100.00
        self.assertEqual(self.engine.calculate_volume_discount(items_99_99), Decimal("0.00"))

    def test_volume_discount_aggregates_quantity_across_line_items(self):
        items = [
            LineItem("A", Decimal("15.00"), 6),
            LineItem("B", Decimal("5.00"), 4),
        ]  # total qty = 10, subtotal = 110.00 -> 5% = 5.50
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("5.50"))


class TestDiscountStackingAndCapBugs(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_at_most_one_non_stackable_picks_highest(self):
        items = [LineItem("A", Decimal("200.00"), 1)]
        coupons = [
            Coupon("P10", "percent", Decimal("10"), stackable=False),  # 20.00
            Coupon("F25", "fixed", Decimal("25"), stackable=False),    # 25.00 (best)
            Coupon("P5", "percent", Decimal("5"), stackable=False),    # 10.00
        ]
        d = self.engine.calculate_discounts(Decimal("200.00"), coupons, items)
        self.assertEqual(d, Decimal("25.00"))

    def test_best_non_stackable_combines_with_all_stackable_and_volume(self):
        items = [LineItem("A", Decimal("10.00"), 10)]  # subtotal 100.00, vol 5% = 5.00
        coupons = [
            Coupon("NS10", "percent", Decimal("10"), stackable=False),  # 10.00
            Coupon("NS15", "fixed", Decimal("15"), stackable=False),    # 15.00 (best NS)
            Coupon("S5", "percent", Decimal("5"), stackable=True),      # 5.00
            Coupon("S7", "fixed", Decimal("7"), stackable=True),        # 7.00
        ]
        # Total = 5 + 15 + 5 + 7 = 32.00 (<= cap 50.00)
        d = self.engine.calculate_discounts(Decimal("100.00"), coupons, items)
        self.assertEqual(d, Decimal("32.00"))

    def test_total_discount_capped_at_max_discount_ratio(self):
        items = [LineItem("A", Decimal("1.00"), 100)]  # subtotal 100.00, vol 15.00
        coupons = [
            Coupon("NS40", "percent", Decimal("40"), stackable=False),  # 40.00
            Coupon("S20", "fixed", Decimal("20"), stackable=True),      # 20.00
        ]
        # Uncapped = 15 + 40 + 20 = 75.00 (even without vol = 60.00) -> capped at 100 * 0.50 = 50.00
        d = self.engine.calculate_discounts(Decimal("100.00"), coupons, items)
        self.assertEqual(d, Decimal("50.00"))

    def test_volume_plus_coupons_capped_at_max_discount_ratio(self):
        items = [LineItem("A", Decimal("1.00"), 100)]  # subtotal 100.00, vol 15.00
        coupons = [
            Coupon("NS40", "percent", Decimal("40"), stackable=False),  # 40.00
        ]
        # Uncapped = 15 + 40 = 55.00 -> capped at 50.00
        d = self.engine.calculate_discounts(Decimal("100.00"), coupons, items)
        self.assertEqual(d, Decimal("50.00"))

    def test_total_discount_never_exceeds_subtotal_even_if_ratio_over_1(self):
        engine = BillingEngine(max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("BIG", "fixed", Decimal("80"), stackable=False)]
        d = engine.calculate_discounts(Decimal("50.00"), coupons, items)
        self.assertEqual(d, Decimal("50.00"))


class TestIdempotencyBugs(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_same_key_same_payload_returns_original_invoice(self):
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

    def test_same_key_none_vs_empty_coupons_is_same_payload(self):
        inv1 = self.engine.create_invoice("idem-none", [LineItem("A", Decimal("50.00"), 2)], None)
        inv2 = self.engine.create_invoice("idem-none", [LineItem("A", Decimal("50.00"), 2)], [])
        self.assertIs(inv1, inv2)

    def test_same_key_different_items_raises_conflict(self):
        self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 2)])
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 3)])

    def test_same_key_different_coupons_raises_conflict(self):
        self.engine.create_invoice(
            "idem-3",
            [LineItem("A", Decimal("50.00"), 2)],
            [Coupon("SAVE10", "percent", Decimal("10"))],
        )
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-3",
                [LineItem("A", Decimal("50.00"), 2)],
                [Coupon("SAVE20", "percent", Decimal("20"))],
            )

    def test_mutating_caller_objects_does_not_corrupt_idempotency(self):
        item = LineItem("A", Decimal("50.00"), 2)
        inv1 = self.engine.create_invoice("idem-mut", [item])
        item.quantity = 99  # mutate original object after creation
        inv2 = self.engine.create_invoice("idem-mut", [LineItem("A", Decimal("50.00"), 2)])
        self.assertIs(inv1, inv2)
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-mut", [item])


class TestRefundBugs(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"))

    def test_partial_refund_status_and_proportional_tax(self):
        inv = self.engine.create_invoice("r-part", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("55.00"))
        self.assertEqual(inv.refunded_total, Decimal("55.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_multiple_partial_refunds_to_full_no_penny_drift(self):
        inv = self.engine.create_invoice("r-drift", [LineItem("A", Decimal("100.00"), 1)])
        # total=110.00, tax=10.00. Split into 36.67 + 36.67 + 36.66 = 110.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_over_refund_single_and_cumulative_raises(self):
        inv = self.engine.create_invoice("r-over", [LineItem("A", Decimal("100.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("110.01"))
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))
        # Ensure failed refund did not mutate invoice state
        self.assertEqual(inv.refunded_total, Decimal("60.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_refund_on_mixed_taxable_invoice_uses_invoice_tax_ratio(self):
        inv = self.engine.create_invoice(
            "r-mix",
            [
                LineItem("A", Decimal("50.00"), 1, taxable=True),
                LineItem("B", Decimal("50.00"), 1, taxable=False),
            ],
        )
        # subtotal=100, tax=5, total=105
        self.engine.refund_invoice(inv.invoice_id, Decimal("21.00"))  # 20% of 105 -> tax 1.00
        self.assertEqual(inv.refunded_tax, Decimal("1.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_refund_clamps_refunded_tax_to_invoice_tax_total_on_partial(self):
        # tax_rate = 1.50 so tax=0.03, subtotal=0.02, total=0.05
        # each 0.01 refund has proportional tax 0.006 -> rounds to 0.01
        engine = BillingEngine(tax_rate=Decimal("1.50"))
        inv = engine.create_invoice("r-clamp", [LineItem("A", Decimal("0.02"), 1)])
        self.assertEqual(inv.tax_total, Decimal("0.03"))
        self.assertEqual(inv.total, Decimal("0.05"))
        for _ in range(4):
            engine.refund_invoice(inv.invoice_id, Decimal("0.01"))
        self.assertEqual(inv.refunded_total, Decimal("0.04"))
        self.assertEqual(inv.refunded_tax, Decimal("0.03"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")


if __name__ == "__main__":
    unittest.main()
