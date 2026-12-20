"""
Integration tests: the Start Treatment Course use case through LHMSystem,
one test per step group and per alternative flow (E1-E6) of the report.
"""
import unittest
from datetime import date, timedelta

from lhm import (AppointmentType, CheckUp, CourseStatus, InsurancePayment, LongTermCourse,
                 OCLViolation, PrescriptionStatus, RepeatPrescription, SelfFundedPayment,
                 SiteManager, TreatmentCategory)
from lhm.seed import build_demo_system
from tests.fixtures import TODAY, consultation, medicine, operation, system_with_course


class TestMainSuccessScenario(unittest.TestCase):
    """Steps 1-12 for an existing self-funded client (John Smith)."""

    def setUp(self):
        self.system, self.course = system_with_course("CL-0102")
        self.cid = self.course.course_id

    def test_steps_1_to_3_course_created_as_planned(self):
        self.assertEqual(self.course.status, CourseStatus.PLANNED)
        self.assertIs(self.course.appointment.course, self.course)
        self.assertEqual(self.course.lead.name, "Dr Sarah Patel")

    def test_step_4_history_printed(self):
        self.assertIn("blood pressure high", str(self.course.history_report))

    def test_steps_7_to_12(self):
        self.system.add_treatment_item(self.cid, consultation())
        self.system.add_treatment_item(self.cid, CheckUp("Blood test", 60))
        self.assertEqual(self.system.estimate_cost(self.cid), 180.0)
        self.system.agree_cost(self.cid, True)
        self.assertEqual(self.course.status, CourseStatus.ACTIVE)
        recipients = {n.recipient.name for n in self.system.outbox}
        self.assertEqual(recipients, {"John Smith", "Dr Sarah Patel"})

    def test_completion_takes_payment(self):
        self.system.add_treatment_item(self.cid, consultation())
        self.system.estimate_cost(self.cid)
        self.system.agree_cost(self.cid, True)
        self.system.complete_treatment_course(self.cid, 120.0)
        self.assertEqual(self.course.status, CourseStatus.COMPLETED)
        self.assertEqual(self.course.payment_method.payments[-1].amount, 120.0)


class TestAlternativeFlows(unittest.TestCase):
    def test_E1_new_client_registered(self):
        system = build_demo_system(today=TODAY)
        appt = system.request_appointment(None, AppointmentType.ONLINE, TODAY,
                                          new_client={"name": "New Person"})
        self.assertIsNotNone(system.find_client(appt.client.id))

    def test_E1_unknown_client_without_details_is_rejected(self):
        system = build_demo_system(today=TODAY)
        with self.assertRaises(LookupError):
            system.request_appointment("CL-NOPE", AppointmentType.ONLINE, TODAY)

    def test_E2_allergy_warning(self):
        system, course = system_with_course("CL-0101")            # Aisha: penicillin
        self.assertTrue(any("penicillin" in w for w in system.warnings))
        with self.assertRaises(OCLViolation):
            system.add_treatment_item(course.course_id, medicine("Penicillin"))
        self.assertTrue(any("ALLERGY WARNING" in w for w in system.warnings))

    def test_E3_complex_treatment_gets_surgical_team(self):
        system, course = system_with_course("CL-0102", is_complex=True)
        system.assign_surgical_team(course.course_id, ["ST-10", "ST-20"])
        roles = sorted(p.role() for p in course.practitioners)
        self.assertEqual(roles, ["Consultant", "Contact Practitioner", "Surgeon"])

    def test_E4_referral_adds_provider_charge(self):
        system, course = system_with_course("CL-0103", kind="external")
        system.add_treatment_item(course.course_id, consultation())
        system.refer_client(course.course_id, "EH-2", "Cardiac MRI", 650)
        self.assertEqual(system.estimate_cost(course.course_id), 770.0)

    def test_E4_incoming_request_from_other_hospital(self):
        system = build_demo_system(today=TODAY)
        course = system.receive_referral("EH-1", {"name": "Ben Ali"}, "Hip replacement",
                                         0, "ST-02")
        self.assertEqual(course.referrals[0].direction.value, "IN")

    def test_E5_insured_client_charged_through_insurer(self):
        system, course = system_with_course("CL-0101")
        self.assertIsInstance(course.payment_method, InsurancePayment)
        system.add_treatment_item(course.course_id, operation())   # 1200 + 10% = 1320
        self.assertEqual(system.estimate_cost(course.course_id), 1320.0)

    def test_E5_uninsured_client_self_funded(self):
        _, course = system_with_course("CL-0102")
        self.assertIsInstance(course.payment_method, SelfFundedPayment)

    def test_E6_rejected_estimate_is_revised(self):
        system, course = system_with_course("CL-0102")
        cid = course.course_id
        expensive = operation()
        system.add_treatment_item(cid, expensive)
        system.add_treatment_item(cid, consultation())
        system.estimate_cost(cid)
        system.agree_cost(cid, False)
        self.assertEqual(course.status, CourseStatus.PLANNED)
        course.remove_item(expensive)
        self.assertEqual(system.estimate_cost(cid), 120.0)
        system.agree_cost(cid, True)
        self.assertEqual(course.status, CourseStatus.ACTIVE)

    def test_E6_client_cancels(self):
        system, course = system_with_course("CL-0102")
        system.cancel_treatment_course(course.course_id, "Client declined the cost")
        self.assertEqual(course.status, CourseStatus.CANCELLED)


