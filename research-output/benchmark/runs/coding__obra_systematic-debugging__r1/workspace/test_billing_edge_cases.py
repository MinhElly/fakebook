import unittest
from datetime import date
from decimal import Decimal
from billing_engine import BillingEngine, Coupon, LineItem


class TestBillingEngineEdgeCases(unittest.TestCase):
    def setUp(self):
        self.engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("0.50"))

    # --- 1. calculate_proration ---
    def test_proration_31_day_month_exact(self):
        # January has 31 days; 15 days out of 31 of $31.00 = $15.00
        p = self.engine.calculate_proration(
            Decimal("31.00"),
            date(2026, 1, 1),
            date(2026, 1, 16),
            date(2026, 1, 1),
            date(2026, 2, 1),
        )
        self.assertEqual(p, Decimal("15.00"))

    def test_proration_28_day_february_non_leap(self):
        # Feb 2025 has 28 days; 14 days = half
        p = self.engine.calculate_proration(
            Decimal("28.00"),
            date(2025, 2, 1),
            date(2025, 2, 15),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p, Decimal("14.00"))

    def test_proration_29_day_february_leap_year(self):
        # Feb 2024 has 29 days; full cycle = full monthly price
        p = self.engine.calculate_proration(
            Decimal("29.00"),
            date(2024, 2, 1),
            date(2024, 3, 1),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(p, Decimal("29.00"))
        # 10 days in 29-day leap Feb
        p2 = self.engine.calculate_proration(
            Decimal("29.00"),
            date(2024, 2, 10),
            date(2024, 2, 20),
            date(2024, 2, 1),
            date(2024, 3, 1),
        )
        self.assertEqual(p2, Decimal("10.00"))

    def test_proration_30_day_month(self):
        # April has 30 days
        p = self.engine.calculate_proration(
            Decimal("60.00"),
            date(2026, 4, 1),
            date(2026, 4, 11),
            date(2026, 4, 1),
            date(2026, 5, 1),
        )
        self.assertEqual(p, Decimal("20.00"))

    def test_proration_clamps_to_cycle_bounds(self):
        # Extends before and after Feb 2025 (28 days) -> clamped to full cycle
        p = self.engine.calculate_proration(
            Decimal("50.00"),
            date(2025, 1, 15),
            date(2025, 3, 15),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p, Decimal("50.00"))

        # Clamps left side only: [Jan 20, Feb 15) within [Feb 1, Mar 1) -> 14/28
        p_left = self.engine.calculate_proration(
            Decimal("56.00"),
            date(2025, 1, 20),
            date(2025, 2, 15),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p_left, Decimal("28.00"))

        # Clamps right side only: [Feb 15, Mar 10) within [Feb 1, Mar 1) -> 14/28
        p_right = self.engine.calculate_proration(
            Decimal("56.00"),
            date(2025, 2, 15),
            date(2025, 3, 10),
            date(2025, 2, 1),
            date(2025, 3, 1),
        )
        self.assertEqual(p_right, Decimal("28.00"))

    def test_proration_disjoint_and_inverted_ranges(self):
        # Disjoint before cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 1, 1),
                date(2026, 2, 1),
                date(2026, 2, 1),
                date(2026, 3, 1),
            ),
            Decimal("0.00"),
        )
        # Disjoint after cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 3, 1),
                date(2026, 3, 15),
                date(2026, 2, 1),
                date(2026, 3, 1),
            ),
            Decimal("0.00"),
        )
        # Inverted start > end
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 2, 20),
                date(2026, 2, 10),
                date(2026, 2, 1),
                date(2026, 3, 1),
            ),
            Decimal("0.00"),
        )
        # Empty/invalid cycle
        self.assertEqual(
            self.engine.calculate_proration(
                Decimal("30.00"),
                date(2026, 2, 1),
                date(2026, 2, 10),
                date(2026, 2, 1),
                date(2026, 2, 1),
            ),
            Decimal("0.00"),
        )

    # --- 2. calculate_volume_discount ---
    def test_volume_discount_tiers_and_floor(self):
        # qty < 10 -> 0% even with subtotal >= 100
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("20.00"), 9)]),
            Decimal("0.00"),
        )
        # qty == 10, subtotal < 100 -> 0% (floor)
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("9.99"), 10)]),
            Decimal("0.00"),
        )
        # qty == 10, subtotal == 100.00 -> 5% = 5.00
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("10.00"), 10)]),
            Decimal("5.00"),
        )
        # qty == 49 across multiple items -> 5%
        self.assertEqual(
            self.engine.calculate_volume_discount([
                LineItem("A", Decimal("2.00"), 25),
                LineItem("B", Decimal("3.00"), 24),
            ]),
            Decimal("6.10"),  # subtotal = 50 + 72 = 122.00; 5% = 6.10
        )
        # qty == 50, subtotal < 100 -> 0% (floor still applies)
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("1.50"), 50)]),
            Decimal("0.00"),
        )
        # qty == 50, subtotal == 100.00 -> 10% = 10.00
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 50)]),
            Decimal("10.00"),
        )
        # qty == 99 -> 10%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 99)]),
            Decimal("19.80"),
        )
        # qty == 100, subtotal < 100 -> 0%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("0.99"), 100)]),
            Decimal("0.00"),
        )
        # qty == 100, subtotal == 100.00 -> 15% = 15.00
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("1.00"), 100)]),
            Decimal("15.00"),
        )
        # qty == 150 -> 15%
        self.assertEqual(
            self.engine.calculate_volume_discount([LineItem("A", Decimal("2.00"), 150)]),
            Decimal("45.00"),
        )

    # --- 3. calculate_discounts ---
    def test_discounts_non_stackable_picks_best_only(self):
        items = [LineItem("A", Decimal("100.00"), 1)]
        coupons = [
            Coupon("P10", "percent", Decimal("10"), stackable=False),  # $10
            Coupon("F25", "fixed", Decimal("25"), stackable=False),    # $25 (best)
            Coupon("P20", "percent", Decimal("20"), stackable=False),  # $20
        ]
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("25.00"))

    def test_discounts_stackable_combines_with_best_non_stackable_and_volume(self):
        # 10 items x $20 = $200 subtotal -> 5% volume = $10
        items = [LineItem("A", Decimal("20.00"), 10)]
        coupons = [
            Coupon("NS1", "percent", Decimal("10"), stackable=False),  # $20
            Coupon("NS2", "fixed", Decimal("15"), stackable=False),    # $15
            Coupon("ST1", "percent", Decimal("5"), stackable=True),    # $10 (non-compounding on $200)
            Coupon("ST2", "fixed", Decimal("5"), stackable=True),      # $5
        ]
        # volume ($10) + best non-stackable ($20) + stackables ($10 + $5) = $45 <= cap ($100)
        self.assertEqual(self.engine.calculate_discounts(Decimal("200.00"), coupons, items), Decimal("45.00"))

    def test_discounts_capped_at_max_discount_ratio(self):
        items = [LineItem("A", Decimal("1.00"), 100)]  # subtotal 100, volume 15% = $15
        coupons = [
            Coupon("NS", "percent", Decimal("30"), stackable=False),  # $30
            Coupon("ST", "fixed", Decimal("20"), stackable=True),     # $20
        ]
        # Raw total = 15 + 30 + 20 = 65; cap = 100 * 0.50 = 50.00
        self.assertEqual(self.engine.calculate_discounts(Decimal("100.00"), coupons, items), Decimal("50.00"))

    def test_discounts_never_exceed_subtotal_even_if_ratio_above_1(self):
        engine = BillingEngine(tax_rate=Decimal("0.10"), max_discount_ratio=Decimal("1.50"))
        items = [LineItem("A", Decimal("50.00"), 1)]
        coupons = [Coupon("BIG", "fixed", Decimal("100.00"), stackable=False)]
        self.assertEqual(engine.calculate_discounts(Decimal("50.00"), coupons, items), Decimal("50.00"))

    # --- 4. create_invoice idempotency ---
    def test_idempotency_same_payload_returns_original_invoice(self):
        inv1 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
        )
        inv2 = self.engine.create_invoice(
            "idem-1",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
        )
        self.assertIs(inv1, inv2)
        self.assertEqual(inv1.invoice_id, inv2.invoice_id)

        # Next new invoice should have sequential ID without skipping numbers
        inv3 = self.engine.create_invoice("idem-2", [LineItem("A", Decimal("10.00"), 1)])
        self.assertEqual(inv1.invoice_id, "INV-00001")
        self.assertEqual(inv3.invoice_id, "INV-00002")

    def test_idempotency_different_payload_raises_conflict(self):
        inv1 = self.engine.create_invoice(
            "idem-conflict",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
        )
        # Different quantity
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-conflict",
                [LineItem("A", Decimal("50.00"), 3)],
                coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
            )
        # Different coupon
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-conflict",
                [LineItem("A", Decimal("50.00"), 2)],
                coupons=[Coupon("C2", "fixed", Decimal("5.00"))],
            )
        # Different taxable flag
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice(
                "idem-conflict",
                [LineItem("A", Decimal("50.00"), 2, taxable=False)],
                coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
            )
        # Original still intact
        inv_again = self.engine.create_invoice(
            "idem-conflict",
            [LineItem("A", Decimal("50.00"), 2)],
            coupons=[Coupon("C1", "fixed", Decimal("5.00"))],
        )
        self.assertIs(inv1, inv_again)

    def test_idempotency_none_vs_empty_coupons_same_payload(self):
        inv1 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("10.00"), 1)], coupons=None)
        inv2 = self.engine.create_invoice("idem-empty-c", [LineItem("A", Decimal("10.00"), 1)], coupons=[])
        self.assertIs(inv1, inv2)

    def test_idempotency_unaffected_by_external_mutation(self):
        item = LineItem("A", Decimal("50.00"), 2)
        inv1 = self.engine.create_invoice("idem-mut", [item])
        item.quantity = 999
        with self.assertRaisesRegex(ValueError, "Idempotency key conflict"):
            self.engine.create_invoice("idem-mut", [item])
        inv2 = self.engine.create_invoice("idem-mut", [LineItem("A", Decimal("50.00"), 2)])
        self.assertIs(inv1, inv2)

    # --- 5. refund_invoice ---
    def test_full_refund_exact_tax(self):
        inv = self.engine.create_invoice("r-full", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("110.00"))
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))
        self.assertEqual(inv.status, "REFUNDED")

    def test_partial_refund_status_and_proportional_tax_and_no_penny_drift(self):
        inv = self.engine.create_invoice("r-part", [LineItem("A", Decimal("100.00"), 1)])
        # subtotal=100, tax=10, total=110
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("36.67"))
        self.assertEqual(inv.refunded_tax, Decimal("3.33"))

        self.engine.refund_invoice(inv.invoice_id, Decimal("36.67"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("73.34"))
        self.assertEqual(inv.refunded_tax, Decimal("6.66"))

        # Final partial refund brings total to 110.00 -> exact tax 10.00, no penny drift!
        self.engine.refund_invoice(inv.invoice_id, Decimal("36.66"))
        self.assertEqual(inv.status, "REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("110.00"))
        self.assertEqual(inv.refunded_tax, Decimal("10.00"))

    def test_over_refund_raises_without_mutating_state(self):
        inv = self.engine.create_invoice("r-over", [LineItem("A", Decimal("100.00"), 1)])
        self.engine.refund_invoice(inv.invoice_id, Decimal("60.00"))
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("50.01"))
        # State must remain unchanged after failed over-refund
        self.assertEqual(inv.refunded_total, Decimal("60.00"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")

        # Refund exact remaining
        self.engine.refund_invoice(inv.invoice_id, Decimal("50.00"))
        self.assertEqual(inv.status, "REFUNDED")
        # Any further refund raises
        with self.assertRaises(ValueError):
            self.engine.refund_invoice(inv.invoice_id, Decimal("0.01"))

    def test_partial_refund_tax_clamped_never_exceeds_tax_total(self):
        engine = BillingEngine(tax_rate=Decimal("0.07"))
        inv = engine.create_invoice("r-clamp", [LineItem("A", Decimal("10.00"), 1)])
        # tax_total = 0.70, total = 10.70
        # Each 0.08 refund has 0.08 * 0.70 / 10.70 = 0.00523... -> rounds to 0.01
        for _ in range(80):
            engine.refund_invoice(inv.invoice_id, Decimal("0.08"))
        self.assertEqual(inv.status, "PARTIALLY_REFUNDED")
        self.assertEqual(inv.refunded_total, Decimal("6.40"))
        self.assertEqual(inv.refunded_tax, Decimal("0.70"))  # Clamped at invoice.tax_total


if __name__ == "__main__":
    unittest.main()
