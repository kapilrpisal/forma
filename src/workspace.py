"""A single session's catalogue, decisions and reversible edits."""

from copy import deepcopy
from dataclasses import dataclass

import pandas as pd

from .cleaning import clean_dataset
from .configuration import config_bytes
from .ingestion import check_cell, map_columns, suggested_mapping
from .rules import evaluate
from .schema import AUDIT_COLUMNS, CLEANING_OPTIONS, MAX_CELLS
from .validation import assess_quality
from .values import display_value, product_identifier, utc_timestamp, values_equal


@dataclass
class Preview:
    frame: pd.DataFrame
    audit: pd.DataFrame
    report: dict
    revision: int
    options: dict


def paired(column: str) -> set[str]:
    return {"weight", "unit"} if column in {"weight", "unit"} else {column}


def differences(old: pd.DataFrame, new: pd.DataFrame, operation: str) -> pd.DataFrame:
    changes = []
    for field in old:
        for i, (a, b) in enumerate(zip(old[field], new[field])):
            if not values_equal(a, b):
                changes.append(
                    (
                        i + 1,
                        product_identifier(old, i),
                        field,
                        display_value(a),
                        display_value(b),
                        operation,
                    )
                )
    return pd.DataFrame(changes, columns=AUDIT_COLUMNS)


class HistoryFull(ValueError):
    """Prevent unbounded session growth without discarding previous events."""


class Workspace:
    """Use one undo snapshot. Preserve earlier changes in the event log."""

    def __init__(
        self, raw: pd.DataFrame, name: str, assignments=None, demo=False, *, rules=None
    ):
        self.name = name
        self.demo = demo
        self.raw = raw.reset_index(drop=True).copy(deep=True)
        self.assignments = (
            suggested_mapping(raw) if assignments is None else dict(assignments)
        )
        self.original = map_columns(self.raw, self.assignments)
        self.headers = dict(zip(self.original, self.raw))
        self.fields = dict(zip(self.raw, self.original))
        self.mapping = pd.DataFrame(
            {"Source": self.raw.columns, "Working": self.original.columns}
        )
        self.current = self.original.copy(deep=True)
        # The original Python API retains the fixed benchmark for regression tests.
        self.rules = deepcopy(rules)
        self.before = self.report = self.assess(self.original)
        self.revision = 0
        self.audit = pd.DataFrame(columns=[*AUDIT_COLUMNS, "action", "revision", "utc"])
        self.decisions: dict[tuple[int, str], str] = {}
        self.previous = None
        self.preview: Preview | None = None
        self.modified = 0

    def supplier(self, frame):
        """Restore exact supplier headers by position, even for conflicting aliases."""
        return frame.set_axis(self.raw.columns, axis=1)

    def assess(self, frame):
        if self.rules is None:
            return assess_quality(frame)
        return evaluate(self.supplier(frame), self.assignments, self.rules)

    def set_rules(self, rules):
        config_bytes(self.raw, self.assignments, rules)
        before = evaluate(self.raw, self.assignments, rules)
        report = (
            evaluate(self.supplier(self.current), self.assignments, rules)
            if self.modified
            else before
        )
        self.before, self.report, self.rules = before, report, deepcopy(rules)
        self.revision += 1
        self.preview = None

    def supplier_log(self, log):
        return log.assign(
            column=log.column.map(lambda field: self.headers.get(field, field))
        )

    def propose(self, options: dict) -> Preview:
        frame, log = clean_dataset(
            self.current, options, mapped_only=self.rules is not None
        )
        # Rejecting a proposal protects the cell from future bulk runs.
        for (row, field), status in self.decisions.items():
            if status != "Rejected":
                continue
            fields = paired(field).intersection(frame.columns)
            for column in fields:
                frame.at[row - 1, column] = self.current.at[row - 1, column]
            log = log[~((log.row == row) & log.column.isin(fields))]
        self.preview = Preview(
            frame, log, self.assess(frame), self.revision, deepcopy(options)
        )
        return self.preview

    def _commit(self, data, log, action, decisions, report=None, remember=True):
        if len(self.audit) + len(log) > 3 * MAX_CELLS:
            raise HistoryFull(
                "Session history is full. Export your work and reload the current catalogue."
            )
        if not data.columns.equals(self.original.columns) or not data.index.equals(
            self.original.index
        ):
            raise ValueError(
                "The working copy must preserve all source records and columns."
            )
        assessed = report if report is not None else self.assess(data)
        history = log.assign(
            action=action, revision=self.revision + 1, utc=utc_timestamp()
        )
        self.previous = (self.current, self.decisions) if remember else None
        self.current, self.report, self.decisions = data, assessed, decisions
        self.audit = pd.concat([self.audit, history], ignore_index=True)
        self.revision += 1
        self.preview = None
        self.modified = int(differences(self.original, data, "").row.nunique())

    def apply(self, options: dict):
        p = self.preview
        if (
            p is None
            or p.revision != self.revision
            or options != p.options
            or p.audit.empty
        ):
            self.preview = None
            raise ValueError("Preview the current rules before applying changes.")
        decisions = self.decisions.copy()
        for row, field in zip(p.audit.row, p.audit.column):
            decisions.pop((row, field), None)
        self._commit(p.frame, p.audit, "Cleaning", decisions, p.report)

    def suggestion(self, row: int, column: str) -> dict:
        """Only propose a paired change when converting a measurement."""
        sample = self.current.iloc[[row - 1]]
        options = dict.fromkeys(CLEANING_OPTIONS, True)
        if self.rules is not None:
            options.update(categories=False, missing=False, stock=False)
        proposed, _ = clean_dataset(sample, options, mapped_only=self.rules is not None)
        return {
            field: proposed.at[0, field]
            for field in sample
            if field in paired(column)
            and not values_equal(sample.at[row - 1, field], proposed.at[0, field])
        }

    def review(self, row: int, field: str, action: str, value=None):
        if row - 1 not in self.current.index or field not in self.current:
            raise ValueError("Choose an existing cell.")
        proposed = self.suggestion(row, field)
        changes = {}
        if action in ("Accepted", "Rejected"):
            if not proposed:
                raise ValueError("No deterministic correction is available.")
            if action == "Accepted":
                changes = proposed
        elif action == "Manual":
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Enter a non-empty, verified replacement.")
            changes = {field: check_cell(value)}
        elif action != "Reviewed":
            raise ValueError("Unknown decision.")
        data = self.current.copy(deep=True)
        for column, x in changes.items():
            data.at[row - 1, column] = x
        log = differences(self.current, data, action)
        if action == "Manual" and log.empty:
            raise ValueError("Enter a different value.")
        if log.empty:
            old = display_value(data.at[row - 1, field])
            log.loc[0] = [
                row,
                product_identifier(data, row - 1),
                field,
                old,
                old,
                action,
            ]
        decisions = self.decisions.copy()
        for column in paired(field):
            if column in data:
                decisions.pop((row, column), None)
        for column in set(changes) | {field}:
            decisions[row, column] = action
        self._commit(data, log, action, decisions)

    def _restore(self, data, decisions, action):
        log = differences(self.current, data, action)
        if log.empty:
            log.loc[0] = [None, "", "*", "", "", action + " review decisions"]
        self._commit(data, log, action, decisions, remember=action != "Undo")

    def undo(self):
        if self.previous is None:
            raise ValueError("No change to undo.")
        self._restore(*self.previous, "Undo")

    def reset(self):
        self._restore(self.original.copy(deep=True), {}, "Reset")
