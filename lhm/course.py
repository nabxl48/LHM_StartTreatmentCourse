"""
Bridge pattern - ABSTRACTION side (Task 4 of the design report, Figure 4).

TreatmentCourse is the Abstraction. It holds a reference to a PaymentMethod
(the Implementor, see payment.py) and calculate_charge() delegates to
payment.compute_charge(). StandardCourse, LongTermCourse and
ExternalServiceCourse are the Refined Abstractions: each adds its own
charges (restart fee, provider charges) without knowing who pays.

The OCL constraints of the report are attached to the operations with the
@pre / @post decorators and to the class with INVARIANTS (see ocl.py).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING, Iterable, List, Optional

from .enums import CourseStatus
from .items import Medicine, TreatmentItem
from .ocl import Invariants, keeps_invariants, post, pre
from .payment import PaymentMethod, SelfFundedPayment
from .people import Client, Consultant, ContactPractitioner, Person, Practitioner, Surgeon
from .services import Referral

if TYPE_CHECKING:
    from .services import Appointment

OPEN = (CourseStatus.PLANNED, CourseStatus.ACTIVE)


def _is_specialist(p: Practitioner) -> bool:
    return isinstance(p, (Surgeon, Consultant))


class TreatmentCourse(Invariants, ABC):
    INVARIANTS = (
        # inv OneLeadPractitioner: self.lead.oclIsKindOf(ContactPractitioner)
        ("OneLeadPractitioner", lambda c: isinstance(c.lead, ContactPractitioner)),
        # inv EndAfterStart: self.plannedEndDate->notEmpty() implies self.plannedEndDate > self.startDate
        ("EndAfterStart", lambda c: c.planned_end_date is None
         or c.planned_end_date > c.start_date),
        # inv ActiveHasItems: self.status <> CourseStatus::PLANNED implies self.items->size() >= 1
        ("ActiveHasItems", lambda c: c.status == CourseStatus.PLANNED or len(c.items) >= 1),
        # inv CostsNotNegative: self.estimatedCost >= 0 and self.agreedCost >= 0 and self.finalCost >= 0
        ("CostsNotNegative", lambda c: all(v is None or v >= 0 for v in
                                           (c.estimated_cost, c.agreed_cost, c.final_cost))),
        # inv ComplexHasTeam: (self.isComplex and self.status = CourseStatus::ACTIVE) implies
        #     self.practitioners->exists(p | p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
        ("ComplexHasTeam", lambda c: not (c.is_complex and c.status == CourseStatus.ACTIVE)
         or any(_is_specialist(p) for p in c.practitioners)),
        # inv CompletedHasFinalCost: self.status = CourseStatus::COMPLETED implies
        #     self.finalCost->notEmpty() and self.completionDate->notEmpty()
        ("CompletedHasFinalCost", lambda c: c.status != CourseStatus.COMPLETED
         or (c.final_cost is not None and c.completion_date is not None)),
        # inv NoAllergyConflict: self.items->select(i | i.oclIsTypeOf(Medicine))
        #     ->forAll(m | not self.client.allergies->includes(m.activeIngredient))
        ("NoAllergyConflict", lambda c: not any(
            isinstance(i, Medicine) and c.client.has_allergy(i.active_ingredient)
            for i in c.items)),
    )

    def __init__(self, course_id: str, client: Client, lead: ContactPractitioner,
                 payment: Optional[PaymentMethod] = None,
                 appointment: Optional["Appointment"] = None,
                 start_date: Optional[date] = None,
                 planned_end_date: Optional[date] = None,
                 is_complex: bool = False) -> None:
        self._course_id = course_id
        self._client = client
        self._lead = lead
        self._appointment = appointment
        self._payment: PaymentMethod = payment or SelfFundedPayment(client)   # the bridge
        self._start_date = start_date or date.today()
        self._planned_end_date = planned_end_date
        self._is_complex = is_complex
        self._status = CourseStatus.PLANNED
        self._items: List[TreatmentItem] = []                  # composition 1 -- 1..*
        self._practitioners: List[Practitioner] = [lead]       # 0..* -- 0..*
        self._estimated_cost: Optional[float] = None
        self._agreed_cost: Optional[float] = None
        self._final_cost: Optional[float] = None
        self._completion_date: Optional[date] = None
        self._cancel_reason: Optional[str] = None
        self.history_report = None      # set in step 4 (Print Medical History)
        self.check_invariants()

    # ----------------------------------------------------------------- read-only state
    @property
    def course_id(self) -> str:
        return self._course_id

    @property
    def client(self) -> Client:
        return self._client

    @property
    def lead(self) -> ContactPractitioner:
        return self._lead

    @property
    def appointment(self):
        return self._appointment

    @property
    def status(self) -> CourseStatus:
        return self._status

    @property
    def items(self) -> List[TreatmentItem]:
        return list(self._items)        # a copy, so callers cannot bypass add_item()

    @property
    def practitioners(self) -> List[Practitioner]:
        return list(self._practitioners)

    @property
    def start_date(self) -> date:
        return self._start_date

    @property
    def planned_end_date(self) -> Optional[date]:
        return self._planned_end_date

    @property
    def is_complex(self) -> bool:
        return self._is_complex

    @property
    def estimated_cost(self) -> Optional[float]:
        return self._estimated_cost

    @property
    def agreed_cost(self) -> Optional[float]:
        return self._agreed_cost

    @property
    def final_cost(self) -> Optional[float]:
        return self._final_cost

    @property
    def completion_date(self) -> Optional[date]:
        return self._completion_date

    @property
    def cancel_reason(self) -> Optional[str]:
        return self._cancel_reason

    @property
    def payment_method(self) -> PaymentMethod:
        return self._payment

    @abstractmethod
    def course_type(self) -> str:
        ...

    # ----------------------------------------------------------------- Bridge
    def set_payment_method(self, payment: PaymentMethod) -> None:
        """The implementor can be switched at run time (e.g. insurance approved mid-course)."""
        self._payment = payment

    def item_total(self) -> float:
        """Polymorphism: every item prices itself through ICostable.get_cost()."""
        return round(sum(item.get_cost() for item in self._items), 2)

    def extra_charges(self) -> float:
        """Hook for the refined abstractions (restart fee, provider charges)."""
        return 0.0

    def calculate_charge(self) -> float:
        """Bridge delegation: the course works out the amount, the payment method the charge."""
        amount = self.item_total() + self.extra_charges()
        return self._payment.compute_charge(amount, self._items)

    def take_payment(self, amount: float) -> bool:
        return self._payment.process_payment(amount)

    # ----------------------------------------------------------------- operations with OCL
    # context TreatmentCourse::addItem(item: TreatmentItem)
    #   pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
    #   pre NoAllergyConflict: item.oclIsTypeOf(Medicine) implies
    #       not self.client.allergies->includes(item.oclAsType(Medicine).activeIngredient)
    #   post ItemAdded: self.items->size() = self.items@pre->size() + 1 and self.items->includes(item)
    @pre("CourseOpen", lambda s, item: s.status in OPEN)
    @pre("NoAllergyConflict", lambda s, item: not (
        isinstance(item, Medicine) and s.client.has_allergy(item.active_ingredient)))
    @post("ItemAdded", lambda s, r, old, item: len(s.items) == old + 1 and item in s.items,
          capture=lambda s: len(s.items))
    def add_item(self, item: TreatmentItem) -> None:
        self._items.append(item)
        if self._status == CourseStatus.PLANNED:
            self._estimated_cost = None     # a new item means the estimate must be redone

    # context TreatmentCourse::removeItem(item: TreatmentItem)
    #   pre: self.status = CourseStatus::PLANNED and self.items->includes(item)
    #   post: self.items->excludes(item)
    @pre("RemovableItem", lambda s, item: s.status == CourseStatus.PLANNED and item in s.items)
    @post("ItemRemoved", lambda s, r, old, item: item not in s.items)
    def remove_item(self, item: TreatmentItem) -> None:
        self._items.remove(item)
        self._estimated_cost = None

    # context TreatmentCourse::allocatePractitioner(p: Practitioner)
    #   pre PractitionerAvailable: p.isAvailable()
    #   pre NotAllocated: self.practitioners->excludes(p)
    #   post: self.practitioners->size() = self.practitioners@pre->size() + 1
    @pre("CourseOpen", lambda s, p: s.status in OPEN)
    @pre("PractitionerAvailable", lambda s, p: p.is_available())
    @pre("NotAllocated", lambda s, p: p not in s.practitioners)
    @post("PractitionerAdded", lambda s, r, old, p: len(s.practitioners) == old + 1,
          capture=lambda s: len(s.practitioners))
    def allocate_practitioner(self, practitioner: Practitioner) -> None:
        self._practitioners.append(practitioner)

    # context TreatmentCourse::assignSurgicalTeam(team: Set(Practitioner))
    #   pre IsComplex: self.isComplex
    #   pre SpecialistTeam: team->notEmpty() and
    #       team->forAll(p | p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
    #   post: team->forAll(p | self.practitioners->includes(p))
    @pre("IsComplex", lambda s, team: s.is_complex)
    @pre("SpecialistTeam", lambda s, team: len(team) > 0 and all(_is_specialist(p) for p in team))
    @post("TeamAllocated", lambda s, r, old, team: all(p in s.practitioners for p in team))
    def assign_surgical_team(self, team: Iterable[Practitioner]) -> None:
        for p in team:
            if p not in self._practitioners:
                self.allocate_practitioner(p)

    # context TreatmentCourse::estimateCost(): Real
    #   pre HasItems: self.items->notEmpty() and self.status = CourseStatus::PLANNED
    #   post: result = self.estimatedCost and
    #         result >= self.items->collect(i | i.getCost())->sum()
    @pre("HasItems", lambda s: len(s.items) > 0 and s.status == CourseStatus.PLANNED)
    @post("EstimateStored", lambda s, r, old: r == s.estimated_cost and r >= s.item_total())
    def estimate_cost(self) -> float:
        self._estimated_cost = round(self.calculate_charge(), 2)
        return self._estimated_cost

    # context TreatmentCourse::agreeCost(agreed: Boolean): Boolean
    #   pre Estimated: self.status = CourseStatus::PLANNED and self.estimatedCost->notEmpty()
    #   pre ComplexHasTeam: self.isComplex implies self.practitioners->exists(p |
    #       p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
    #   post: agreed implies (self.status = CourseStatus::ACTIVE and self.agreedCost = self.estimatedCost)
    #   post: not agreed implies (self.status = CourseStatus::PLANNED and self.agreedCost->isEmpty())
    @pre("Estimated", lambda s, agreed: s.status == CourseStatus.PLANNED
         and s.estimated_cost is not None)
    @pre("ComplexHasTeam", lambda s, agreed: not s.is_complex
         or any(_is_specialist(p) for p in s.practitioners))
    @post("AgreementApplied", lambda s, r, old, agreed:
          (s.status == CourseStatus.ACTIVE and s.agreed_cost == s.estimated_cost) if agreed
          else (s.status == CourseStatus.PLANNED and s.agreed_cost is None))
    @keeps_invariants
    def agree_cost(self, agreed: bool) -> bool:
        if agreed:
            self._agreed_cost = self._estimated_cost
            self._status = CourseStatus.ACTIVE
        return agreed

    # context TreatmentCourse::changeDuration(newEnd: Date)
    #   pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
    #   pre EndAfterStart: newEnd > self.startDate
    #   post: self.plannedEndDate = newEnd
    @pre("CourseOpen", lambda s, new_end: s.status in OPEN)
    @pre("EndAfterStart", lambda s, new_end: new_end > s.start_date)
    @post("DurationChanged", lambda s, r, old, new_end: s.planned_end_date == new_end)
    def change_duration(self, new_end: date) -> None:
        self._planned_end_date = new_end

    # context TreatmentCourse::cancel(reason: String)
    #   pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
    #   pre ReasonGiven: reason.size() > 0
    #   post: self.status = CourseStatus::CANCELLED and self.cancelReason = reason
    @pre("CourseOpen", lambda s, reason: s.status in OPEN)
    @pre("ReasonGiven", lambda s, reason: bool(reason and reason.strip()))
    @post("CourseCancelled", lambda s, r, old, reason:
          s.status == CourseStatus.CANCELLED and s.cancel_reason == reason)
    def cancel(self, reason: str) -> None:
        self._status = CourseStatus.CANCELLED
        self._cancel_reason = reason

    # context TreatmentCourse::complete(finalCost: Real, completed: Date)
    #   pre IsActive: self.status = CourseStatus::ACTIVE
    #   pre ValidCompletion: finalCost >= 0 and completed >= self.startDate
    #   post: self.status = CourseStatus::COMPLETED and self.finalCost = finalCost
    #         and self.completionDate = completed
    @pre("IsActive", lambda s, final_cost, completed: s.status == CourseStatus.ACTIVE)
    @pre("ValidCompletion", lambda s, final_cost, completed:
         final_cost >= 0 and completed >= s.start_date)
    @post("CourseCompleted", lambda s, r, old, final_cost, completed:
          s.status == CourseStatus.COMPLETED and s.final_cost == final_cost
          and s.completion_date == completed)
    @keeps_invariants
    def complete(self, final_cost: float, completed: date) -> None:
        self._final_cost = round(final_cost, 2)
        self._completion_date = completed
        self._status = CourseStatus.COMPLETED

    def summary(self) -> str:
        return (f"{self.course_id} [{self.course_type()}] {self.client.name} - "
                f"{self.status.value}, {len(self._items)} item(s), "
                f"estimate {self._estimated_cost}, paid by {self._payment.payer_name()}")

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.course_id}, {self.status.value})"


class StandardCourse(TreatmentCourse):
    """Refined Abstraction: the charge is the total of its items."""

    def course_type(self) -> str:
        return "Standard"


class LongTermCourse(TreatmentCourse):
    """Refined Abstraction: can be edited/cancelled by its client or practitioners,
    and restarted for an additional fee."""

    INVARIANTS = (
        # context LongTermCourse inv RestartFeeNotNegative: self.restartFee >= 0 and self.restartCount >= 0
        ("RestartFeeNotNegative", lambda c: c.restart_fee >= 0 and c.restart_count >= 0),
    )

    def __init__(self, *args, restart_fee: float = 150.0, **kwargs) -> None:
        self._restart_fee = float(restart_fee)
        self._restart_count = 0
        super().__init__(*args, **kwargs)

    def course_type(self) -> str:
        return "Long-term"

    @property
    def restart_fee(self) -> float:
        return self._restart_fee

    @property
    def restart_count(self) -> int:
        return self._restart_count

    def extra_charges(self) -> float:
        return self._restart_fee * self._restart_count

    def _may_edit(self, person: Person) -> bool:
        return person is self.client or person in self.practitioners

    # context LongTermCourse::edit(by: Person, newEnd: Date)
    #   pre AuthorisedEditor: by = self.client or self.practitioners->includes(by)
    #   pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
    @pre("AuthorisedEditor", lambda s, by, new_end=None, add=(): s._may_edit(by))
    @pre("CourseOpen", lambda s, by, new_end=None, add=(): s.status in OPEN)
    @keeps_invariants
    def edit(self, by: Person, new_end: Optional[date] = None,
             add: Iterable[TreatmentItem] = ()) -> None:
        if new_end is not None:
            self.change_duration(new_end)
        for item in add:
            self.add_item(item)

    # context LongTermCourse::cancelBy(by: Person, reason: String)
    #   pre AuthorisedEditor: by = self.client or self.practitioners->includes(by)
    @pre("AuthorisedEditor", lambda s, by, reason: s._may_edit(by))
    def cancel_by(self, by: Person, reason: str) -> None:
        self.cancel(reason)

    # context LongTermCourse::restart(): Real
    #   pre Restartable: self.status = CourseStatus::CANCELLED or self.status = CourseStatus::COMPLETED
    #   post: self.status = CourseStatus::ACTIVE and self.restartCount = self.restartCount@pre + 1
    #         and result = self.restartFee
    @pre("Restartable", lambda s: s.status in (CourseStatus.CANCELLED, CourseStatus.COMPLETED))
    @post("Restarted", lambda s, r, old: s.status == CourseStatus.ACTIVE
          and s.restart_count == old + 1 and r == s.restart_fee,
          capture=lambda s: s.restart_count)
    @keeps_invariants
    def restart(self) -> float:
        self._restart_count += 1
        self._status = CourseStatus.ACTIVE
        self._cancel_reason = None
        self._final_cost = None
        self._completion_date = None
        return self._restart_fee


class ExternalServiceCourse(TreatmentCourse):
    """Refined Abstraction: uses services from another hospital, which add provider charges."""

    def __init__(self, *args, **kwargs) -> None:
        self._referrals: List[Referral] = []
        super().__init__(*args, **kwargs)

    def course_type(self) -> str:
        return "External service"

    @property
    def referrals(self) -> List[Referral]:
        return list(self._referrals)

    # context ExternalServiceCourse::addReferral(r: Referral)
    #   pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
    #   post: self.referrals->includes(r)
    @pre("CourseOpen", lambda s, referral: s.status in OPEN)
    @post("ReferralAdded", lambda s, r, old, referral: referral in s.referrals)
    def add_referral(self, referral: Referral) -> None:
        self._referrals.append(referral)
        if self._status == CourseStatus.PLANNED:
            self._estimated_cost = None

    def extra_charges(self) -> float:
        # providerCharge set by the medical service provider
        return round(sum(r.provider_charge for r in self._referrals), 2)

    # context ExternalServiceCourse::agreeCost(agreed: Boolean): Boolean
    #   pre HasReferral: self.referrals->notEmpty()
    @pre("HasReferral", lambda s, agreed: len(s.referrals) > 0)
    def agree_cost(self, agreed: bool) -> bool:
        return super().agree_cost(agreed)
