# Business rules and OCL constraints: Start Treatment Course

Every constraint below is implemented in the code: as an `INVARIANTS` entry for `inv`, and with the
`@pre`/`@post` decorators for preconditions and postconditions. Each one is checked by a test in
`tests/`, and a broken constraint raises `OCLViolation` with the constraint's name.

## Business rules
| # | Business rule (from the case study and the A1 use case) | OCL name | Code | Test |
|---|---|---|---|---|
| BR1 | A course is led by exactly one contact practitioner | `OneLeadPractitioner` (inv) | `course.py` | `test_lead_must_be_contact_practitioner` |
| BR2 | The planned end date is after the start date; the duration can change at any time | `EndAfterStart` (inv, pre) | `course.py` | `test_end_date_after_start_date`, `test_change_duration` |
| BR3 | A course cannot become ACTIVE without at least one treatment item | `ActiveHasItems` (inv), `HasItems` (pre) | `course.py` | `test_estimate_needs_items` |
| BR4 | No medicine may contain an ingredient the client is allergic to | `NoAllergyConflict` (inv, pre) | `course.py` | `test_allergy_conflict_is_refused`, `test_E2_allergy_warning` |
| BR5 | A complex treatment needs at least one surgeon or consultant | `ComplexHasTeam` (inv, pre), `SpecialistTeam` (pre) | `course.py` | `test_complex_course_needs_surgical_team` |
| BR6 | The client agrees the estimated cost at the start of the treatment | `Estimated` (pre), `AgreementApplied` (post) | `course.py` | `test_agreed_course_becomes_active` |
| BR7 | Costs and fees are never negative | `CostsNotNegative`, `CostNotNegative`, `RatesNotNegative`, `ProviderChargeNotNegative` (inv) | `course.py`, `items.py`, `insurance.py`, `services.py` | `test_negative_cost_breaks_invariant` |
| BR8 | The final cost and completion date are recorded at the end | `CompletedHasFinalCost` (inv), `CourseCompleted` (post) | `course.py` | `test_complete_records_final_cost_and_date` |
| BR9 | Restarting an existing course adds a restart fee | `Restartable` (pre), `Restarted` (post) | `course.py` | `test_restart_post_condition` |
| BR10 | Long-term courses may be edited or cancelled only by the client or the course's practitioners | `AuthorisedEditor` (pre) | `course.py` | `test_only_client_or_practitioners_may_edit` |
| BR11 | Services from other hospitals add the provider's charge | `HasReferral` (pre), `ReferralAdded` (post) | `course.py` | `test_E4_referral_adds_provider_charge` |
| BR12 | Insurance surcharges apply only while the policy is valid | `PolicyValid` (pre), `ValidPeriod` (inv) | `payment.py`, `insurance.py` | `test_expired_policy_cannot_be_charged` |
| BR13 | Repeat prescriptions are issued up to their limit, and only while active | `RepeatLimit` (inv), `RepeatAllowed` (pre), `RepeatCounted` (post) | `items.py` | `test_repeat_generated_until_limit` |
| BR14 | A practitioner may suspend or cancel a prescription at any time | `PrescriptionActive`, `NotCancelled` (pre) | `items.py` | `test_cancel_and_cannot_cancel_twice` |
| BR15 | An appointment begins at most one course (multiplicity 0..1) | `OneCoursePerAppointment` (pre) | `services.py` | `test_appointment_begins_only_one_course` |
| BR16 | A client has exactly one medical history (multiplicity 1) | `OneHistory` (inv) | `people.py` | invariant checked on every `Client` |

