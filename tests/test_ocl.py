"""
Unit tests for the OCL constraints on TreatmentCourse.

Each test names the OCL constraint it checks, so the table of business rules
in the report can be traced to a test (requirement -> OCL -> code -> test).
"""
import unittest
from datetime import date, timedelta

from lhm import (CourseStatus, ExternalServiceCourse, LongTermCourse, OCLViolation,
                 StandardCourse, Surgeon)
from lhm.ocl import Invariants, post, pre
from tests.fixtures import (consultation, make_client, make_lead, make_surgeon, medicine,
                            operation)

START = date(2026, 11, 26)


def course(cls=StandardCourse, allergies=None, **kwargs):
    return cls("TC-T", make_client(allergies), make_lead(), start_date=START, **kwargs)


def active(cls=StandardCourse, **kwargs):
    c = course(cls, **kwargs)
    c.add_item(consultation())
    c.estimate_cost()
    c.agree_cost(True)
    return c


class OCLTestCase(unittest.TestCase):
    def assertViolates(self, name, kind, fn, *args, **kwargs):
        with self.assertRaises(OCLViolation) as ctx:
            fn(*args, **kwargs)
        self.assertEqual((ctx.exception.name, ctx.exception.kind), (name, kind))


class TestOCLFramework(OCLTestCase):
    """The decorators themselves: pre, post with @pre values, inherited invariants."""

    def test_pre_post_and_invariants(self):
        class Counter(Invariants):
            INVARIANTS = (("NotNegative", lambda c: c.n >= 0),)

            def __init__(self):
                self.n = 0

            @pre("Positive", lambda s, k: k > 0)
            @post("Increased", lambda s, r, old, k: s.n == old + k, capture=lambda s: s.n)
            def add(self, k):
                self.n += k

            @post("Broken", lambda s, r, old: False)
            def broken(self):
                pass

        c = Counter()
        c.add(3)
        self.assertEqual(c.n, 3)
        self.assertViolates("Positive", "pre", c.add, -1)
        self.assertEqual(c.n, 3)                       # a failed precondition changes nothing
        self.assertViolates("Broken", "post", c.broken)
        c.n = -1
        self.assertViolates("NotNegative", "inv", c.check_invariants)

    def test_invariants_are_inherited(self):
        names = [n for n, _ in LongTermCourse.all_invariants()]
        self.assertIn("EndAfterStart", names)           # from TreatmentCourse
        self.assertIn("RestartFeeNotNegative", names)   # from LongTermCourse


class TestCourseInvariants(OCLTestCase):
    def test_end_date_after_start_date(self):
        self.assertViolates("EndAfterStart", "inv", course, planned_end_date=START)

    def test_lead_must_be_contact_practitioner(self):
        self.assertViolates("OneLeadPractitioner", "inv", StandardCourse,
                            "TC-T", make_client(), make_surgeon())

    def test_restart_fee_not_negative(self):
        self.assertViolates("RestartFeeNotNegative", "inv", course, LongTermCourse,
                            restart_fee=-5)

    def test_new_course_is_planned_and_valid(self):
        c = course()
        self.assertEqual(c.status, CourseStatus.PLANNED)
        self.assertTrue(c.check_invariants())


class TestAddItem(OCLTestCase):
    def test_item_added_post_condition(self):
        c = course()
        c.add_item(operation())
        self.assertEqual(len(c.items), 1)

    def test_allergy_conflict_is_refused(self):
        c = course(allergies=["Penicillin"])
        self.assertViolates("NoAllergyConflict", "pre", c.add_item, medicine("penicillin"))
        self.assertEqual(c.items, [])

    def test_safe_medicine_is_accepted(self):
        c = course(allergies=["Penicillin"])
        c.add_item(medicine("Paracetamol"))
        self.assertEqual(len(c.items), 1)

    def test_cannot_add_to_cancelled_course(self):
        c = course()
        c.cancel("no longer needed")
        self.assertViolates("CourseOpen", "pre", c.add_item, consultation())

    def test_items_list_cannot_be_changed_from_outside(self):
        c = course()
        c.items.append(operation())                 # changes a copy only (encapsulation)
        self.assertEqual(c.items, [])


