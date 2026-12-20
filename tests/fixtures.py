"""Shared test data (seed data for the unit and integration tests)."""
from datetime import date, timedelta

from lhm import (AppointmentType, Client, Consultation, ContactPractitioner, Insurer,
                 Medicine, Operation, Surgeon, TabletType, TreatmentCategory)
from lhm.seed import build_demo_system

TODAY = date(2026, 11, 26)


def make_client(allergies=None) -> Client:
    return Client("CL-T1", "Test Client", "000", allergies=allergies or [])


def make_lead() -> ContactPractitioner:
    return ContactPractitioner("ST-T1", "Dr Test", "GP")


def make_surgeon() -> Surgeon:
    return Surgeon("ST-T2", "Mr Surgeon", "Orthopaedics")


def make_policy(client: Client, rates=None, start=date(2026, 1, 1), end=date(2027, 12, 31)):
    insurer = Insurer("INS-T", "Test Insurer")
    rates = rates if rates is not None else {TreatmentCategory.OPERATION: 0.10,
                                             TreatmentCategory.CONSULTATION: 0.05}
    return insurer.issue_policy("POL-T", client, start, end, surcharge_rates=rates)


def operation(base=1000.0, hours=2, rate=100.0) -> Operation:
    return Operation("Test operation", base, hours, rate)          # cost 1200


def consultation(base=100.0, variable=20.0) -> Consultation:
    return Consultation("Test consultation", base, 30, variable)   # cost 120


def medicine(ingredient="Paracetamol", qty=10, price=1.0, variable=0.0) -> Medicine:
    return Medicine(f"{ingredient} tablets", ingredient, TabletType.TABLET, qty, price, variable)


def system_with_course(client_id="CL-0102", kind="standard", **kwargs):
    """A seeded system with one PLANNED course for the given client."""
    system = build_demo_system(today=TODAY)
    appt = system.request_appointment(client_id, AppointmentType.WALK_IN, TODAY)
    course = system.start_treatment_course(appt.appt_id, "ST-01", kind=kind,
                                           planned_end_date=TODAY + timedelta(days=30), **kwargs)
    return system, course
