"""
Double-Entry Ledger & Token-Bucket Rate Limiter.
Clean reference implementation under test.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional


def q2(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class TokenBucketRateLimiter:
    def __init__(self, capacity: int, refill_rate_per_sec: float):
        if capacity <= 0 or refill_rate_per_sec <= 0:
            raise ValueError("capacity and refill_rate_per_sec must be positive")
        self.capacity = float(capacity)
        self.refill_rate = float(refill_rate_per_sec)
        self._buckets: Dict[str, tuple[float, float]] = {}

    def allow(self, key: str, now_sec: float, cost: int = 1) -> bool:
        if cost <= 0:
            raise ValueError("cost must be positive")
        if cost > self.capacity:
            return False
        if key not in self._buckets:
            tokens = self.capacity
            last_ts = now_sec
        else:
            tokens, last_ts = self._buckets[key]
            elapsed = max(0.0, now_sec - last_ts)
            tokens = min(self.capacity, tokens + elapsed * self.refill_rate)
            last_ts = now_sec
        if tokens >= cost:
            self._buckets[key] = (tokens - cost, last_ts)
            return True
        self._buckets[key] = (tokens, last_ts)
        return False


@dataclass
class TransferReceipt:
    transfer_id: str
    from_account: str
    to_account: str
    amount: Decimal
    fee: Decimal


class LedgerService:
    """
    Double-entry ledger with tiered fees, overdraft protection, and idempotent transfer_id.
    Fee tiers:
      - amount < 100.00 -> fee = 0.00
      - 100.00 <= amount < 1000.00 -> fee = 1% of amount (rounded HALF_UP)
      - amount >= 1000.00 -> fee = 0.5% of amount, capped at 25.00
    Sender pays amount + fee; receiver gets amount; "FEE_VAULT" gets fee.
    """
    def __init__(self, fee_vault: str = "FEE_VAULT"):
        self.fee_vault = fee_vault
        self.balances: Dict[str, Decimal] = {fee_vault: Decimal("0.00")}
        self.receipts: Dict[str, TransferReceipt] = {}
        self.entries: List[tuple[str, str, Decimal]] = []

    def create_account(self, account_id: str, initial_balance: Decimal = Decimal("0.00")) -> None:
        if not account_id or account_id in self.balances:
            raise ValueError("Invalid or duplicate account_id")
        if initial_balance < Decimal("0.00"):
            raise ValueError("Initial balance cannot be negative")
        self.balances[account_id] = q2(initial_balance)

    def calculate_fee(self, amount: Decimal) -> Decimal:
        if amount <= Decimal("0.00"):
            raise ValueError("Amount must be positive")
        if amount < Decimal("100.00"):
            return Decimal("0.00")
        if amount < Decimal("1000.00"):
            return q2(amount * Decimal("0.01"))
        return min(Decimal("25.00"), q2(amount * Decimal("0.005")))

    def transfer(self, transfer_id: str, from_acct: str, to_acct: str, amount: Decimal) -> TransferReceipt:
        if not transfer_id:
            raise ValueError("transfer_id required")
        if from_acct == to_acct:
            raise ValueError("Cannot transfer to same account")
        if from_acct not in self.balances or to_acct not in self.balances:
            raise KeyError("Account does not exist")
        if amount <= Decimal("0.00"):
            raise ValueError("Amount must be positive")

        if transfer_id in self.receipts:
            existing = self.receipts[transfer_id]
            if (existing.from_account, existing.to_account, existing.amount) != (from_acct, to_acct, q2(amount)):
                raise ValueError("Idempotency conflict for transfer_id")
            return existing

        amt = q2(amount)
        fee = self.calculate_fee(amt)
        total_debit = amt + fee
        if self.balances[from_acct] < total_debit:
            raise ValueError("Insufficient funds")

        # Atomic state update (double-entry invariant: sum of all balances stays constant)
        self.balances[from_acct] = q2(self.balances[from_acct] - total_debit)
        self.balances[to_acct] = q2(self.balances[to_acct] + amt)
        self.balances[self.fee_vault] = q2(self.balances[self.fee_vault] + fee)

        receipt = TransferReceipt(transfer_id, from_acct, to_acct, amt, fee)
        self.receipts[transfer_id] = receipt
        self.entries.append((transfer_id, from_acct, -total_debit))
        self.entries.append((transfer_id, to_acct, amt))
        if fee > Decimal("0.00"):
            self.entries.append((transfer_id, self.fee_vault, fee))
        return receipt

    def total_system_balance(self) -> Decimal:
        return q2(sum(self.balances.values(), Decimal("0.00")))