## OCL statements
```ocl
context TreatmentCourse
inv OneLeadPractitioner: self.lead.oclIsKindOf(ContactPractitioner)
inv EndAfterStart: self.plannedEndDate->notEmpty() implies self.plannedEndDate > self.startDate
inv ActiveHasItems: self.status <> CourseStatus::PLANNED implies self.items->size() >= 1
inv CostsNotNegative: self.estimatedCost >= 0 and self.agreedCost >= 0 and self.finalCost >= 0
inv ComplexHasTeam: (self.isComplex and self.status = CourseStatus::ACTIVE) implies
    self.practitioners->exists(p | p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
inv CompletedHasFinalCost: self.status = CourseStatus::COMPLETED implies
    self.finalCost->notEmpty() and self.completionDate->notEmpty()
inv NoAllergyConflict: self.items->select(i | i.oclIsTypeOf(Medicine))
    ->forAll(m | not self.client.allergies->includes(m.oclAsType(Medicine).activeIngredient))

context TreatmentCourse::addItem(item : TreatmentItem)
pre CourseOpen: self.status = CourseStatus::PLANNED or self.status = CourseStatus::ACTIVE
pre NoAllergyConflict: item.oclIsTypeOf(Medicine) implies
    not self.client.allergies->includes(item.oclAsType(Medicine).activeIngredient)
post ItemAdded: self.items->size() = self.items@pre->size() + 1 and self.items->includes(item)

context TreatmentCourse::allocatePractitioner(p : Practitioner)
pre PractitionerAvailable: p.isAvailable()
pre NotAllocated: self.practitioners->excludes(p)
post PractitionerAdded: self.practitioners->size() = self.practitioners@pre->size() + 1

context TreatmentCourse::assignSurgicalTeam(team : Set(Practitioner))
pre IsComplex: self.isComplex
pre SpecialistTeam: team->notEmpty() and
    team->forAll(p | p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
post TeamAllocated: team->forAll(p | self.practitioners->includes(p))

context TreatmentCourse::estimateCost() : Real
pre HasItems: self.items->notEmpty() and self.status = CourseStatus::PLANNED
post EstimateStored: result = self.estimatedCost and
    result >= self.items->collect(i | i.getCost())->sum()

context TreatmentCourse::agreeCost(agreed : Boolean) : Boolean
pre Estimated: self.status = CourseStatus::PLANNED and self.estimatedCost->notEmpty()
pre ComplexHasTeam: self.isComplex implies
    self.practitioners->exists(p | p.oclIsKindOf(Surgeon) or p.oclIsKindOf(Consultant))
post AgreementApplied: (agreed implies self.status = CourseStatus::ACTIVE
        and self.agreedCost = self.estimatedCost)
    and (not agreed implies self.status = CourseStatus::PLANNED and self.agreedCost->isEmpty())

context TreatmentCourse::changeDuration(newEnd : Date)
pre EndAfterStart: newEnd > self.startDate
post DurationChanged: self.plannedEndDate = newEnd

context TreatmentCourse::cancel(reason : String)
pre ReasonGiven: reason.size() > 0
post CourseCancelled: self.status = CourseStatus::CANCELLED and self.cancelReason = reason

context TreatmentCourse::complete(finalCost : Real, completed : Date)
pre IsActive: self.status = CourseStatus::ACTIVE
pre ValidCompletion: finalCost >= 0 and completed >= self.startDate
post CourseCompleted: self.status = CourseStatus::COMPLETED and self.finalCost = finalCost
    and self.completionDate = completed

context LongTermCourse
inv RestartFeeNotNegative: self.restartFee >= 0 and self.restartCount >= 0

context LongTermCourse::restart() : Real
pre Restartable: self.status = CourseStatus::CANCELLED or self.status = CourseStatus::COMPLETED
post Restarted: self.status = CourseStatus::ACTIVE and
    self.restartCount = self.restartCount@pre + 1 and result = self.restartFee

context LongTermCourse::edit(by : Person, newEnd : Date)
pre AuthorisedEditor: by = self.client or self.practitioners->includes(by)

context ExternalServiceCourse::agreeCost(agreed : Boolean) : Boolean
pre HasReferral: self.referrals->notEmpty()

context InsurancePayment::computeCharge(amount : Real, items : Set(TreatmentItem)) : Real
pre PolicyValid: self.policy.isValid()
post: result = amount + items->collect(i | self.policy.calculateSurcharge(i))->sum()

context RepeatPrescription
inv RepeatLimit: self.repeatsIssued >= 0 and self.repeatsIssued <= self.maxRepeats

context RepeatPrescription::generateRepeat() : Prescription
pre RepeatAllowed: self.status = PrescriptionStatus::ACTIVE and self.repeatsIssued < self.maxRepeats
post RepeatCounted: self.repeatsIssued = self.repeatsIssued@pre + 1

context Appointment::beginCourse(c : TreatmentCourse)
pre OneCoursePerAppointment: self.course->isEmpty()      -- multiplicity 0..1
post CourseLinked: self.course = c

context Client
inv OneHistory: self.history->size() = 1                 -- multiplicity 1
```
