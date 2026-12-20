"""
Bridge pattern - IMPLEMENTOR side (Task 4 of the design report, Figure 4).

PaymentMethod is the Implementor interface. SelfFundedPayment and
InsurancePayment are the Concrete Implementors. The TreatmentCourse
hierarchy (the Abstraction, see course.py) holds a reference to a
PaymentMethod and delegates the charging to it, so course types and payment
types can vary independently: 3 course types + 2 payment types = 5 classes
instead of 3 x 2 = 6 combined subclasses.
"""
from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, List, Sequence

from .ocl import pre

if TYPE_CHECKING:
    from .insurance import InsurancePolicy
    from .items import TreatmentItem
    from .people import Client


@dataclass(frozen=True)
class Payment:
    """A payment record (TreatmentCourse 1 -- 0..* Payment)."""
    payment_id: str
    amount: float
    payer: str
    method: str
    paid_on: date


class PaymentMethod(ABC):
    """Implementor: how a charge is worked out and paid."""

    _ids = itertools.count(1)

    def __init__(self) -> None:
        self._payments: List[Payment] = []

    @abstractmethod
    def compute_charge(self, amount: float, items: Sequence["TreatmentItem"]) -> float:
        """Works out what the payer must pay for an amount and its items."""

    @abstractmethod
    def payer_name(self) -> str:
        ...

    def process_payment(self, amount: float) -> bool:
        """Takes the payment (template method: _authorise is specific to each payer)."""
        if amount < 0 or not self._authorise(amount):
            return False
        self._payments.append(Payment(f"PAY-{next(PaymentMethod._ids):04d}",
                                      round(amount, 2), self.payer_name(),
                                      type(self).__name__, date.today()))
        return True

    def _authorise(self, amount: float) -> bool:
        return True

    @property
    def payments(self) -> List[Payment]:
        return list(self._payments)


class SelfFundedPayment(PaymentMethod):
    """Concrete Implementor: the client pays the full charge."""

    def __init__(self, client: "Client") -> None:
        super().__init__()
        self._client = client

    def compute_charge(self, amount: float, items: Sequence["TreatmentItem"]) -> float:
        return round(amount, 2)

    def payer_name(self) -> str:
        return self._client.name


class InsurancePayment(PaymentMethod):
    """Concrete Implementor: the insurer pays, adding surcharges by treatment type and medicine."""

    def __init__(self, policy: "InsurancePolicy") -> None:
        super().__init__()
        self._policy = policy

    @property
    def policy(self) -> "InsurancePolicy":
        return self._policy

    # context InsurancePayment::computeCharge(amount: Real, items: Set(TreatmentItem)): Real
    #   pre PolicyValid: self.policy.isValid()
    #   post: result = amount + items->collect(i | self.policy.calculateSurcharge(i))->sum()
    @pre("PolicyValid", lambda s, amount, items: s.policy.is_valid())
    def compute_charge(self, amount: float, items: Sequence["TreatmentItem"]) -> float:
        surcharges = sum(self._policy.calculate_surcharge(i) for i in items)
        return round(amount + surcharges, 2)

    def payer_name(self) -> str:
        return self._policy.insurer.name

    def _authorise(self, amount: float) -> bool:
        return self._policy.insurer.receive_claim(self._policy, amount)
