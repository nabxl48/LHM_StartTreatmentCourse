# LH Medical (LHM): Start Treatment Course

CP6UA19O Applied Software Engineering, Assignment 2 (Nabeel Mohammed, 33151114).

This is a Python implementation of the **Start Treatment Course** use case. It is built
from the Assignment 1 design report: the class diagram (Figure 2), the Bridge pattern
(Figure 4), the use case scenario and its alternative flows E1–E6, and the sequence
diagram (Figure 3).

## Requirements
- Python 3.10 or later.
- Only the standard library is used. `pytest` and `coverage` are optional.

## How to run
```bash
cd LHM_StartTreatmentCourse
python main.py                                    # runs the five demonstration scenarios
python -m unittest discover -s tests -t . -v      # runs all 77 tests
python run_tests.py                               # the same, as one script (VS Code: Run Python File)
python -m pytest -q                               # optional, if pytest is installed
python -m coverage run --source=lhm -m unittest discover -s tests -t .
python -m coverage report -m                      # optional, about 95% statement coverage
```

## Project structure
| File | Contents | Where it comes from in the A1 report |
|---|---|---|
| `lhm/system.py` | `LHMSystem`, the «control» facade with one method per use case step | Task 2, class 1; Task 3 |
| `lhm/course.py` | `TreatmentCourse` (Bridge **Abstraction**); `StandardCourse`, `LongTermCourse` and `ExternalServiceCourse` (Refined Abstractions) | Task 4 |
| `lhm/payment.py` | `PaymentMethod` (Bridge **Implementor**); `SelfFundedPayment` and `InsurancePayment` (Concrete Implementors) | Task 4 |
| `lhm/items.py` | `ICostable`, the abstract `TreatmentItem` and its seven subclasses, `RepeatPrescription`, `Document` | Task 2, class 4 |
| `lhm/people.py` | `Person`, `Client`, `Staff`, `Practitioner`, `ContactPractitioner`, `Surgeon`, `Consultant`, `SiteManager` | Task 2, class 2 |
| `lhm/history.py` | `MedicalHistory`, `MedicalRecord`, `Report` | Task 2, class 5 |
| `lhm/insurance.py` | `Insurer`, `InsurancePolicy` (surcharges by treatment type and medicine) | Task 2, class 6 |
| `lhm/services.py` | `Appointment`, `Notification`, `ExternalHospital`, `Referral` | Task 2, classes 7–8 |
| `lhm/enums.py` | `CourseStatus`, `AppointmentType`, `ReferralDirection`, `TreatmentCategory`, ... | Task 2, class 8 |
| `lhm/ocl.py` | The OCL engine: `@pre`, `@post` (with `@pre` values), `Invariants`, `OCLViolation` | Assignment 2, Task 2 |
| `lhm/seed.py` | Seed and test data: clients, staff, insurers, policies, hospitals, records | Assignment 2, Task 3 |
| `tests/` | `test_items.py`, `test_bridge.py`, `test_ocl.py`, `test_system.py`, `fixtures.py` | Assignment 2, Task 3 |

## Bridge pattern
```
TreatmentCourse (Abstraction)  ── payment ──▶  PaymentMethod (Implementor)
  ├─ StandardCourse                             ├─ SelfFundedPayment
  ├─ LongTermCourse      (+ restart fee)        └─ InsurancePayment (+ surcharges)
  └─ ExternalServiceCourse (+ provider charges)

calculate_charge() = payment.compute_charge(item_total() + extra_charges(), items)
```
The 3 course types and 2 payment types need 5 classes, not 6 combined subclasses.
The payment method can also be switched while the program runs (`set_payment_method`,
`LHMSystem.switch_to_insurance`).
