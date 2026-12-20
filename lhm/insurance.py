"""Insurer and InsurancePolicy (Insurer 1 -- 1..* InsurancePolicy, Client 1 -- 0..* InsurancePolicy)."""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Dict, List, Optional

from .enums import TreatmentCategory
from .ocl import Invariants

if TYPE_CHECKING:
    from .items import TreatmentItem
    from .people import Client


class InsurancePolicy(Invariants):
    """Calculates the surcharge an insurer adds by treatment type and medicine."""

    INVARIANTS = (
        # context InsurancePolicy inv RatesNotNegative:
        #   self.surchargeRates->forAll(r | r >= 0)
        ("RatesNotNegative", lambda p: all(r >= 0 for r in p._rates.values())
         and all(a >= 0 for a in p._medicine_surcharges.values())),
        # context InsurancePolicy inv ValidPeriod: self.expiryDate >= self.startDate
        ("ValidPeriod", lambda p: p.expiry_date >= p.start_date),
    )

    def __init__(self, policy_no: str, insurer: "Insurer", holder: "Client",
                 start_date: date, expiry_date: date,
                 surcharge_rates: Optional[Dict[TreatmentCategory, float]] = None,
                 medicine_surcharges: Optional[Dict[str, float]] = None) -> None:
        self.policy_no = policy_no
        self.insurer = insurer
        self.holder = holder
        self.start_date = start_date
        self.expiry_date = expiry_date
        self._rates = dict(surcharge_rates or {})
        self._medicine_surcharges = {k.lower(): v for k, v in (medicine_surcharges or {}).items()}
        self.check_invariants()

    def is_valid(self, on: Optional[date] = None) -> bool:
        on = on or date.today()
        return self.start_date <= on <= self.expiry_date

    def calculate_surcharge(self, item: "TreatmentItem") -> float:
        """Surcharge = item cost x rate for its treatment type (+ fixed medicine surcharge)."""
        surcharge = item.get_cost() * self._rates.get(item.category, 0.0)
        ingredient = getattr(item, "active_ingredient", None)
        if ingredient:
            surcharge += self._medicine_surcharges.get(ingredient, 0.0)
        return round(surcharge, 2)


class Insurer:
    def __init__(self, insurer_id: str, name: str) -> None:
        self.insurer_id = insurer_id
        self.name = name
        self._policies: List[InsurancePolicy] = []
        self._claims: List[tuple] = []

    def issue_policy(self, policy_no: str, holder: "Client", start_date: date,
                     expiry_date: date, surcharge_rates=None,
                     medicine_surcharges=None) -> InsurancePolicy:
        policy = InsurancePolicy(policy_no, self, holder, start_date, expiry_date,
                                 surcharge_rates, medicine_surcharges)
        self._policies.append(policy)
        holder.add_policy(policy)
        return policy

    @property
    def policies(self) -> List[InsurancePolicy]:
        return list(self._policies)

    def receive_claim(self, policy: InsurancePolicy, amount: float) -> bool:
        """Stub for the insurer's web service: accepts any claim on a valid policy."""
        if policy not in self._policies or not policy.is_valid():
            return False
        self._claims.append((policy.policy_no, amount))
        return True

    @property
    def claims(self) -> List[tuple]:
        return list(self._claims)
