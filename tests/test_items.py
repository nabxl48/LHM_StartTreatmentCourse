"""Unit tests: treatment items, ICostable polymorphism and prescriptions."""
import unittest

from lhm import (CheckUp, ClinicalReport, Document, ICostable, Medicine, OCLViolation,
                 Operation, Prescription, PrescriptionStatus, RepeatPrescription, TabletType,
                 TreatmentCategory, TreatmentItem, Vaccination)
from tests.fixtures import consultation, medicine, operation


class TestItemCosts(unittest.TestCase):
    def test_operation_cost_includes_theatre_time(self):
        self.assertEqual(operation(1000, 2, 100).get_cost(), 1200)

    def test_variable_fee_added_for_consultation_vaccination_and_medicine(self):
        self.assertEqual(consultation(100, 20).get_cost(), 120)
        self.assertEqual(Vaccination("Flu", 40, "Influenza", variable_fee=15).get_cost(), 55)
        self.assertEqual(medicine(qty=10, price=1.5, variable=2).get_cost(), 17)

    def test_checkup_and_report_cost_is_base_fee(self):
        self.assertEqual(CheckUp("Check", 80).get_cost(), 80)
        self.assertEqual(ClinicalReport("Report", 50).get_cost(), 50)

    def test_prescription_cost_is_fee_plus_medicine(self):
        self.assertEqual(Prescription(medicine(qty=10, price=1), "1 daily", 5).get_cost(), 15)

    def test_each_item_has_its_category(self):
        self.assertEqual(operation().category, TreatmentCategory.OPERATION)
        self.assertEqual(medicine().category, TreatmentCategory.MEDICINE)


class TestPolymorphismAndAbstraction(unittest.TestCase):
    def test_abstract_item_cannot_be_created(self):
        with self.assertRaises(TypeError):
            TreatmentItem("abstract", 10)

    def test_all_items_are_costable(self):
        items = [operation(), consultation(), CheckUp("c", 1), medicine(),
                 Vaccination("v", 1, "x"), ClinicalReport("r", 1),
                 Prescription(medicine(), "d")]
        self.assertTrue(all(isinstance(i, ICostable) for i in items))
        # the same call works for every subclass (dynamic binding)
        self.assertEqual(sum(i.get_cost() for i in items), 1343)
        self.assertEqual(len({type(i) for i in items}), 7)


class TestItemInvariants(unittest.TestCase):
    def test_negative_cost_breaks_invariant(self):
        with self.assertRaises(OCLViolation) as ctx:
            CheckUp("bad", -10)
        self.assertEqual(ctx.exception.name, "CostNotNegative")
        self.assertEqual(ctx.exception.kind, "inv")

    def test_medicine_ingredient_is_normalised(self):
        m = Medicine("Amoxil", " Penicillin ", TabletType.CAPSULE, 1, 1)
        self.assertEqual(m.active_ingredient, "penicillin")

    def test_report_aggregates_documents(self):
        report = ClinicalReport("X-ray report", 30)
        doc = Document("D1", "Knee X-ray", "EDMS://uk/123")
        report.attach(doc)
        self.assertIn(doc, report.documents)


class TestPrescriptions(unittest.TestCase):
    def setUp(self):
        self.repeat = RepeatPrescription(medicine(), "1 daily", max_repeats=2,
                                         collection_surgery="Chelsea")

    def test_repeat_generated_until_limit(self):
        self.repeat.generate_repeat()
        self.repeat.generate_repeat()
        self.assertEqual(self.repeat.repeats_issued, 2)
        with self.assertRaises(OCLViolation) as ctx:
            self.repeat.generate_repeat()
        self.assertEqual(ctx.exception.name, "RepeatAllowed")

    def test_suspended_prescription_produces_no_repeat(self):
        self.repeat.suspend()
        self.assertFalse(self.repeat.is_due())
        with self.assertRaises(OCLViolation):
            self.repeat.generate_repeat()
        self.repeat.resume()
        self.assertTrue(self.repeat.is_due())

    def test_cancel_and_cannot_cancel_twice(self):
        self.repeat.cancel()
        self.assertEqual(self.repeat.status, PrescriptionStatus.CANCELLED)
        with self.assertRaises(OCLViolation) as ctx:
            self.repeat.cancel()
        self.assertEqual(ctx.exception.name, "NotCancelled")

    def test_cannot_suspend_cancelled_prescription(self):
        self.repeat.cancel()
        with self.assertRaises(OCLViolation) as ctx:
            self.repeat.suspend()
        self.assertEqual(ctx.exception.name, "PrescriptionActive")

    def test_collection_surgery_can_change(self):
        self.repeat.set_collection_surgery("Kensington")
        self.assertEqual(self.repeat.collection_surgery, "Kensington")


if __name__ == "__main__":
    unittest.main()
