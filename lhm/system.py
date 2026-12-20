"""
LHMSystem - the <<control>> system class from the class diagram.

It is the single entry point (facade) used by the user interface and the web
services, so the domain classes stay hidden behind it (low coupling). Each
public method maps to a step or an extension of the Start Treatment Course
use case.
"""
from __future__ import annotations

import itertools
from datetime import date
from typing import Dict, Iterable, List, Optional

from .course import ExternalServiceCourse, LongTermCourse, StandardCourse, TreatmentCourse
from .enums import AppointmentType, ReferralDirection, TreatmentCategory
from .history import Report
from .insurance import Insurer
from .items import Prescription, RepeatPrescription, TreatmentItem
from .ocl import OCLViolation
from .payment import InsurancePayment, PaymentMethod, SelfFundedPayment
from .people import Client, ContactPractitioner, Practitioner, Staff
from .services import Appointment, ExternalHospital, Notification, Referral

COURSE_TYPES = {
    "standard": StandardCourse,
    "long-term": LongTermCourse,
    "external": ExternalServiceCourse,
}


class LHMSystem:
    def __init__(self, today: Optional[date] = None) -> None:
        self._today = today or date.today()
        self._clients: Dict[str, Client] = {}
        self._staff: Dict[str, Staff] = {}
        self._insurers: Dict[str, Insurer] = {}
        self._hospitals: Dict[str, ExternalHospital] = {}
        self._appointments: Dict[str, Appointment] = {}
        self._courses: Dict[str, TreatmentCourse] = {}
        self._outbox: List[Notification] = []
        self._warnings: List[str] = []
        self._seq = {k: itertools.count(1) for k in ("CL", "AP", "TC", "RF")}

    # ------------------------------------------------------------------ helpers
    def _next(self, prefix: str) -> str:
        return f"{prefix}-{next(self._seq[prefix]):04d}"

    def _course(self, course_id: str) -> TreatmentCourse:
        try:
            return self._courses[course_id]
        except KeyError:
            raise LookupError(f"Unknown treatment course {course_id}") from None

    def _client(self, client_id: str) -> Client:
        try:
            return self._clients[client_id]
        except KeyError:
            raise LookupError(f"Unknown client {client_id}") from None

    def _practitioner(self, staff_id: str) -> Practitioner:
        staff = self._staff.get(staff_id)
        if not isinstance(staff, Practitioner):
            raise LookupError(f"{staff_id} is not a practitioner")
        return staff

    @property
    def today(self) -> date:
        return self._today

    @property
    def outbox(self) -> List[Notification]:
        return list(self._outbox)

    @property
    def warnings(self) -> List[str]:
        return list(self._warnings)

    # ------------------------------------------------------------------ set-up
    def add_staff(self, staff: Staff) -> Staff:
        self._staff[staff.id] = staff
        return staff

    def add_insurer(self, insurer: Insurer) -> Insurer:
        self._insurers[insurer.insurer_id] = insurer
        return insurer

    def add_hospital(self, hospital: ExternalHospital) -> ExternalHospital:
        self._hospitals[hospital.hospital_id] = hospital
        return hospital

    def find_client(self, client_id: str) -> Optional[Client]:
        return self._clients.get(client_id)

    def find_staff(self, staff_id: str) -> Optional[Staff]:
        return self._staff.get(staff_id)

    def find_hospital(self, hospital_id: str) -> Optional[ExternalHospital]:
        return self._hospitals.get(hospital_id)

    # ------------------------------------------------------------------ steps 1-2 and E1
    def register_client(self, name: str, contact_no: str = "", dob: Optional[date] = None,
                        allergies: Optional[List[str]] = None,
                        client_id: Optional[str] = None) -> Client:
        """E1 (extend: Register New Client)."""
        client = Client(client_id or self._next("CL"), name, contact_no, dob, allergies)
        self._clients[client.id] = client
        return client

    def request_appointment(self, client_id: Optional[str], appt_type: AppointmentType,
                            appt_date: date, new_client: Optional[dict] = None) -> Appointment:
        """Step 1. If the client record is not found and details are given, the client is registered (E1)."""
        client = self._clients.get(client_id) if client_id else None
        if client is None:
            if new_client is None:
                raise LookupError("Client not found and no details given to register them")
            client = self.register_client(**new_client)
        appt = Appointment(self._next("AP"), client, appt_type, appt_date)
        self._appointments[appt.appt_id] = appt
        return appt

    # ------------------------------------------------------------------ steps 3-6
    def _choose_payment(self, client: Client) -> PaymentMethod:
        """E5: an insured client is charged through the insurer (Bridge implementor chosen here)."""
        policy = client.valid_policy(self._today)
        return InsurancePayment(policy) if policy else SelfFundedPayment(client)

    def start_treatment_course(self, appt_id: str, practitioner_id: str,
                               kind: str = "standard", planned_end_date: Optional[date] = None,
                               is_complex: bool = False, restart_fee: float = 150.0,
                               history_category: Optional[TreatmentCategory] = None,
                               history_from: Optional[date] = None,
                               history_to: Optional[date] = None) -> TreatmentCourse:
        appt = self._appointments.get(appt_id)
        if appt is None:
            raise LookupError(f"Unknown appointment {appt_id}")
        lead = self._practitioner(practitioner_id)
        if not isinstance(lead, ContactPractitioner):
            raise OCLViolation("pre", "LeadIsContactPractitioner",
                               "LHMSystem::startTreatmentCourse")
        course_cls = COURSE_TYPES[kind]
        extra = {"restart_fee": restart_fee} if course_cls is LongTermCourse else {}
        course = course_cls(self._next("TC"), appt.client, lead,                # step 3
                            payment=self._choose_payment(appt.client),
                            appointment=appt, start_date=appt.appt_date,
                            planned_end_date=planned_end_date, is_complex=is_complex,
                            **extra)
        appt.begin_course(course)
        course.history_report = self.print_medical_history(                     # step 4
            appt.client.id, history_category, history_from, history_to)
        allergies = self.analyse_allergies(appt.client.id)                       # step 5
        if allergies:
            self._warnings.append(
                f"{course.course_id}: client is allergic to {', '.join(allergies)}")
        self._courses[course.course_id] = course                                 # step 6 (lead allocated)
        return course

    def print_medical_history(self, client_id: str,
                              category: Optional[TreatmentCategory] = None,
                              date_from: Optional[date] = None,
                              date_to: Optional[date] = None) -> Report:
        return self._client(client_id).history.print(category, date_from, date_to)

    def analyse_allergies(self, client_id: str) -> List[str]:
        return sorted(self._client(client_id).allergies)

    def allocate_practitioner(self, course_id: str, staff_id: str) -> None:
        self._course(course_id).allocate_practitioner(self._practitioner(staff_id))

    def assign_surgical_team(self, course_id: str, staff_ids: Iterable[str]) -> None:
        """E3 (extend: Assign Surgical Team)."""
        self._course(course_id).assign_surgical_team([self._practitioner(s) for s in staff_ids])

    # ------------------------------------------------------------------ steps 7-12
    def add_treatment_item(self, course_id: str, item: TreatmentItem) -> None:
        """Step 7. E2: a medicine the client is allergic to is refused with a warning."""
        course = self._course(course_id)
        try:
            course.add_item(item)
        except OCLViolation as err:
            if err.name == "NoAllergyConflict":
                self._warnings.append(
                    f"ALLERGY WARNING {course_id}: {item.description} refused")
            raise

    def change_duration(self, course_id: str, new_end: date) -> None:
        """Step 8 (and at any time during the treatment)."""
        self._course(course_id).change_duration(new_end)

    def estimate_cost(self, course_id: str) -> float:
        """Step 9 (+ E4 provider charges and E5 insurance surcharges through the Bridge)."""
        return self._course(course_id).estimate_cost()

    def agree_cost(self, course_id: str, agreed: bool) -> bool:
        """Steps 10-12, or E6 if the client rejects the estimate."""
        course = self._course(course_id)
        course.agree_cost(agreed)
        if agreed:
            self.send_notification(course.client,
                                   f"Your treatment course {course_id} has started. "
                                   f"Agreed cost: GBP {course.agreed_cost:.2f}")
            for p in course.practitioners:
                self.send_notification(p, f"You are allocated to treatment course {course_id}")
        else:
            self.send_notification(course.lead,
                                   f"Client rejected the estimate for {course_id}: revise the items")
        return agreed

    def send_notification(self, recipient, message: str) -> bool:
        note = Notification(recipient, message)
        self._outbox.append(note)
        return note.send()

    # ------------------------------------------------------------------ related use cases
    def edit_treatment_course(self, course_id: str, by_id: str,
                              new_end: Optional[date] = None,
                              add_items: Iterable[TreatmentItem] = ()) -> None:
        course = self._course(course_id)
        if not isinstance(course, LongTermCourse):
            raise TypeError("Only long-term courses can be edited by clients and practitioners")
        by = self._clients.get(by_id) or self._staff.get(by_id)
        course.edit(by, new_end, add_items)

    def cancel_treatment_course(self, course_id: str, reason: str,
                                by_id: Optional[str] = None) -> None:
        course = self._course(course_id)
        if by_id and isinstance(course, LongTermCourse):
            course.cancel_by(self._clients.get(by_id) or self._staff.get(by_id), reason)
        else:
            course.cancel(reason)
        self.send_notification(course.client, f"Treatment course {course_id} cancelled: {reason}")

    def restart_treatment_course(self, course_id: str) -> float:
        course = self._course(course_id)
        if not isinstance(course, LongTermCourse):
            raise TypeError("Only long-term courses can be restarted")
        fee = course.restart()
        course.take_payment(course.payment_method.compute_charge(fee, []))
        self.send_notification(course.client,
                               f"Course {course_id} restarted. Restart fee: GBP {fee:.2f}")
        return fee

    def complete_treatment_course(self, course_id: str, final_cost: float,
                                  completed: Optional[date] = None) -> None:
        course = self._course(course_id)
        course.complete(final_cost, completed or self._today)
        course.take_payment(final_cost)
        self.send_notification(course.client,
                               f"Course {course_id} completed. Final cost GBP {final_cost:.2f}")

    def switch_to_insurance(self, course_id: str) -> PaymentMethod:
        """Bridge at run time: insurance approved during a course."""
        course = self._course(course_id)
        policy = course.client.valid_policy(self._today)
        if policy is None:
            raise LookupError(f"{course.client.name} has no valid insurance policy")
        course.set_payment_method(InsurancePayment(policy))
        return course.payment_method

    def refer_client(self, course_id: str, hospital_id: str, service: str,
                     provider_charge: float) -> Referral:
        """E4 (extend: Handle External Referral) - LHM refers its client out."""
        course = self._course(course_id)
        if not isinstance(course, ExternalServiceCourse):
            raise TypeError("Referrals belong to an external service course")
        referral = Referral(self._next("RF"), self._hospitals[hospital_id],
                            ReferralDirection.OUT, service, provider_charge)
        course.add_referral(referral)
        return referral

    def receive_referral(self, hospital_id: str, client_details: dict, service: str,
                         provider_charge: float, practitioner_id: str) -> TreatmentCourse:
        """E4 - another hospital sends LHM a request for specialised treatment."""
        appt = self.request_appointment(None, AppointmentType.ONLINE, self._today,
                                        new_client=client_details)
        course = self.start_treatment_course(appt.appt_id, practitioner_id, kind="external")
        course.add_referral(Referral(self._next("RF"), self._hospitals[hospital_id],
                                     ReferralDirection.IN, service, provider_charge))
        return course

    def _prescription(self, course_id: str, item_id: str) -> Prescription:
        for item in self._course(course_id).items:
            if item.item_id == item_id and isinstance(item, Prescription):
                return item
        raise LookupError(f"No prescription {item_id} in {course_id}")

    def generate_repeat_prescriptions(self) -> List[Prescription]:
        """Repeat prescriptions are produced automatically when appropriate."""
        produced = []
        for course in self._courses.values():
            for item in course.items:
                if isinstance(item, RepeatPrescription) and item.is_due():
                    produced.append(item.generate_repeat())
                    self.send_notification(course.client,
                                           f"Repeat prescription ready at {item.collection_surgery}")
        return produced

    def suspend_prescription(self, course_id: str, item_id: str) -> None:
        self._prescription(course_id, item_id).suspend()

    def cancel_prescription(self, course_id: str, item_id: str) -> None:
        self._prescription(course_id, item_id).cancel()

    def list_treatment_courses(self) -> List[TreatmentCourse]:
        """ICourseReport: used by the Site Manager."""
        return sorted(self._courses.values(), key=lambda c: c.course_id)

    def get_course(self, course_id: str) -> TreatmentCourse:
        return self._course(course_id)
