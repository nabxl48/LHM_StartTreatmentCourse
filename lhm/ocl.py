"""
OCL (Object Constraint Language) support for the LHM system.

The OCL statements written in the report are implemented here as three
reusable building blocks:

* ``Invariants`` - a mixin. A class lists its OCL invariants (``inv``) in an
  ``INVARIANTS`` tuple and ``check_invariants()`` evaluates every invariant of
  the class and of its parent classes.
* ``@pre``  - a decorator for an OCL precondition (``pre:``). It is evaluated
  before the operation runs; if it is false the operation is not executed.
* ``@post`` - a decorator for an OCL postcondition (``post:``). ``capture``
  stores the values the postcondition needs from *before* the call, which is
  how the OCL ``@pre`` keyword (e.g. ``self.items@pre->size()``) is implemented.

A failed constraint raises ``OCLViolation``, naming the constraint, so a test
can check exactly which business rule was broken.
"""
from __future__ import annotations

import functools
from typing import Any, Callable, Iterable, Optional, Tuple


class OCLViolation(Exception):
    """Raised when an OCL invariant, precondition or postcondition is false."""

    def __init__(self, kind: str, name: str, context: str, detail: str = "") -> None:
        self.kind = kind          # "inv", "pre" or "post"
        self.name = name          # name of the constraint, e.g. "NoAllergyConflict"
        self.context = context    # OCL context, e.g. "TreatmentCourse::addItem"
        message = f"OCL {kind} '{name}' violated in {context}"
        if detail:
            message += f": {detail}"
        super().__init__(message)


Invariant = Tuple[str, Callable[[Any], bool]]


class Invariants:
    """Mixin that evaluates the OCL invariants declared by a class.

    Example::

        class TreatmentCourse(Invariants):
            INVARIANTS = (
                ("EndAfterStart", lambda c: c.planned_end_date > c.start_date),
            )
    """

    INVARIANTS: Tuple[Invariant, ...] = ()

    @classmethod
    def all_invariants(cls) -> Iterable[Invariant]:
        """Invariants of this class and its parents (OCL invariants are inherited)."""
        seen = set()
        for klass in reversed(cls.__mro__):
            for name, predicate in klass.__dict__.get("INVARIANTS", ()):
                if name not in seen:
                    seen.add(name)
                    yield name, predicate

    def check_invariants(self) -> bool:
        for name, predicate in self.all_invariants():
            if not predicate(self):
                raise OCLViolation("inv", name, type(self).__name__)
        return True


def _context(obj: Any, fn: Callable) -> str:
    return f"{type(obj).__name__}::{fn.__name__}"


def pre(name: str, condition: Callable[..., bool]) -> Callable:
    """OCL precondition. ``condition(self, *args, **kwargs)`` must be true."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            if not condition(self, *args, **kwargs):
                raise OCLViolation("pre", name, _context(self, fn))
            return fn(self, *args, **kwargs)

        return wrapper

    return decorator


def post(name: str, condition: Callable[..., bool],
         capture: Optional[Callable[[Any], Any]] = None) -> Callable:
    """OCL postcondition.

    ``condition(self, result, old, *args, **kwargs)`` must be true after the
    call. ``result`` is the OCL ``result`` keyword and ``old`` holds the value
    returned by ``capture(self)`` before the call (the OCL ``@pre`` values).
    """

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            old = capture(self) if capture else None
            result = fn(self, *args, **kwargs)
            if not condition(self, result, old, *args, **kwargs):
                raise OCLViolation("post", name, _context(self, fn))
            return result

        return wrapper

    return decorator


def keeps_invariants(fn: Callable) -> Callable:
    """Checks every class invariant after an operation that changes state."""

    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        result = fn(self, *args, **kwargs)
        self.check_invariants()
        return result

    return wrapper
