"""People in the LHM system: Person, Client, Staff, Practitioner and its subclasses."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING, FrozenSet, List, Optional

from .history import MedicalHistory
from .ocl import Invariants

if TYPE_CHECKING:  # avoids circular imports at run time
    from .insurance import InsurancePolicy
    from .system import LHMSystem
    from .course import TreatmentCourse


class Person(ABC):
    """Abstract base class: every person has an id, a name and a contact number."""

    def __init__(self, person_id: str, name: str, contact_no: str = "",
                 dob: Optional[date] = None) -> None:
        if not person_id or not name:
            raise ValueError("A person needs an id and a name")
        self.__id = person_id          # private: never changes after creation
        self._name = name
        self._contact_no = contact_no
        self._dob = dob

    @property
    def id(self) -> str:
        return self.__id

    @property
    def name(self) -> str:
        return self._name

    @property
    def contact_no(self) -> str:
        return self._contact_no

    @abstractmethod
    def role(self) -> str:
        """Polymorphic: each kind of person describes its own role."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.id}, {self.name})"


class Client(Person, Invariants):
    """A patient of LHM. Composes exactly one MedicalHistory."""

    INVARIANTS = (
        # context Client inv OneHistory: self.history->size() = 1
        ("OneHistory", lambda c: isinstance(c.history, MedicalHistory)),
    )

    def __init__(self, person_id: str, name: str, contact_no: str = "",
                 dob: Optional[date] = None, allergies: Optional[List[str]] = None) -> None:
        super().__init__(person_id, name, contact_no, dob)
        self._allergies = {a.strip().lower() for a in (allergies or [])}
        self._history = MedicalHistory(name)            # composition
        self._policies: List["InsurancePolicy"] = []

    def role(self) -> str:
        return "Client"

    @property
    def allergies(self) -> FrozenSet[str]:
        return frozenset(self._allergies)              # read-only copy

    def add_allergy(self, substance: str) -> None:
        self._allergies.add(substance.strip().lower())

    def has_allergy(self, substance: str) -> bool:
        return substance.strip().lower() in self._allergies

    @property
    def history(self) -> MedicalHistory:
        return self._history

    @property
    def policies(self) -> List["InsurancePolicy"]:
        return list(self._policies)

    def add_policy(self, policy: "InsurancePolicy") -> None:
        self._policies.append(policy)

    def valid_policy(self, on: Optional[date] = None) -> Optional["InsurancePolicy"]:
        """The first insurance policy that is valid on the given date, if any."""
        on = on or date.today()
        return next((p for p in self._policies if p.is_valid(on)), None)


class Staff(Person, ABC):
    def __init__(self, person_id: str, name: str, department: str,
                 contact_no: str = "") -> None:
        super().__init__(person_id, name, contact_no)
        self._department = department

    @property
    def department(self) -> str:
        return self._department


class Practitioner(Staff, ABC):
    """Abstract parent of ContactPractitioner, Surgeon and Consultant."""

    def __init__(self, person_id: str, name: str, speciality: str,
                 department: str = "Clinical", contact_no: str = "") -> None:
        super().__init__(person_id, name, department, contact_no)
        self._speciality = speciality
        self._available = True

    @property
    def speciality(self) -> str:
        return self._speciality

    def is_available(self) -> bool:
        return self._available

    def set_available(self, available: bool) -> None:
        self._available = available

    @abstractmethod
    def can_lead_course(self) -> bool:
        """Only a contact practitioner may lead (and cost) a treatment course."""


class ContactPractitioner(Practitioner):
    def role(self) -> str:
        return "Contact Practitioner"

    def can_lead_course(self) -> bool:
        return True


class Surgeon(Practitioner):
    def role(self) -> str:
        return "Surgeon"

    def can_lead_course(self) -> bool:
        return False


class Consultant(Practitioner):
    def role(self) -> str:
        return "Consultant"

    def can_lead_course(self) -> bool:
        return False


class SiteManager(Staff):
    def role(self) -> str:
        return "Site Manager"

    def request_course_list(self, system: "LHMSystem") -> List["TreatmentCourse"]:
        """A full list of treatment courses may be requested at any time."""
        return system.list_treatment_courses()
