import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestProration(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_exact_cycle_31_days(self):
        # January 2026 has 31 days; 15 active days -> 31.00 * 15 / 31 = 15.00
        p = self.engine.calculate_proration(
            Decimal("31.00"), date(2026, 1, 1), date(2026, 1, 16), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("15.00"))

    def test_exact_cycle_28_days_non_leap_feb(self):
        # Feb 2025 has 28 days; 14 active days -> 28.00 * 14 / 28 = 14.00
        p = self.engine.calculate_proration(
            Decimal("28.00"), date(2025, 2, 1), date(2025, 2, 15), date(2025, 2, 1), date(2025, 3, 1)
        )
        self.assertEqual(p, Decimal("14.00"))

    def test_exact_cycle_29_days_leap_feb(self):
        # Feb 2024 (leap year) has 29 days; full month -> 29.00, 10 days -> 10.00
        p_full = self.engine.calculate_proration(
            Decimal("29.00"), date(2024, 2, 1), date(2024, 3, 1), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p_full, Decimal("29.00"))
        p_part = self.engine.calculate_proration(
            Decimal("29.00"), date(2024, 2, 10), date(2024, 2, 20), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p_part, Decimal("10.00"))

    def test_exact_cycle_30_days_april(self):
        p = self.engine.calculate_proration(
            Decimal("60.00"), date(2026, 4, 11), date(2026, 4, 21), date(2026, 4, 1), date(2026, 5, 1)
        )
        self.assertEqual(p, Decimal("20.00"))

    def test_clamping_before_and_after_cycle(self):
        # Range extends beyond both bounds of a 31-day cycle -> clamped to full cycle
        p = self.engine.calculate_proration(
            Decimal("100.00"), date(2025, 12, 15), date(2026, 2, 15), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p, Decimal("100.00"))

    def test_clamping_partial_start_overlap(self):
        # Starts before cycle, ends 10 days into 28-day cycle
        p = self.engine.calculate_proration(
            Decimal("28.00"), date(2025, 1, 20), date(2025, 2, 11), date(2025, 2, 1), date(2025, 3, 1)
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_clamping_partial_end_overlap(self):
        # Starts 18 days into 28-day cycle (10 days left), ends after cycle
        p = self.engine.calculate_proration(
            Decimal("28.00"), date(2025, 2, 19), date(2025, 3, 15), date(2025, 2, 1), date(2025, 3, 1)
        )
        self.assertEqual(p, Decimal("10.00"))

    def test_disjoint_before_and_after_cycle(self):
        p_before = self.engine.calculate_proration(
            Decimal("100.00"), date(2025, 12, 1), date(2026, 1, 1), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p_before, Decimal("0.00"))
        p_after = self.engine.calculate_proration(
            Decimal("100.00"), date(2026, 2, 1), date(2026, 2, 20), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p_after, Decimal("0.00"))

    def test_inverted_or_empty_ranges(self):
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("100.00"), date(2026, 1, 20), date(2026, 1, 10), date(2026, 1, 1), date(2026, 2, 1)
            ),
            Decimal("0.00"),
        )
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("100.00"), date(2026, 1, 10), date(2026, 1, 20), date(2026, 2, 1), date(2026, 1, 1)
            ),
            Decimal("0.00"),
        )


class TestVolumeDiscount(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_qty_below_10_no_discount(self):
        items = [LineItem("A", Decimal("50.00"), 9)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_subtotal_below_100_floor(self):
        # qty >= 100, but subtotal = 99.00 < 100.00 -> 0.00
        items = [LineItem("PEN", Decimal("0.99"), 100)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("0.00"))

    def test_tier_10_to_49_five_percent(self):
        # Exact boundary: qty=10, subtotal=100.00 -> 5.00
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 10)]),
            Decimal("5.00"),
        )
        # Upper boundary: qty=49, across multiple line items
        items = [LineItem("A", Decimal("10.00"), 20), LineItem("B", Decimal("10.00"), 29)]
        self.assertEqual(self.engine.calculate_volume_discount(items), Decimal("24.50"))

    def test_tier_50_to_99_ten_percent(self):
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 50)]),
            Decimal("10.00"),
        )
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 99)]),
            Decimal("19.80"),
        )

    def test_tier_100_plus_fifteen_percent(self):
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("1.00"), 100)]),
            Decimal("15.00"),
        )
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.50"), 120)]),
            Decimal("45.00"),
        )


