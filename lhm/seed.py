"""Seed (test) data: clients, staff, insurers, hospitals and medical records."""
from __future__ import annotations

from datetime import date

from .enums import TreatmentCategory
from .history import MedicalRecord
from .insurance import Insurer
from .people import Client, Consultant, ContactPractitioner, SiteManager, Surgeon
from .services import ExternalHospital
from .system import LHMSystem

POLICY_START = date(2026, 1, 1)
POLICY_END = date(2027, 12, 31)


def build_demo_system(today: date | None = None) -> LHMSystem:
    system = LHMSystem(today=today)

    # --- staff
    system.add_staff(ContactPractitioner("ST-01", "Dr Sarah Patel", "General practice"))
    system.add_staff(ContactPractitioner("ST-02", "Dr Omar Haddad", "Internal medicine"))
    system.add_staff(Surgeon("ST-10", "Mr James Clarke", "Orthopaedic surgery"))
    system.add_staff(Surgeon("ST-11", "Ms Lina Rossi", "Cardiac surgery"))
    system.add_staff(Consultant("ST-20", "Dr Priya Nair", "Anaesthetics"))
    system.add_staff(SiteManager("ST-90", "Helen Brooks", "Management"))

    # --- clients
    aisha = system.register_client("Aisha Khan", "07700 900111", date(1990, 4, 12),
                                   allergies=["Penicillin"], client_id="CL-0101")
    john = system.register_client("John Smith", "07700 900222", date(1978, 9, 3),
                                  client_id="CL-0102")
    system.register_client("Maria Lopez", "07700 900333", date(1965, 1, 25),
                           allergies=["Latex", "Ibuprofen"], client_id="CL-0103")

    # --- medical history (printed in step 4)
    aisha.history.add_record(MedicalRecord("MR-001", TreatmentCategory.CONSULTATION,
                                           date(2024, 3, 14), "Knee pain - referred for X-ray"))
    aisha.history.add_record(MedicalRecord("MR-002", TreatmentCategory.MEDICINE,
                                           date(2024, 3, 20), "Reaction to penicillin recorded"))
    aisha.history.add_record(MedicalRecord("MR-003", TreatmentCategory.VACCINATION,
                                           date(2025, 10, 2), "Influenza vaccine"))
    john.history.add_record(MedicalRecord("MR-004", TreatmentCategory.CHECK_UP,
                                          date(2025, 6, 11), "Annual check-up, blood pressure high"))

    # --- insurers and policies (E5)
    bupa = system.add_insurer(Insurer("INS-1", "Bupa Global"))
    system.add_insurer(Insurer("INS-2", "AXA Health"))
    bupa.issue_policy("POL-7781", aisha, POLICY_START, POLICY_END,
                      surcharge_rates={TreatmentCategory.OPERATION: 0.10,
                                       TreatmentCategory.CONSULTATION: 0.05,
                                       TreatmentCategory.MEDICINE: 0.05},
                      medicine_surcharges={"atorvastatin": 4.0})

    # --- partner hospitals (E4)
    system.add_hospital(ExternalHospital("EH-1", "St Mary's Imaging Centre",
                                         "https://api.stmarys.example/referrals"))
    system.add_hospital(ExternalHospital("EH-2", "Royal Cardiac Institute",
                                         "https://api.rci.example/referrals"))
    return system
