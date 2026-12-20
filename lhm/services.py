"""Appointment, Notification, ExternalHospital and Referral."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Optional

from .enums import AppointmentType, ReferralDirection
from .ocl import Invariants, post, pre

if TYPE_CHECKING:
    from .course import TreatmentCourse
    from .people import Client, Person


class Appointment:
    """A walk-in or online appointment (Appointment 1 -- 0..1 TreatmentCourse)."""

    def __init__(self, appt_id: str, client: "Client", appt_type: AppointmentType,
                 appt_date: date) -> None:
        self.appt_id = appt_id
        self.client = client
        self.appt_type = appt_type
        self.appt_date = appt_date
        self._course: Optional["TreatmentCourse"] = None

    @property
    def course(self) -> Optional["TreatmentCourse"]:
        return self._course

    # context Appointment::beginCourse(c: TreatmentCourse)
    #   pre  OneCoursePerAppointment: self.course->isEmpty()
    #   post: self.course = c
    @pre("OneCoursePerAppointment", lambda s, c: s.course is None)
    @post("CourseLinked", lambda s, r, old, c: s.course is c)
    def begin_course(self, course: "TreatmentCourse") -> None:
        self._course = course


class Notification:
    def __init__(self, recipient: "Person", message: str) -> None:
        self.recipient = recipient
        self.message = message
        self.sent_at: Optional[datetime] = None

    def send(self) -> bool:
        """Asynchronous in the design; here the message is simply time-stamped."""
        self.sent_at = datetime.now()
        return True

    def __repr__(self) -> str:
        return f"Notification(to={self.recipient.name!r}, {self.message!r})"


class ExternalHospital:
    def __init__(self, hospital_id: str, name: str, endpoint: str = "") -> None:
        self.hospital_id = hospital_id
        self.name = name
        self.endpoint = endpoint      # web service address of the partner hospital


class Referral(Invariants):
    """A referral to (OUT) or a request from (IN) another hospital."""

    INVARIANTS = (
        # context Referral inv ProviderChargeNotNegative: self.providerCharge >= 0
        ("ProviderChargeNotNegative", lambda r: r.provider_charge >= 0),
    )

    def __init__(self, referral_id: str, hospital: ExternalHospital,
                 direction: ReferralDirection, service: str,
                 provider_charge: float) -> None:
        self.referral_id = referral_id
        self.hospital = hospital
        self.direction = direction
        self.service = service
        self.provider_charge = float(provider_charge)
        self.check_invariants()
