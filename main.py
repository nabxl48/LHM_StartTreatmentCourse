"""
Demonstration of the Start Treatment Course use case (run: python main.py).

Scenario 1 follows the main success scenario (steps 1-12) with E2, E3 and E5.
Scenario 2 shows E1 (new client) and E6 (client rejects the cost).
Scenario 3 shows the Bridge pattern: every course type with every payment type.
Scenario 4 shows a long-term course being cancelled and restarted (restart fee).
Scenario 5 shows E4, a referral to another hospital, and the Site Manager's list.
"""
from datetime import date, timedelta

from lhm import (AppointmentType, CheckUp, Client, Consultation, ContactPractitioner,
                 ExternalServiceCourse, InsurancePayment, LongTermCourse, Medicine,
                 OCLViolation, Operation, Referral, ReferralDirection, RepeatPrescription,
                 SelfFundedPayment,
                 StandardCourse, TabletType, Vaccination)
from lhm.seed import build_demo_system


def title(text: str) -> None:
    print(f"\n{'=' * 70}\n{text}\n{'=' * 70}")


def scenario_1(system) -> None:
    title("Scenario 1: Start Treatment Course - Aisha Khan (insured, complex)")
    today = system.today
    appt = system.request_appointment("CL-0101", AppointmentType.WALK_IN, today)       # 1
    course = system.start_treatment_course(appt.appt_id, "ST-01", is_complex=True,     # 2-6
                                           planned_end_date=today + timedelta(days=60))
    print(f"Step 3  course created: {course.summary()}")
    print("Step 4  printed history:\n" + "\n".join("        " + l for l in
                                                     str(course.history_report).splitlines()))
    print(f"Step 5  allergies: {system.analyse_allergies('CL-0101')}")
    system.assign_surgical_team(course.course_id, ["ST-10", "ST-20"])                 # E3
    print(f"E3      team: {[p.name for p in course.practitioners]}")

    system.add_treatment_item(course.course_id, Consultation("Orthopaedic consultation", 180, 45, 20))
    system.add_treatment_item(course.course_id, Operation("Knee arthroscopy", 2400, 2, 350))
    system.add_treatment_item(course.course_id, CheckUp("Post-operative check-up", 90))
    try:                                                                               # E2
        system.add_treatment_item(course.course_id,
                                  Medicine("Amoxicillin 500mg", "Penicillin", TabletType.CAPSULE, 21, 0.6))
    except OCLViolation as err:
        print(f"E2      {err}")
    system.add_treatment_item(course.course_id,
                              Medicine("Paracetamol 500mg", "Paracetamol", TabletType.TABLET, 32, 0.15, 3))
    print(f"Step 7  items: {len(course.items)}, item total GBP {course.item_total():.2f}")

    estimate = system.estimate_cost(course.course_id)                                  # 9 (+E5)
    print(f"Step 9  estimate GBP {estimate:.2f} via {type(course.payment_method).__name__} "
          f"({course.payment_method.payer_name()})")
    system.agree_cost(course.course_id, True)                                          # 10-12
    print(f"Step 11 status {course.status.value}, agreed GBP {course.agreed_cost:.2f}")
    print(f"Step 12 notifications sent: {len(system.outbox)}")


def scenario_2(system) -> None:
    title("Scenario 2: New client (E1) who rejects the first estimate (E6)")
    appt = system.request_appointment("CL-9999", AppointmentType.ONLINE, system.today,
                                      new_client={"name": "Tom Reed", "contact_no": "07700 900444"})
    print(f"E1      registered {appt.client!r}")
    course = system.start_treatment_course(appt.appt_id, "ST-02")
    cid = course.course_id
    vaccine = Vaccination("Travel vaccination", 60, "Hepatitis A", variable_fee=25)
    system.add_treatment_item(cid, vaccine)
    system.add_treatment_item(cid, Consultation("Travel health consultation", 120, 30, 15))
    print(f"Step 9  estimate GBP {system.estimate_cost(cid):.2f}")
    system.agree_cost(cid, False)
    print(f"E6      rejected - status {course.status.value}; practitioner revises the items")
    course.remove_item(vaccine)
    print(f"Step 9  new estimate GBP {system.estimate_cost(cid):.2f}")
    system.agree_cost(cid, True)
    print(f"Step 11 status {course.status.value}")


