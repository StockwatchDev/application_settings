# Handling deviations

## Handling deviations in the parameter file

### When your parameter file does not adhere to the specified types

When loading the parameter file, the values specified are coerced into the appropriate
type where possible. The details of the coercion are specified in this
[conversion table](https://docs.pydantic.dev/latest/concepts/conversion_table/). If type
coercion is not possible, then a `ValidationError` is raised (which is actually a
[`pydantic.ValidationError`](https://docs.pydantic.dev/latest/usage/validation_errors/)
that has been exported from our namespace). Consider the case where you would use the
following config file for the `MyExampleConfig` defined before:

```toml
[section1]
field1 = 4
field2 = "22"
```

The `int` specified for `field1` will be coerced into a `float` value of `4.0`.
The `str` specified for `field2` will be coerced into an `int` value of `22`.

### When your parameter file does not contain all specified attributes

If your Config or Settings has one of more sections with one or more attributes that do
not have a default value, then a parameter file must be loaded and these sections and
attributes must be present in the loaded parameter file. If this is not the case, a
`ValidationError` is raised. Attributes that have default values can be omitted
from the parameter file without problems. Likewise, sections of which all attributes
have default values can also be omitted without problems. That a parameter is
initialized with its default value is logged: as a debug message, or as a warning when
`strict_mode` is set in the section `application_config` (config) or
`application_settings` (settings, see [the limits](#limits-of-the-check-for-unknown-parameters)).

Note that in the dataclass definitions, attributes without default value have to come
before attributes with default values.

### When your parameter file contains additional, unspecified attributes

Entries in a parameter file that are not defined in the Container or Section classes
are ignored and logged as a debug message. This holds at any depth, also in optional
sections, lists, dictionaries and nested dataclasses. A key `$schema` at the root of a
file is allowed, because editors use it.

In strict mode, the difference between config and settings matters:

- A **config** with unknown entries does not load. Each of them is logged as an error and
  an `UnknownParameterError` is raised that lists them all (names only, never values). The
  config that was loaded previously, if any, is not replaced. The same holds for `set()`.
- **Settings** only log a warning. They are written by the application, and an older
  version of an application must be able to read the file of a newer one.

### Free keys in strict mode

A class with the pydantic configuration `ConfigDict(extra="allow")` does not accept
unknown keys in a config in strict mode: loading raises an `UnknownParameterError`.
Without strict mode, nothing is refused. Declare a dictionary parameter for keys that are
not known in advance.

Before:

```python
from pydantic import ConfigDict

from application_settings import ConfigSectionBase, dataclass


@dataclass(frozen=True, config=ConfigDict(extra="allow"))
class PluginSection(ConfigSectionBase):
    name: str = ""
```

```toml
[plugin]
name = "x"
color = "red"
```

After:

```python
from dataclasses import field
from typing import Any

from application_settings import ConfigSectionBase, dataclass


@dataclass(frozen=True)
class PluginSection(ConfigSectionBase):
    name: str = ""
    options: dict[str, Any] = field(default_factory=dict)
```

```toml
[plugin]
name = "x"

[plugin.options]
color = "red"
```

Three things have to change:

- the class, as above;
- every config file that has such keys: move them into the table of the dictionary;
- the code that reads them: `PluginSection.get().color` becomes
  `PluginSection.get().options["color"]`.

If all free values have the same type, narrow the type, for example to `dict[str, str]`,
so that pydantic validates them. Settings classes need no change, because strict mode
does not refuse keys in settings.

### Limits of the check for unknown parameters

- The data is validated a second time to find unknown entries, so validators and
  `__post_init__` run twice, also without strict mode.
- With a union of dataclasses, if a table has an unknown key, the message can also list
  valid keys, as seen from the members of the union that do not match. The path then
  contains the name of the member, e.g. `section.A.key`.
- The `changes` that are given to `update()` of settings are not checked.
- The section `application_settings` in a settings file is not read yet. To apply strict
  mode to settings, call `ApplicationSettingsSection.set({"strict_mode": True})` before
  loading.
- The report of parameters that are initialized with their default value does not look
  into optional sections, lists or dictionaries.

## More advanced typing and validation with pydantic

- Non-standard types useful for configuration or settings, such as FilePath,
  are offered, see [pydantic types](https://docs.pydantic.dev/latest/api/types/)
- In addition, a [network module](https://docs.pydantic.dev/latest/api/networks/) is
  provided by pydantic that contains types for common network-related fields
- The value of numeric types can be restricted using
  [pydantic constrained types](https://docs.pydantic.dev/latest/usage/types/number_types/#constrained-types)