class TestCalculateDiscounts(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    def test_multiple_non_stackable_picks_best_only(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("P10", "percent", Decimal("10"), stackable=False),
            Coupon("F25", "fixed", Decimal("25"), stackable=False),
            Coupon("P20", "percent", Decimal("20"), stackable=False),
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("25.00"))

    def test_best_non_stackable_plus_stackable_plus_volume(self):
        # subtotal = 200.00, qty = 10 -> volume = 5% = 10.00
        # non-stackable: max(15% = 30.00, fixed 20.00) = 30.00
        # stackable: 10% = 20.00 + fixed 15.00 = 35.00
        # total = 10 + 30 + 35 = 75.00 <= cap (100.00)
        items = [LineItem("A", Decimal("20.00"), 10)]
        coupons = [
            Coupon("NS1", "percent", Decimal("15"), stackable=False),
            Coupon("NS2", "fixed", Decimal("20"), stackable=False),
            Coupon("ST1", "percent", Decimal("10"), stackable=True),
            Coupon("ST2", "fixed", Decimal("15"), stackable=True),
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("75.00"))

    def test_cap_at_max_discount_ratio(self):
        # subtotal = 200.00, qty = 100 -> volume = 30.00
        # non-stackable: 40% = 80.00
        # stackable: fixed 30.00
        # raw = 140.00 -> capped at 200 * 0.50 = 100.00
        items = [LineItem("A", Decimal("2.00"), 100)]
        coupons = [
            Coupon("NS", "percent", Decimal("40"), stackable=False),
            Coupon("ST", "fixed", Decimal("30"), stackable=True),
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("100.00"))

    def test_cap_never_exceeds_subtotal_even_if_ratio_above_one(self):
        engine = BillingEngine(max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("HUGE", "fixed", Decimal("120.00"), stackable=False)]
        self.assertEqual(engine.calculate_discounts(Decimal("50.00"), coupons, items), Decimal("50.00"))


class TestIdempotency(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine()

    def test_same_payload_returns_original_invoice(self):
        items1 = [LineItem("A", Decimal("50.00"), 2)]
        coupons1 = [Coupon("SAVE10", "percent", Decimal("10"))]
        inv1 = self.engine.create_invoice("idem-1", items1, coupons1)

        items2 = [LineItem("A", Decimal("50.00"), 2)]
        coupons2 = [Coupon("SAVE10", "percent", Decimal("10"))]
        inv2 = self.engine.create_invoice("idem-1", items2, coupons2)

        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

    def test_none_and_empty_coupons_equivalent(self):
        inv1 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 1)], None)
        inv2 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("50.00"), 1)], [])
        self.assertIs(inv1, inv2)

    def test_different_items_raises_conflict(self):
        self.engine.create_invoice("idem-3", [LineItem("A", Decimal("50.00"), 2)])
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-3", [LineItem("A", Decimal("50.00"), 3)])

    def test_different_coupons_raises_conflict(self):
        self.engine.create_invoice(
            "idem-4",
            [LineItem("A", Decimal("50.00"), 2)],
            [Coupon("SAVE10", "percent", Decimal("10"))],
        )
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-4",
                [LineItem("A", Decimal("50.00"), 2)],
                [Coupon("SAVE20", "percent", Decimal("20"))],
            )
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-4", [LineItem("A", Decimal("50.00"), 2)])

    def test_caller_mutation_does_not_corrupt_idempotency(self):
        items = [LineItem("A", Decimal("50.00"), 2)]
        inv1 = self.engine.create_invoice("idem-5", items)
        items[0].quantity = 99
        items.append(LineItem("B", Decimal("10.00"), 1))
        # Retrying with original values still succeeds
        inv2 = self.engine.create_invoice("idem-5", [LineItem("A", Decimal("50.00"), 2)])
        self.assertIs(inv1, inv2)
        # Retrying with mutated values raises conflict
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-5", items)


