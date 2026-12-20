"""
Treatment items (TreatmentCourse 1 -- 1..* TreatmentItem, composition).

TreatmentItem is abstract and realises the ICostable interface. Each of the
seven subclasses overrides get_cost(), so a course can total its items without
knowing their classes (polymorphism). The variable additional fee for
medicine, consultations and vaccinations is kept inside those classes.
"""
from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from typing import List, Optional

from .enums import PrescriptionStatus, TabletType, TreatmentCategory
from .ocl import Invariants, OCLViolation, keeps_invariants, post, pre


class ICostable(ABC):
    """Interface: anything that can be priced."""

    @abstractmethod
    def get_cost(self) -> float:
        ...


class TreatmentItem(ICostable, Invariants):
    INVARIANTS = (
        # context TreatmentItem inv CostNotNegative: self.getCost() >= 0
        ("CostNotNegative", lambda i: i.get_cost() >= 0),
    )
    _ids = itertools.count(1)

    def __init__(self, description: str, base_fee: float = 0.0) -> None:
        self._item_id = f"ITM-{next(TreatmentItem._ids):04d}"
        self._description = description
        self._base_fee = float(base_fee)

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def description(self) -> str:
        return self._description

    @property
    def base_fee(self) -> float:
        return self._base_fee

    @property
    @abstractmethod
    def category(self) -> TreatmentCategory:
        ...

    def get_cost(self) -> float:
        return self._base_fee

    def _validate(self) -> None:
        """Called at the end of each subclass constructor."""
        self.check_invariants()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.description!r}, cost={self.get_cost():.2f})"


class Operation(TreatmentItem):
    def __init__(self, description: str, base_fee: float,
                 theatre_hours: float = 0.0, theatre_rate: float = 0.0) -> None:
        super().__init__(description, base_fee)
        self._theatre_hours = theatre_hours
        self._theatre_rate = theatre_rate
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.OPERATION

    def get_cost(self) -> float:
        return self.base_fee + self._theatre_hours * self._theatre_rate


class Vaccination(TreatmentItem):
    def __init__(self, description: str, base_fee: float, vaccine: str,
                 variable_fee: float = 0.0) -> None:
        super().__init__(description, base_fee)
        self._vaccine = vaccine
        self._variable_fee = variable_fee
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.VACCINATION

    def get_cost(self) -> float:
        return self.base_fee + self._variable_fee


class Consultation(TreatmentItem):
    def __init__(self, description: str, base_fee: float, minutes: int = 30,
                 variable_fee: float = 0.0) -> None:
        super().__init__(description, base_fee)
        self._minutes = minutes
        self._variable_fee = variable_fee
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.CONSULTATION

    def get_cost(self) -> float:
        return self.base_fee + self._variable_fee


class CheckUp(TreatmentItem):
    def __init__(self, description: str, base_fee: float) -> None:
        super().__init__(description, base_fee)
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.CHECK_UP


class Medicine(TreatmentItem):
    def __init__(self, name: str, active_ingredient: str, tablet_type: TabletType,
                 quantity: int, unit_price: float, variable_fee: float = 0.0) -> None:
        super().__init__(name, 0.0)
        self._active_ingredient = active_ingredient.strip().lower()
        self._tablet_type = tablet_type
        self._quantity = quantity
        self._unit_price = unit_price
        self._variable_fee = variable_fee
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.MEDICINE

    @property
    def active_ingredient(self) -> str:
        return self._active_ingredient

    @property
    def tablet_type(self) -> TabletType:
        return self._tablet_type

    def get_cost(self) -> float:
        return self._quantity * self._unit_price + self._variable_fee


class Document:
    """A document held in the global EDMS (aggregated, not owned, by a report)."""

    def __init__(self, doc_id: str, title: str, edms_ref: str) -> None:
        self.doc_id = doc_id
        self.title = title
        self.edms_ref = edms_ref

    def __repr__(self) -> str:
        return f"Document({self.doc_id}, {self.title})"


