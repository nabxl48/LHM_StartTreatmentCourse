"""Enumerations from the class diagram (Figure 2 of the design report)."""
from enum import Enum


class CourseStatus(Enum):
    PLANNED = "PLANNED"
    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class AppointmentType(Enum):
    WALK_IN = "WALK_IN"
    ONLINE = "ONLINE"


class ReferralDirection(Enum):
    IN = "IN"     # another hospital sends a request to LHM
    OUT = "OUT"   # LHM refers its client to another medical centre


class TreatmentCategory(Enum):
    OPERATION = "Operation"
    VACCINATION = "Vaccination"
    CONSULTATION = "Consultation"
    CHECK_UP = "Check-up"
    MEDICINE = "Medicine"
    CLINICAL_REPORT = "Clinical report"
    PRESCRIPTION = "Prescription"


class TabletType(Enum):
    TABLET = "Tablet"
    CAPSULE = "Capsule"
    LIQUID = "Liquid"
    INJECTION = "Injection"


class PrescriptionStatus(Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"
