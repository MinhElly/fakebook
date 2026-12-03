import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineRegression(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    # --- 1. Proration ---
    def test_proration_exact_cycle_days_28_29_30_31(self):
        # 28-day Feb (non-leap)
        p_feb_28 = self.engine.calculate_proration(
            Decimal("28.00"), date(2025, 2, 1), date(2025, 2, 15), date(2025, 2, 1), date(2025, 3, 1)
        )
        self.assertEqual(p_feb_28, Decimal("14.00"))

        # 29-day Feb (leap year)
        p_feb_29 = self.engine.calculate_proration(
            Decimal("29.00"), date(2024, 2, 1), date(2024, 2, 16), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p_feb_29, Decimal("15.00"))

        # 30-day April
        p_apr_30 = self.engine.calculate_proration(
            Decimal("30.00"), date(2026, 4, 1), date(2026, 4, 11), date(2026, 4, 1), date(2026, 5, 1)
        )
        self.assertEqual(p_apr_30, Decimal("10.00"))

        # 31-day January
        p_jan_31 = self.engine.calculate_proration(
            Decimal("31.00"), date(2026, 1, 1), date(2026, 1, 11), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p_jan_31, Decimal("10.00"))

    def test_proration_clamping_to_cycle_bounds(self):
        # Starts before cycle, ends inside cycle
        p1 = self.engine.calculate_proration(
            Decimal("31.00"), date(2025, 12, 20), date(2026, 1, 11), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p1, Decimal("10.00"))

        # Starts inside cycle, ends after cycle
        p2 = self.engine.calculate_proration(
            Decimal("31.00"), date(2026, 1, 21), date(2026, 2, 15), date(2026, 1, 1), date(2026, 2, 1)
        )
        self.assertEqual(p2, Decimal("11.00"))

        # Superset of entire cycle
        p3 = self.engine.calculate_proration(
            Decimal("49.99"), date(2023, 12, 1), date(2024, 4, 1), date(2024, 2, 1), date(2024, 3, 1)
        )
        self.assertEqual(p3, Decimal("49.99"))

    def test_proration_disjoint_and_empty(self):
        cycle_start, cycle_end = date(2026, 3, 1), date(2026, 4, 1)
        # Disjoint before
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 2, 1), date(2026, 2, 28), cycle_start, cycle_end),
            Decimal("0.00"),
        )
        # Touching start boundary (half-open)
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 2, 15), date(2026, 3, 1), cycle_start, cycle_end),
            Decimal("0.00"),
        )
        # Touching end boundary (half-open)
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 4, 1), date(2026, 4, 15), cycle_start, cycle_end),
            Decimal("0.00"),
        )
        # Disjoint after
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 5, 1), date(2026, 5, 10), cycle_start, cycle_end),
            Decimal("0.00"),
        )
        # Inverted dates
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 3, 20), date(2026, 3, 10), cycle_start, cycle_end),
            Decimal("0.00"),
        )
        # Invalid/empty cycle
        self.assertEqual(
            self.engine.calculate_proration(Decimal("30.00"), date(2026, 3, 1), date(2026, 3, 10), date(2026, 3, 1), date(2026, 3, 1)),
            Decimal("0.00"),
        )

    # --- 2. Volume Discount ---
    def test_volume_discount_tiers_and_floor(self):
        # < 10 qty -> 0% even with high subtotal
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("50.00"), 9)]),
            Decimal("0.00"),
        )
        # >= 10 qty but subtotal < 100.00 -> 0%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("9.99"), 10)]),
            Decimal("0.00"),
        )
        # 10 qty, subtotal == 100.00 -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 10)]),
            Decimal("5.00"),
        )
        # 49 qty across multiple items -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([
                LineItem("A", Decimal("2.00"), 20),
                LineItem("B", Decimal("3.00"), 29),
            ]),
            Decimal("6.35"),  # subtotal = 40 + 87 = 127.00; 5% = 6.35
        )
        # 50 qty -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 50)]),
            Decimal("10.00"),
        )
        # 99 qty -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 99)]),
            Decimal("19.80"),
        )
        # 100 qty -> 15%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 100)]),
            Decimal("30.00"),
        )
        # 150 qty but subtotal < 100.00 -> 0%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("0.50"), 150)]),
            Decimal("0.00"),
        )
        # Empty items -> 0%
        self.assertEqual(self.engine.calculate_volume_discount([]), Decimal("0.00"))

    # --- 3. Discounts & Stacking & Cap ---
    def test_discounts_non_stackable_picks_highest(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("P10", "percent", Decimal("10"), stackable=False),
            Coupon("F25", "fixed", Decimal("25"), stackable=False),
            Coupon("P20", "percent", Decimal("20"), stackable=False),
        ]
        # Best non-stackable is F25 (25.00)
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("25.00"))

    def test_discounts_stackable_plus_best_non_stackable_plus_volume(self):
        # 10 items * $20 = $200 subtotal -> 5% volume = $10.00
        items = [LineItem("A", Decimal("20.00"), 10)]
        coupons = [
            Coupon("NS1", "percent", Decimal("10"), stackable=False),  # $20
            Coupon("NS2", "fixed", Decimal("30"), stackable=False),    # $30 (best non-stackable)
            Coupon("ST1", "percent", Decimal("5"), stackable=True),    # $10 (non-compounding on $200)
            Coupon("ST2", "fixed", Decimal("15"), stackable=True),     # $15
        ]
        # Total = 10 + 30 + 10 + 15 = 65.00 <= 200 * 0.50 (100.00)
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("65.00"))

    def test_discounts_capped_at_max_discount_ratio(self):
        items = [LineItem("A", Decimal("2.00"), 100)]  # subtotal 200, volume 30 (15%)
        coupons = [
            Coupon("BIG", "percent", Decimal("40"), stackable=False),  # 80
            Coupon("EXTRA", "fixed", Decimal("25"), stackable=True),   # 25
        ]
        # Raw = 30 + 80 + 25 = 135, capped at 200 * 0.50 = 100.00
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("100.00"))

    def test_discounts_never_exceed_subtotal_even_if_ratio_above_one(self):
        generous = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("HUGE", "fixed", Decimal("100.00"), stackable=False)]
        self.assertEqual(generous.calculate_discounts(Decimal("50.00"), coupons, items), Decimal("50.00"))

    # --- 4. Idempotent Invoice Creation ---
    def test_create_invoice_idempotent_same_payload(self):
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

        # Next new invoice should have seq 2, not 3
        inv3 = self.engine.create_invoice("idem-2", [LineItem("B", Decimal("10.00"), 1)])
        self.assertEqual(inv3.invoice_id, "INV-00002")

    def test_create_invoice_idempotent_none_vs_empty_coupons(self):
        inv1 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("10.00"), 1)], None)
        inv2 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("10.00"), 1)], [])
        self.assertIs(inv1, inv2)

    def test_create_invoice_idempotency_conflict_different_items(self):
        self.engine.create_invoice("idem-conflict-1", [LineItem("A", Decimal("50.00"), 2)])
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-conflict-1", [LineItem("A", Decimal("50.00"), 3)])

    def test_create_invoice_idempotency_conflict_different_coupons(self):
        self.engine.create_invoice(
            "idem-conflict-2",
            [LineItem("A", Decimal("50.00"), 2)],
            [Coupon("C1", "fixed", Decimal("5"))],
        )
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-conflict-2",
                [LineItem("A", Decimal("50.00"), 2)],
                [Coupon("C2", "fixed", Decimal("10"))],
            )

    def test_create_invoice_idempotency_immune_to_caller_mutation(self):
        item = LineItem("A", Decimal("50.00"), 2)
        self.engine.create_invoice("idem-mut", [item])
        item.quantity = 99
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-mut", [item])

    # --- 5. Refunds ---
    def test_refund_full_tax_exact_not_total_times_rate(self):
        inv = self.engine.create_invoice("k-rf1", [LineItem("A", Decimal("100.00"), 1)])
        # total = 110.00, tax_total = 10.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_refund_partial_then_complete_no_penny_drift(self):
        inv = self.engine.create_invoice("k-rf2", [LineItem("A", Decimal("100.00"), 1)])
        # total = 110.00, tax_total = 10.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("73.34"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))

        # Final refund completes exact total -> refunded_tax must be exact 10.00 (not 9.99)
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))

    def test_refund_over_refund_rejected_without_mutation(self):
        inv = self.engine.create_invoice("k-rf3", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        prev_tax = inv.refunded_tax
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))
        # State unchanged after rejected refund
        self.assertEqual(inv.refunded_total, Decimal("60.00"))
        self.assertEqual(inv.refunded_tax, prev_tax)
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        # Complete remaining 50.00, then another 0.01 must fail
        self.engine.refund_invoice(inv.invoice_id, Decimal("50.00"))
        self.assertEqual(inv.status, "REFUNDED")
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.01"))

    def test_refund_non_taxable_invoice_zero_refunded_tax(self):
        inv = self.engine.create_invoice("k-rf4", [LineItem("BOOK", Decimal("40.00"), 1, taxable=False)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("20.00"))
        self.assertEqual(inv.refunded_tax, Decimal("0.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.engine.refund_invoice(inv.invoice_id, Decimal("20.00"))
        self.assertEqual(inv.refunded_tax, Decimal("0.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_refund_zero_raises(self):
        inv = self.engine.create_invoice("k-rf5", [LineItem("A", Decimal("10.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.00"))

    def test_refund_partial_tax_clamped_to_invoice_tax_total(self):
        inv = self.engine.create_invoice("k-rf-clamp", [LineItem("A", Decimal("10.00"), 1)])
        # subtotal=10.00, tax_total=1.00, total=11.00
        # 0.10 * 1.00 / 11.00 = 0.00909... -> rounds to 0.01 each refund
        for _ in range(105):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.10"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("10.50"))
        self.assertEqual(inv.refunded_tax, Decimal("1.00"))
        self.assertLessEqual(inv.refunded_tax, inv.tax_total)

        self.engine.refund_invoice(inv.invoice_id, Decimal("0.50"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("11.00"))
        self.assertEqual(inv.refunded_tax, Decimal("1.00"))

    def test_stackable_percent_coupons_do_not_compound(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("S10", "percent", Decimal("10"), stackable=True),
            Coupon("S20", "percent", Decimal("20"), stackable=True),
        ]
        # Non-compounding: 10 + 20 = 30.00 (compounding would be 28.00)
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("30.00"))

    def test_failed_invoice_does_not_burn_idempotency_key(self):
        with self.assertRaises(ValueError):
            self.engine.create_invoice("k-retry-after-fail", [])
        inv = self.engine.create_invoice("k-retry-after-fail", [LineItem("A", Decimal("25.00"), 1)])
        self.assertEqual(inv.total, Decimal("27.50"))

    def test_end_to_end_volume_coupons_mixed_tax_and_refund(self):
        items = [
            LineItem("A", Decimal("10.00"), 6, taxable=True),   # 60.00
            LineItem("B", Decimal("10.00"), 4, taxable=False),  # 40.00
        ]
        coupons = [Coupon("OFF10", "fixed", Decimal("10.00"), stackable=True)]
        # subtotal=100.00, qty=10 -> volume=5.00, coupon=10.00 -> discount=15.00
        # taxable_after_discount = 60 - 15*0.6 = 51.00 -> tax=5.10 -> total=90.10
        inv = self.engine.create_invoice("k-e2e", items, coupons)
        self.assertEqual(inv.subtotal, Decimal("100.00"))
        self.assertEqual(inv.discount_total, Decimal("15.00"))
        self.assertEqual(inv.tax_total, Decimal("5.10"))
        self.assertEqual(inv.total, Decimal("90.10"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("45.05"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_tax, Decimal("2.55"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("45.05"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("90.10"))
        self.assertEqual(inv.refunded_tax, Decimal("5.10"))


if __name__ == "__main__":
    unittest.main()