class ClinicalReport(TreatmentItem):
    def __init__(self, description: str, base_fee: float) -> None:
        super().__init__(description, base_fee)
        self._documents: List[Document] = []           # aggregation 1 -- 0..*
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.CLINICAL_REPORT

    @property
    def documents(self) -> List[Document]:
        return list(self._documents)

    def attach(self, document: Document) -> None:
        self._documents.append(document)


class Prescription(TreatmentItem):
    def __init__(self, medicine: Medicine, dosage: str, base_fee: float = 0.0) -> None:
        super().__init__(f"Prescription: {medicine.description}", base_fee)
        self._medicine = medicine
        self._dosage = dosage
        self._status = PrescriptionStatus.ACTIVE
        self._validate()

    @property
    def category(self) -> TreatmentCategory:
        return TreatmentCategory.PRESCRIPTION

    @property
    def medicine(self) -> Medicine:
        return self._medicine

    @property
    def status(self) -> PrescriptionStatus:
        return self._status

    def get_cost(self) -> float:
        return self.base_fee + self._medicine.get_cost()

    # context Prescription::suspend()
    #   pre:  self.status = PrescriptionStatus::ACTIVE
    #   post: self.status = PrescriptionStatus::SUSPENDED
    @pre("PrescriptionActive", lambda s: s.status == PrescriptionStatus.ACTIVE)
    @post("PrescriptionSuspended", lambda s, r, old: s.status == PrescriptionStatus.SUSPENDED)
    def suspend(self) -> None:
        self._status = PrescriptionStatus.SUSPENDED

    @pre("IsSuspended", lambda s: s.status == PrescriptionStatus.SUSPENDED)
    def resume(self) -> None:
        self._status = PrescriptionStatus.ACTIVE

    # context Prescription::cancel()
    #   pre:  self.status <> PrescriptionStatus::CANCELLED
    #   post: self.status = PrescriptionStatus::CANCELLED
    @pre("NotCancelled", lambda s: s.status != PrescriptionStatus.CANCELLED)
    @post("PrescriptionCancelled", lambda s, r, old: s.status == PrescriptionStatus.CANCELLED)
    def cancel(self) -> None:
        self._status = PrescriptionStatus.CANCELLED


class RepeatPrescription(Prescription):
    INVARIANTS = (
        # context RepeatPrescription inv RepeatLimit:
        #   self.repeatsIssued >= 0 and self.repeatsIssued <= self.maxRepeats
        ("RepeatLimit", lambda r: 0 <= r.repeats_issued <= r.max_repeats),
    )

    def __init__(self, medicine: Medicine, dosage: str, max_repeats: int,
                 collection_surgery: str, base_fee: float = 0.0) -> None:
        self._max_repeats = max_repeats
        self._repeats_issued = 0
        self._collection_surgery = collection_surgery
        super().__init__(medicine, dosage, base_fee)

    @property
    def max_repeats(self) -> int:
        return self._max_repeats

    @property
    def repeats_issued(self) -> int:
        return self._repeats_issued

    @property
    def collection_surgery(self) -> str:
        return self._collection_surgery

    def set_collection_surgery(self, surgery: str) -> None:
        """Repeats can be collected at any surgery chosen by the client."""
        self._collection_surgery = surgery

    def is_due(self) -> bool:
        return (self.status == PrescriptionStatus.ACTIVE
                and self._repeats_issued < self._max_repeats)

    # context RepeatPrescription::generateRepeat(): Prescription
    #   pre:  self.status = PrescriptionStatus::ACTIVE and self.repeatsIssued < self.maxRepeats
    #   post: self.repeatsIssued = self.repeatsIssued@pre + 1
    @pre("RepeatAllowed", lambda s: s.is_due())
    @post("RepeatCounted", lambda s, r, old: s.repeats_issued == old + 1,
          capture=lambda s: s.repeats_issued)
    @keeps_invariants
    def generate_repeat(self) -> Prescription:
        self._repeats_issued += 1
        return Prescription(self.medicine, self._dosage, self.base_fee)