class TestRelatedUseCases(unittest.TestCase):
    def test_long_term_edit_cancel_restart(self):
        system, course = system_with_course("CL-0102", kind="long-term", restart_fee=150)
        cid = course.course_id
        system.add_treatment_item(cid, consultation())
        system.estimate_cost(cid)
        system.agree_cost(cid, True)
        system.edit_treatment_course(cid, "CL-0102", new_end=TODAY + timedelta(days=90))
        system.cancel_treatment_course(cid, "Travelling", by_id="ST-01")
        self.assertEqual(system.restart_treatment_course(cid), 150)
        self.assertEqual(course.payment_method.payments[-1].amount, 150)

    def test_only_long_term_courses_restart(self):
        system, course = system_with_course("CL-0102")
        with self.assertRaises(TypeError):
            system.restart_treatment_course(course.course_id)

    def test_repeat_prescriptions_generated_and_suspended(self):
        system, course = system_with_course("CL-0102", kind="long-term")
        repeat = RepeatPrescription(medicine("Atorvastatin"), "daily", 3, "Chelsea")
        system.add_treatment_item(course.course_id, repeat)
        self.assertEqual(len(system.generate_repeat_prescriptions()), 1)
        system.suspend_prescription(course.course_id, repeat.item_id)
        self.assertEqual(system.generate_repeat_prescriptions(), [])
        system.cancel_prescription(course.course_id, repeat.item_id)
        self.assertEqual(repeat.status, PrescriptionStatus.CANCELLED)

    def test_switch_to_insurance_during_course(self):
        system, course = system_with_course("CL-0101")
        course.set_payment_method(SelfFundedPayment(course.client))
        system.switch_to_insurance(course.course_id)
        self.assertIsInstance(course.payment_method, InsurancePayment)

    def test_site_manager_lists_all_courses(self):
        system, _ = system_with_course("CL-0102")
        appt = system.request_appointment("CL-0103", AppointmentType.WALK_IN, TODAY)
        system.start_treatment_course(appt.appt_id, "ST-02")
        manager = system.find_staff("ST-90")
        self.assertIsInstance(manager, SiteManager)
        self.assertEqual(len(manager.request_course_list(system)), 2)

    def test_history_filtered_by_category_and_period(self):
        system = build_demo_system(today=TODAY)
        report = system.print_medical_history("CL-0101", TreatmentCategory.VACCINATION,
                                              date(2025, 1, 1), date(2025, 12, 31))
        self.assertEqual(len(report.lines), 1)
        self.assertIn("Influenza", report.lines[0])

    def test_appointment_begins_only_one_course(self):
        system, course = system_with_course("CL-0102")
        with self.assertRaises(OCLViolation) as ctx:
            system.start_treatment_course(course.appointment.appt_id, "ST-01")
        self.assertEqual(ctx.exception.name, "OneCoursePerAppointment")

    def test_surgeon_cannot_lead_course(self):
        system = build_demo_system(today=TODAY)
        appt = system.request_appointment("CL-0102", AppointmentType.WALK_IN, TODAY)
        with self.assertRaises(OCLViolation):
            system.start_treatment_course(appt.appt_id, "ST-10")


if __name__ == "__main__":
    unittest.main()