def scenario_3() -> None:
    title("Scenario 3: Bridge pattern - 3 course types x 2 payment methods")
    system = build_demo_system()
    aisha = system.find_client("CL-0101")
    lead = ContactPractitioner("ST-X", "Dr Demo", "GP")
    policy = aisha.valid_policy()
    print(f"{'Course type':<18}{'Payment method':<20}{'Items':>10}{'Extras':>10}{'Charge':>10}")
    for course_cls in (StandardCourse, LongTermCourse, ExternalServiceCourse):
        for payment in (SelfFundedPayment(aisha), InsurancePayment(policy)):
            course = course_cls("DEMO", aisha, lead, payment=payment)
            course.add_item(Operation("Knee arthroscopy", 2400, 2, 350))
            course.add_item(Consultation("Consultation", 180, 45, 20))
            if isinstance(course, ExternalServiceCourse):
                course.add_referral(Referral("R", system.find_hospital("EH-1"),
                                             ReferralDirection.OUT, "MRI scan", 450))
            print(f"{course.course_type():<18}{type(payment).__name__:<20}"
                  f"{course.item_total():>10.2f}{course.extra_charges():>10.2f}"
                  f"{course.calculate_charge():>10.2f}")


def scenario_4(system) -> None:
    title("Scenario 4: Long-term course - edit, cancel and restart (restart fee)")
    appt = system.request_appointment("CL-0102", AppointmentType.WALK_IN, system.today)
    course = system.start_treatment_course(appt.appt_id, "ST-02", kind="long-term",
                                           restart_fee=150,
                                           planned_end_date=system.today + timedelta(days=180))
    cid = course.course_id
    statin = Medicine("Atorvastatin 20mg", "Atorvastatin", TabletType.TABLET, 28, 0.4)
    repeat = RepeatPrescription(statin, "1 tablet daily", max_repeats=5,
                                collection_surgery="LHM Chelsea Surgery", base_fee=9.9)
    system.add_treatment_item(cid, Consultation("Cardiology review", 150, 30))
    system.add_treatment_item(cid, repeat)
    system.estimate_cost(cid)
    system.agree_cost(cid, True)
    produced = system.generate_repeat_prescriptions()
    print(f"Repeat prescriptions produced: {len(produced)} (issued {repeat.repeats_issued}/5)")
    system.edit_treatment_course(cid, "CL-0102", new_end=system.today + timedelta(days=240))
    print(f"Edited by client - new end date {course.planned_end_date}")
    system.cancel_treatment_course(cid, "Client moving abroad", by_id="CL-0102")
    print(f"Cancelled - status {course.status.value}, reason: {course.cancel_reason}")
    fee = system.restart_treatment_course(cid)
    print(f"Restarted - status {course.status.value}, restart fee GBP {fee:.2f}, "
          f"charge now GBP {course.calculate_charge():.2f}")


def scenario_5(system) -> None:
    title("Scenario 5: Referral to another hospital (E4) and the Site Manager's list")
    appt = system.request_appointment("CL-0103", AppointmentType.ONLINE, system.today)
    course = system.start_treatment_course(appt.appt_id, "ST-01", kind="external")
    system.add_treatment_item(course.course_id, Consultation("Cardiac assessment", 200, 40))
    system.refer_client(course.course_id, "EH-2", "Cardiac MRI", 650)
    print(f"Estimate with provider charge: GBP {system.estimate_cost(course.course_id):.2f}")
    system.agree_cost(course.course_id, True)
    incoming = system.receive_referral("EH-1", {"name": "Ben Ali"}, "Hip replacement", 0,
                                       "ST-02")
    print(f"Incoming referral created {incoming.course_id} for {incoming.client.name}")
    manager = system.find_staff("ST-90")
    print(f"\n{manager.name} requests the full list of treatment courses:")
    for c in manager.request_course_list(system):
        print("  " + c.summary())
    print(f"\nWarnings logged: {system.warnings}")


if __name__ == "__main__":
    lhm = build_demo_system()
    scenario_1(lhm)
    scenario_2(lhm)
    scenario_3()
    scenario_4(lhm)
    scenario_5(lhm)