class TestEstimateAndAgree(OCLTestCase):
    def test_estimate_needs_items(self):
        self.assertViolates("HasItems", "pre", course().estimate_cost)

    def test_agree_needs_estimate(self):
        c = course()
        c.add_item(consultation())
        self.assertViolates("Estimated", "pre", c.agree_cost, True)

    def test_adding_item_clears_old_estimate(self):
        c = course()
        c.add_item(consultation())
        c.estimate_cost()
        c.add_item(operation())
        self.assertIsNone(c.estimated_cost)

    def test_agreed_course_becomes_active(self):
        c = active()
        self.assertEqual(c.status, CourseStatus.ACTIVE)
        self.assertEqual(c.agreed_cost, c.estimated_cost)

    def test_rejected_cost_keeps_course_planned(self):
        c = course()
        c.add_item(consultation())
        c.estimate_cost()
        self.assertFalse(c.agree_cost(False))
        self.assertEqual(c.status, CourseStatus.PLANNED)
        self.assertIsNone(c.agreed_cost)

    def test_complex_course_needs_surgical_team(self):
        c = course(is_complex=True)
        c.add_item(operation())
        c.estimate_cost()
        self.assertViolates("ComplexHasTeam", "pre", c.agree_cost, True)
        c.assign_surgical_team([make_surgeon()])
        self.assertTrue(c.agree_cost(True))

    def test_external_course_needs_referral(self):
        c = course(ExternalServiceCourse)
        c.add_item(consultation())
        c.estimate_cost()
        self.assertViolates("HasReferral", "pre", c.agree_cost, True)


class TestPractitioners(OCLTestCase):
    def test_unavailable_practitioner_refused(self):
        s = make_surgeon()
        s.set_available(False)
        self.assertViolates("PractitionerAvailable", "pre", course().allocate_practitioner, s)

    def test_practitioner_not_allocated_twice(self):
        c = course()
        self.assertViolates("NotAllocated", "pre", c.allocate_practitioner, c.lead)

    def test_team_only_for_complex_course(self):
        self.assertViolates("IsComplex", "pre", course().assign_surgical_team, [make_surgeon()])

    def test_team_must_be_specialists(self):
        c = course(is_complex=True)
        self.assertViolates("SpecialistTeam", "pre", c.assign_surgical_team, [])
        self.assertViolates("SpecialistTeam", "pre", c.assign_surgical_team, [make_lead()])


class TestDurationCancelComplete(OCLTestCase):
    def test_change_duration(self):
        c = active()
        c.change_duration(START + timedelta(days=90))
        self.assertEqual(c.planned_end_date, START + timedelta(days=90))
        self.assertViolates("EndAfterStart", "pre", c.change_duration, START - timedelta(days=1))

    def test_cancel_needs_reason(self):
        self.assertViolates("ReasonGiven", "pre", course().cancel, "  ")

    def test_complete_records_final_cost_and_date(self):
        c = active()
        c.complete(150.0, START + timedelta(days=10))
        self.assertEqual((c.status, c.final_cost), (CourseStatus.COMPLETED, 150.0))

    def test_complete_only_active_course(self):
        self.assertViolates("IsActive", "pre", course().complete, 10, START)

    def test_completion_date_not_before_start(self):
        self.assertViolates("ValidCompletion", "pre", active().complete, 10,
                            START - timedelta(days=1))

    def test_completed_course_cannot_be_cancelled(self):
        c = active()
        c.complete(100, START)
        self.assertViolates("CourseOpen", "pre", c.cancel, "too late")


class TestLongTermCourse(OCLTestCase):
    def test_restart_only_after_cancel_or_complete(self):
        self.assertViolates("Restartable", "pre", active(LongTermCourse).restart)

    def test_restart_post_condition(self):
        c = active(LongTermCourse, restart_fee=200)
        c.cancel("paused")
        self.assertEqual(c.restart(), 200)
        self.assertEqual((c.status, c.restart_count), (CourseStatus.ACTIVE, 1))
        self.assertIsNone(c.cancel_reason)

    def test_only_client_or_practitioners_may_edit(self):
        c = active(LongTermCourse)
        stranger = Surgeon("ST-X", "Not on course", "x")
        self.assertViolates("AuthorisedEditor", "pre", c.edit, stranger,
                            START + timedelta(days=5))
        c.edit(c.client, START + timedelta(days=5))
        self.assertEqual(c.planned_end_date, START + timedelta(days=5))
        self.assertViolates("AuthorisedEditor", "pre", c.cancel_by, stranger, "x")


if __name__ == "__main__":
    unittest.main()
