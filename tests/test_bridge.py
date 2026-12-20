"""Unit tests for the Bridge pattern: course types (abstraction) x payment methods (implementor)."""
import unittest
from datetime import date

from lhm import (ExternalHospital, ExternalServiceCourse, InsurancePayment, LongTermCourse,
                 OCLViolation, PaymentMethod, Referral, ReferralDirection, SelfFundedPayment,
                 StandardCourse, TreatmentCourse)
from tests.fixtures import consultation, make_client, make_lead, make_policy, operation

HOSPITAL = ExternalHospital("EH-T", "Partner Hospital")


def build(course_cls, payment_kind, client=None):
    client = client or make_client()
    payment = (SelfFundedPayment(client) if payment_kind == "self"
               else InsurancePayment(make_policy(client)))
    course = course_cls("TC-T", client, make_lead(), payment=payment)
    course.add_item(operation())        # 1200, 10% surcharge = 120
    course.add_item(consultation())     # 120,  5% surcharge = 6
    if course_cls is ExternalServiceCourse:
        course.add_referral(Referral("RF-T", HOSPITAL, ReferralDirection.OUT, "MRI", 300))
    return course


class TestBridgeStructure(unittest.TestCase):
    def test_abstraction_and_implementor_are_abstract(self):
        with self.assertRaises(TypeError):
            TreatmentCourse("x", make_client(), make_lead())
        with self.assertRaises(TypeError):
            PaymentMethod()

    def test_default_implementor_is_self_funded(self):
        course = StandardCourse("TC-T", make_client(), make_lead())
        self.assertIsInstance(course.payment_method, SelfFundedPayment)


class TestBridgeCombinations(unittest.TestCase):
    EXPECTED = {
        (StandardCourse, "self"): 1320.00,
        (StandardCourse, "insurance"): 1446.00,
        (LongTermCourse, "self"): 1320.00,
        (LongTermCourse, "insurance"): 1446.00,
        (ExternalServiceCourse, "self"): 1620.00,       # + provider charge 300
        (ExternalServiceCourse, "insurance"): 1746.00,
    }

    def test_every_course_type_works_with_every_payment_method(self):
        for (course_cls, kind), expected in self.EXPECTED.items():
            with self.subTest(course=course_cls.__name__, payment=kind):
                self.assertAlmostEqual(build(course_cls, kind).calculate_charge(), expected)

    def test_switching_payment_method_at_run_time(self):
        client = make_client()
        course = build(StandardCourse, "self", client)
        self.assertEqual(course.calculate_charge(), 1320.00)
        course.set_payment_method(InsurancePayment(make_policy(client)))
        self.assertEqual(course.calculate_charge(), 1446.00)

    def test_restart_fee_is_added_by_long_term_course(self):
        course = build(LongTermCourse, "self")
        course.estimate_cost()
        course.agree_cost(True)
        course.cancel("paused")
        self.assertEqual(course.restart(), 150.0)
        self.assertEqual(course.calculate_charge(), 1470.00)


class TestPaymentImplementors(unittest.TestCase):
    def test_self_funded_payment_records_the_client_as_payer(self):
        client = make_client()
        payment = SelfFundedPayment(client)
        self.assertTrue(payment.process_payment(100))
        self.assertEqual(payment.payments[0].payer, client.name)

    def test_negative_payment_is_refused(self):
        self.assertFalse(SelfFundedPayment(make_client()).process_payment(-1))

    def test_insurance_payment_claims_from_insurer(self):
        client = make_client()
        policy = make_policy(client)
        payment = InsurancePayment(policy)
        self.assertTrue(payment.process_payment(500))
        self.assertEqual(policy.insurer.claims, [("POL-T", 500)])

    def test_expired_policy_cannot_be_charged(self):
        client = make_client()
        expired = make_policy(client, start=date(2020, 1, 1), end=date(2021, 1, 1))
        payment = InsurancePayment(expired)
        with self.assertRaises(OCLViolation) as ctx:
            payment.compute_charge(100, [])
        self.assertEqual(ctx.exception.name, "PolicyValid")
        self.assertFalse(payment.process_payment(100))


if __name__ == "__main__":
    unittest.main()