class TestRefunds(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"))

    def test_partial_refund_status_and_proportional_tax(self):
        inv = self.engine.create_invoice("r-1", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("55.00"))
        self.assertEqual(inv.refunded_total, Decimal("55.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_multiple_partial_refunds_no_penny_drift(self):
        inv = self.engine.create_invoice("r-2", [LineItem("A", Decimal("100.00"), 1)])
        # total=110.00, tax=10.00; 3 refunds: 36.67, 36.67, 36.66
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

    def test_cumulative_over_refund_raises_without_mutating(self):
        inv = self.engine.create_invoice("r-3", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("80.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("30.01"))
        self.assertEqual(inv.refunded_total, Decimal("80.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

    def test_full_refund_mixed_taxable_exact_tax(self):
        inv = self.engine.create_invoice(
            "r-4",
            [
                LineItem("A", Decimal("50.00"), 1, taxable=True),
                LineItem("B", Decimal("50.00"), 1, taxable=False),
            ],
        )
        # subtotal=100, tax=5, total=105
        self.engine.refund_invoice(inv.invoice_id, Decimal("105.00"))
        self.assertEqual(inv.refunded_total, Decimal("105.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_refund_already_refunded_invoice_raises(self):
        inv = self.engine.create_invoice("r-5", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.01"))

    def test_partial_refund_tax_clamped_to_invoice_tax_total(self):
        # Construct case where rounding upward across partials could exceed tax_total before full refund
        inv = self.engine.create_invoice(
            "r-6",
            [
                LineItem("A", Decimal("0.20"), 1, taxable=True),
                LineItem("B", Decimal("0.08"), 1, taxable=False),
            ],
        )
        # subtotal=0.28, tax=round(0.02)=0.02, total=0.30
        # wait: use tax_rate=0.25 with subtotal=0.08 -> tax=0.02, total=0.10
        engine = BillingEngine(tax_rate=Decimal("0.25"))
        inv2 = engine.create_invoice("r-6b", [LineItem("A", Decimal("0.08"), 1, taxable=True)])
        # subtotal=0.08, tax=0.02, total=0.10
        # 3 partial refunds of 0.03 each: each 0.03 * 0.02 / 0.10 = 0.006 -> 0.01
        engine.refund_invoice(inv2.invoice_id, Decimal("0.03"))
        engine.refund_invoice(inv2.invoice_id, Decimal("0.03"))
        engine.refund_invoice(inv2.invoice_id, Decimal("0.03"))
        self.assertEqual(inv2.refunded_total, Decimal("0.09"))
        self.assertLessEqual(inv2.refunded_tax, inv2.tax_total)
        self.assertEqual(inv2.refunded_tax, Decimal("0.02"))
        self.assertEqual(inv2.status, "PARTIALLY_REFUNDED")

    def test_end_to_end_volume_coupons_mixed_tax_idempotency_and_refund(self):
        items = [
            LineItem("TAXABLE", Decimal("10.00"), 30, taxable=True),      # 300.00
            LineItem("NONTAX", Decimal("10.00"), 20, taxable=False),      # 200.00
        ]
        # subtotal = 500.00, total_qty = 50 -> volume discount 10% = 50.00
        # non-stackable: max(15% = 75.00, fixed 60.00) = 75.00
        # stackable: 5% = 25.00 + fixed 10.00 = 35.00
        # combined = 50 + 75 + 35 = 160.00 <= cap (500 * 0.50 = 250.00)
        coupons = [
            Coupon("NS15", "percent", Decimal("15"), stackable=False),
            Coupon("NS60", "fixed", Decimal("60"), stackable=False),
            Coupon("ST5", "percent", Decimal("5"), stackable=True),
            Coupon("ST10", "fixed", Decimal("10"), stackable=True),
        ]
        inv = self.engine.create_invoice("e2e-1", items, coupons)
        self.assertEqual(inv.subtotal, Decimal("500.00"))
        self.assertEqual(inv.discount_total, Decimal("160.00"))
        # taxable_ratio = 300 / 500 = 0.6 -> taxable_after_discount = 300 - 160 * 0.6 = 204.00
        # tax_total = 20.40, total = 500 - 160 + 20.40 = 360.40
        self.assertEqual(inv.tax_total, Decimal("20.40"))
        self.assertEqual(inv.total, Decimal("360.40"))

        # Partial refund + full remaining refund
        self.engine.refund_invoice(inv.invoice_id, Decimal("100.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_tax, Decimal("5.66"))

        # Idempotent replay returns same invoice object with current state
        inv_replay = self.engine.create_invoice("e2e-1", items, coupons)
        self.assertIs(inv_replay, inv)

        self.engine.refund_invoice(inv.invoice_id, Decimal("260.40"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("360.40"))
        self.assertEqual(inv.refunded_tax, Decimal("20.40"))


if __name__ == "__main__":
    unittest.main()
