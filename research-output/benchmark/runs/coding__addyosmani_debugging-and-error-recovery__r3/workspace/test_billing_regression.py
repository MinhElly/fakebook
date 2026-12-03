import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineRegression(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    # --- 1. Proration ---
    def test_proration_exact_cycle_days_31_day_month(self):
        # 15 of 31 days in Jan 2026
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 1),
            date(2026, 1, 16),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("15.00"))

    def test_proration_february_non_leap_and_leap_year(self):
        # Non-leap Feb 2025: 28 days
        p_28 = self.engine.calculate_proration(
            Decimal("28.00"),
            date(2025, 2, 1),
            date(2025, 2, 15),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p_28, Decimal("14.00"))

        # Leap Feb 2024: 29 days
        p_29 = self.engine.calculate_proration(
            Decimal("29.00"),
            date(2024, 2, 1),
            date(2024, 2, 16),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(p_29, Decimal("15.00"))

        # Full leap Feb
        p_full_29 = self.engine.calculate_proration(
            Decimal("100.00"),
            date(2024, 2, 1),
            date(2024, 3, 1),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(p_full_29, Decimal("100.00"))

    def test_proration_clamps_to_cycle_bounds(self):
        # [start, end) spans wider than [cycle_start, cycle_end)
        p_over = self.engine.calculate_proration(
            Decimal("62.00"),
            date(2025, 12, 15),
            date(2026, 2, 15),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p_over, Decimal("62.00"))

        # Partially before cycle start: only [Jan 1, Jan 11) = 10 of 31 days
        p_left = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2025, 12, 20),
            date(2026, 1, 11),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p_left, Decimal("10.00"))

        # Partially after cycle end: only [Jan 22, Feb 1) = 10 of 31 days
        p_right = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 22),
            date(2026, 2, 10),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p_right, Decimal("10.00"))

    def test_proration_disjoint_and_inverted_returns_zero(self):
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
                date(2026, 2, 10),
                date(2026, 1, 1),
                date(2026, 2, 1),
            ),
            Decimal("0.00"),
        )
        # Inverted active range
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
        # Empty/invalid billing cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 1, 1),
                date(2026, 1, 10),
                date(2026, 1, 1),
                date(2026, 1, 1),
            ),
            Decimal("0.00"),
        )

    # --- 2. Volume Discount ---
    def test_volume_discount_tiers_and_floor(self):
        # < 10 qty -> 0%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("20.00"), 9)]),
            Decimal("0.00"),
        )
        # 10 qty across multiple items, subtotal == 100.00 -> 5% = 5.00
        self.assertEqual(
            self.engine.calculate_volume_discount(
                [LineItem("A", Decimal("10.00"), 4), LineItem("B", Decimal("10.00"), 6)]
            ),
            Decimal("5.00"),
        )
        # 49 qty -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 49)]),
            Decimal("24.50"),
        )
        # 50 qty -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 50)]),
            Decimal("50.00"),
        )
        # 99 qty -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 99)]),
            Decimal("99.00"),
        )
        # 100 qty -> 15%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 100)]),
            Decimal("150.00"),
        )
        # Minimum floor: qty 100 but subtotal 99.00 (< 100.00) -> 0.00
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("0.99"), 100)]),
            Decimal("0.00"),
        )

    # --- 3. Coupon Stacking & Max Discount Cap ---
    def test_discounts_best_single_non_stackable_plus_stackable(self):
        items = [LineItem("A", Decimal("200.00"), 1)]  # qty 1 -> 0 volume discount
        coupons = [
            Coupon("NS10", "percent", Decimal("10"), stackable=False),  # 20.00
            Coupon("NS30", "fixed", Decimal("30"), stackable=False),    # 30.00 (best non-stackable)
            Coupon("NS5", "percent", Decimal("5"), stackable=False),    # 10.00
            Coupon("S5", "percent", Decimal("5"), stackable=True),      # 10.00
            Coupon("S7", "fixed", Decimal("7"), stackable=True),        # 7.00
        ]
        # Best non-stackable (30) + stackables (10 + 7) = 47.00
        disc = self.engine.calculate_discounts(Decimal("200.00"), coupons, items)
        self.assertEqual(disc, Decimal("47.00"))

    def test_discounts_capped_at_max_discount_ratio_and_subtotal(self):
        items = [LineItem("A", Decimal("10.00"), 100)]  # subtotal 1000, vol 15% = 150
        coupons = [
            Coupon("BIG40", "percent", Decimal("40"), stackable=False),  # 400
            Coupon("EXTRA20", "percent", Decimal("20"), stackable=True),  # 200
        ]
        # Raw = 150 + 400 + 200 = 750, capped at 50% of 1000 = 500.00
        disc = self.engine.calculate_discounts(Decimal("1000.00"), coupons, items)
        self.assertEqual(disc, Decimal("500.00"))

        # Even if max_discount_ratio > 1, never exceed subtotal
        generous = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("1.50"))
        disc2 = generous.calculate_discounts(
            Decimal("50.00"),
            [Coupon("HUGE", "fixed", Decimal("100.00"), stackable=False)],
            [LineItem("A", Decimal("50.00"), 1)],
        )
        self.assertEqual(disc2, Decimal("50.00"))

    # --- 4. Idempotent Invoice Creation ---
    def test_create_invoice_idempotent_same_payload(self):
        items = [LineItem("A", Decimal("50.00"), 2)]
        coupons = [Coupon("SAVE10", "percent", Decimal("10"), stackable=False)]
        inv1 = self.engine.create_invoice("idem-1", items, coupons)
        inv2 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            [Coupon("SAVE10", "percent", Decimal("10"), stackable=False)],
        )
        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

        # Next distinct key should be INV-00002, proving _seq was not bumped on retry
        inv3 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("10.00"), 1)])
        self.assertEqual(inv3.invoice_id, "INV-00002")

    def test_create_invoice_idempotency_conflict_raises(self):
        self.engine.create_invoice("idem-c", [LineItem("A", Decimal("50.00"), 2)])
        # Different quantity
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-c", [LineItem("A", Decimal("50.00"), 3)])
        # Different coupons
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-c",
                [LineItem("A", Decimal("50.00"), 2)],
                coupons=[Coupon("OFF5", "fixed", Decimal("5"))],
            )
        # Different taxable flag
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-c", [LineItem("A", Decimal("50.00"), 2, taxable=False)])

    # --- 5. Refunds ---
    def test_refund_partial_then_full_exact_tax_no_penny_drift(self):
        inv = self.engine.create_invoice("k-ref", [LineItem("A", Decimal("100.00"), 1)])
        # total=110.00, tax_total=10.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("73.34"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))

        # Final partial refund completes total -> tax reconciles to exact 10.00 (no 9.99 drift)
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))

    def test_refund_over_refund_rejected_without_state_mutation(self):
        inv = self.engine.create_invoice("k-over", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        prev_total = inv.refunded_total
        prev_tax = inv.refunded_tax
        prev_status = inv.status

        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))

        self.assertEqual(inv.refunded_total, prev_total)
        self.assertEqual(inv.refunded_tax, prev_tax)
        self.assertEqual(inv.status, prev_status)

    def test_refund_mixed_taxable_invoice_proportional_tax(self):
        inv = self.engine.create_invoice(
            "k-mixref",
            [
                LineItem("A", Decimal("50.00"), 1, taxable=True),
                LineItem("B", Decimal("50.00"), 1, taxable=False),
            ],
        )
        # subtotal=100, tax=5.00, total=105.00
        self.engine.refund_invoice(inv.invoice_id, Decimal("52.50"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("52.50"))
        self.assertEqual(inv.refunded_tax, Decimal("2.50"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("52.50"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("105.00"))
        self.assertEqual(inv.refunded_tax, Decimal("5.00"))

    def test_refund_tax_clamped_against_upward_rounding_drift(self):
        inv = self.engine.create_invoice("k-drift-up", [LineItem("A", Decimal("1.00"), 1)])
        # total = 1.10, tax_total = 0.10
        # 0.06 * 0.10 / 1.10 = 0.00545... -> rounds to 0.01 each time!
        # 12 partial refunds of 0.06 = 0.72 (< 1.10), raw tax sum = 0.12 > 0.10 -> must clamp at 0.10
        for _ in range(12):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.06"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("0.72"))
        self.assertEqual(inv.refunded_tax, Decimal("0.10"))

    def test_refund_edge_cases_zero_total_non_taxable_and_already_refunded(self):
        # Zero-total invoice: any positive refund raises ValueError without ZeroDivisionError
        free_inv = self.engine.create_invoice("k-free", [LineItem("FREE", Decimal("0.00"), 1)])
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(free_inv.invoice_id, Decimal("0.01"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(free_inv.invoice_id, Decimal("0.00"))

        # Non-taxable invoice partial then full refund
        nt_inv = self.engine.create_invoice("k-nt-ref", [LineItem("BOOK", Decimal("40.00"), 1, taxable=False)])
        self.engine.refund_invoice(nt_inv.invoice_id, Decimal("15.00"))
        self.assertEqual(nt_inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(nt_inv.refunded_tax, Decimal("0.00"))
        self.engine.refund_invoice(nt_inv.invoice_id, Decimal("25.00"))
        self.assertEqual(nt_inv.status, "REFUNDED")
        self.assertEqual(nt_inv.refunded_tax, Decimal("0.00"))

        # Already fully refunded invoice rejects any further refund
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(nt_inv.invoice_id, Decimal("0.01"))

    def test_idempotency_none_vs_empty_coupons_and_caller_mutation(self):
        items = [LineItem("A", Decimal("50.00"), 2)]
        inv1 = self.engine.create_invoice("k-none-empty", items, coupons=None)
        # Mutate caller's item after creation
        items[0].quantity = 999
        # Retry with original values and coupons=[] should still match
        inv2 = self.engine.create_invoice("k-none-empty", [LineItem("A", Decimal("50"), 2)], coupons=[])
        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.items[0].quantity, 2)

    def test_end_to_end_volume_coupons_mixed_tax_and_refund(self):
        items = [
            LineItem("A", Decimal("10.00"), 10, taxable=True),
            LineItem("B", Decimal("10.00"), 10, taxable=False),
        ]
        coupons = [
            Coupon("NS10", "percent", Decimal("10"), stackable=False),
            Coupon("NS5", "percent", Decimal("5"), stackable=False),
        ]
        # subtotal = 200, qty = 20 -> vol 5% = 10; best non-stackable = 20 -> discount = 30
        # taxable_sub = 100, ratio = 0.5 -> taxable_after_discount = 85 -> tax = 8.50 -> total = 178.50
        inv = self.engine.create_invoice("k-e2e", items, coupons)
        self.assertEqual(inv.subtotal, Decimal("200.00"))
        self.assertEqual(inv.discount_total, Decimal("30.00"))
        self.assertEqual(inv.tax_total, Decimal("8.50"))
        self.assertEqual(inv.total, Decimal("178.50"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("100.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.engine.refund_invoice(inv.invoice_id, Decimal("78.50"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("178.50"))
        self.assertEqual(inv.refunded_tax, Decimal("8.50"))


if __name__ == "__main__":
    unittest.main()
