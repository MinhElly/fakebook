import unittest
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
