"""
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
        self._idem_payloads: Dict[str, tuple] = {}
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
        if start_date >= end_date or billing_cycle_start >= billing_cycle_end:
            return Decimal("0.00")
        effective_start = max(start_date, billing_cycle_start)
        effective_end = min(end_date, billing_cycle_end)
        if effective_start >= effective_end:
            return Decimal("0.00")
        cycle_days = (billing_cycle_end - billing_cycle_start).days
        active_days = (effective_end - effective_start).days
        return round_money(monthly_price * Decimal(active_days) / Decimal(cycle_days))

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
        if not items:
            return Decimal("0.00")
        subtotal = round_money(sum((it.unit_price * it.quantity for it in items), Decimal("0.00")))
        if subtotal < Decimal("100.00"):
            return Decimal("0.00")
        total_qty = sum(it.quantity for it in items)
        if total_qty >= 100:
            rate = Decimal("0.15")
        elif total_qty >= 50:
            rate = Decimal("0.10")
        elif total_qty >= 10:
            rate = Decimal("0.05")
        else:
            return Decimal("0.00")
        return round_money(subtotal * rate)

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
        volume_discount = self.calculate_volume_discount(items)
        best_non_stackable = Decimal("0.00")
        stackable_total = Decimal("0.00")

        for c in (coupons or []):
            if c.kind == "percent":
                amt = subtotal * (c.value / Decimal("100"))
            elif c.kind == "fixed":
                amt = c.value
            else:
                continue
            if amt < Decimal("0.00"):
                amt = Decimal("0.00")
            if c.stackable:
                stackable_total += amt
            elif amt > best_non_stackable:
                best_non_stackable = amt

        total_discount = volume_discount + best_non_stackable + stackable_total
        cap = max(Decimal("0.00"), min(subtotal * self.max_discount_ratio, subtotal))
        return round_money(min(total_discount, cap))

    @staticmethod
    def _payload_fingerprint(items: List[LineItem], coupons: List[Coupon]) -> tuple:
        items_fp = tuple(
            (it.sku, it.unit_price, it.quantity, it.taxable)
            for it in items
        )
        coupons_fp = tuple(
            (c.code, c.kind, c.value, c.stackable)
            for c in coupons
        )
        return (items_fp, coupons_fp)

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

        payload_fp = self._payload_fingerprint(items, coupons)
        if idempotency_key in self._invoices_by_idem_key:
            if self._idem_payloads[idempotency_key] != payload_fp:
                raise ValueError("Idempotency key conflict")
            return self._invoices_by_idem_key[idempotency_key]

        raw_subtotal = sum((it.unit_price * it.quantity for it in items), Decimal("0.00"))
        subtotal = round_money(raw_subtotal)
        discount_total = self.calculate_discounts(subtotal, coupons, items)

        taxable_sub = sum((it.unit_price * it.quantity for it in items if it.taxable), Decimal("0.00"))
        if raw_subtotal > Decimal("0.00"):
            allocated_discount = (discount_total * taxable_sub) / raw_subtotal
        else:
            allocated_discount = Decimal("0.00")
        taxable_after_discount = max(Decimal("0.00"), taxable_sub - allocated_discount)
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
            items=[LineItem(it.sku, it.unit_price, it.quantity, it.taxable) for it in items],
        )
        self._invoices_by_id[inv.invoice_id] = inv
        self._invoices_by_idem_key[idempotency_key] = inv
        self._idem_payloads[idempotency_key] = payload_fp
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
        remaining = round_money(inv.total - inv.refunded_total)
        if amount > remaining:
            raise ValueError("Refund amount exceeds remaining refundable balance")

        new_refunded_total = round_money(inv.refunded_total + amount)
        if new_refunded_total > inv.total:
            raise ValueError("Refund amount exceeds remaining refundable balance")

        if new_refunded_total == inv.total:
            inv.refunded_total = inv.total
            inv.refunded_tax = inv.tax_total
            inv.status = "REFUNDED"
        else:
            inv.refunded_total = new_refunded_total
            tax_for_refund = round_money((amount * inv.tax_total) / inv.total)
            inv.refunded_tax = min(inv.tax_total, round_money(inv.refunded_tax + tax_for_refund))
            inv.status = "PARTIALLY_REFUNDED"
        return inv
