---
status: "accepted"
date: 2026-12-03
decision-makers: tvs
---

# Validate data a second time to find unknown parameters

## Context and Problem Statement

Data that is loaded or set can have parameters that no parameter class defines, usually
because of a typo. They have to be reported, and in a config in strict mode they have to
raise an `UnknownParameterError`. By default pydantic drops them silently while it builds
the instance. How do we find them?

## Decision Drivers

* What counts as unknown must agree with what loading reads, including aliases, nested
  dataclasses, unions, lists, dictionaries and `before` validators that consume keys.
* Without strict mode, and for settings, data with unknown parameters must still load.
* All unknown parameters must be reported, each with its path, and without values.
* Classes that applications declare must keep their own pydantic configuration.

## Considered Options

* Validate a second time with `extra="forbid"`
* Compare the data with the class definitions in our own code
* Validate with `extra="forbid"` first, and normally only if that fails
* Declare `extra="forbid"` on the base classes

## Decision Outcome

Chosen option: "Validate a second time with `extra="forbid"`", because pydantic itself then
decides which keys are unknown, and the way instances are built does not change.

The instance is built as usual. The same data, with its tables and arrays copied, is then
validated again with `extra="forbid"`. The result of this second run is discarded; only its
errors are used. See `report_unknown_parameters()` in
`src/application_settings/_private/unknown_parameters.py`.

### Consequences

* Good, because the rules of pydantic do not have to be imitated.
* Good, because one check serves loading, `set()` and `update()`.
* Bad, because validators and `__post_init__` run twice, also without strict mode and for
  data without unknown parameters. Their side effects happen twice.
* Bad, because the second run can fail although the first one succeeded, for instance when
  a validator consumes an iterator or registers something once. Any exception of the second
  run is therefore caught. If it leaves no unknown parameter to report, the check counts as
  not done: an `UnknownParameterError` for a config in strict mode, otherwise a warning.
  The message names a path, but not the cause, because that may show values.
* Bad, because catching every exception would also hide the cause of a defect in what
  pydantic runs during the check.
* Bad, because in a union the errors of all members are reported, so the best matching
  member has to be selected in our own code.

### Confirmation

Tests in `tests/test_strict_mode.py`, among others
`test_check_that_cannot_be_done_is_reported`,
`test_key_consumed_by_before_validator_is_not_unknown`,
`test_pydantic_strict_class_is_checked` and
`test_union_does_not_report_valid_keys_as_unknown`.

## Pros and Cons of the Options

### Validate a second time with `extra="forbid"`

* Good, because the instance that is kept is built exactly as without the check.
* Good, because the check can override settings such as `strict` without affecting that
  instance.
* Bad, because everything is validated twice.

### Compare the data with the class definitions in our own code

* Good, because validators and `__post_init__` run once.
* Bad, because the handling of aliases, unions and nested types by pydantic has to be
  imitated and kept up to date.
* Bad, because keys that a `before` validator consumes or renames cannot be recognised.

### Validate with `extra="forbid"` first, and normally only if that fails

This option has not been tried.

* Good, because data without unknown parameters would be validated once.
* Bad, because data with unknown parameters that has to load would still be validated
  twice.
* Bad, because `extra="forbid"` may make pydantic select another member of a union than a
  normal load does.
* Bad, because the instance that is kept would be built differently, and classes with
  `ConfigDict(strict=True)` need care.

### Declare `extra="forbid"` on the base classes

* Good, because validation runs once.
* Bad, because data with unknown parameters would never load, also not without strict mode.
* Bad, because it does not cover nested dataclasses that do not derive from the base
  classes.

## More Information

The user documentation describes the effects in the section "Limits of the check for
unknown parameters" of `docs/docs/6-handling_deviations.md`.

Revisit this decision if pydantic can report ignored keys during a single validation.
