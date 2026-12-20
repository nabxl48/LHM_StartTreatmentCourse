"""MedicalHistory and MedicalRecord (Client 1 -- 1 MedicalHistory 1 -- 0..* MedicalRecord)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

from .enums import TreatmentCategory


@dataclass(frozen=True)
class MedicalRecord:
    record_id: str
    category: TreatmentCategory
    record_date: date
    description: str


@dataclass
class Report:
    """A printed report (the output of MedicalHistory.print)."""
    title: str
    lines: List[str] = field(default_factory=list)

    def __str__(self) -> str:
        underline = "-" * len(self.title)
        return "\n".join([self.title, underline, *self.lines])


class MedicalHistory:
    """Composed by Client: it is created with the client and cannot exist alone."""

    def __init__(self, owner_name: str) -> None:
        self._owner_name = owner_name
        self._records: List[MedicalRecord] = []

    def add_record(self, record: MedicalRecord) -> None:
        self._records.append(record)

    def get_records(self, category: Optional[TreatmentCategory] = None,
                    date_from: Optional[date] = None,
                    date_to: Optional[date] = None) -> List[MedicalRecord]:
        """Records filtered by treatment category and time period, oldest first."""
        result = [
            r for r in self._records
            if (category is None or r.category == category)
            and (date_from is None or r.record_date >= date_from)
            and (date_to is None or r.record_date <= date_to)
        ]
        return sorted(result, key=lambda r: r.record_date)

    def print(self, category: Optional[TreatmentCategory] = None,
              date_from: Optional[date] = None,
              date_to: Optional[date] = None) -> Report:
        """Step 4 of the use case: print the history by category and time period."""
        report = Report(f"Medical history: {self._owner_name}")
        for r in self.get_records(category, date_from, date_to):
            report.lines.append(
                f"{r.record_date.isoformat()}  {r.category.value:<15} {r.description}")
        if not report.lines:
            report.lines.append("No records for the selected category and period.")
        return report

    def __len__(self) -> int:
        return len(self._records)
