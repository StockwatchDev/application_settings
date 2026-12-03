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

`strict_mode` does not change this: it is not the
[strict mode of pydantic](https://docs.pydantic.dev/latest/concepts/strict_mode/). To
refuse coercion for a parameter, declare it with a pydantic strict type, such as
`StrictBool` or `StrictInt`. Such a parameter cannot be filled from a
[reference](./8-secrets.md#references), unless its type is text, because a reference
always delivers a string.

### When your parameter file does not contain all specified attributes

If your Config or Settings has one of more sections with one or more attributes that do
not have a default value, then a parameter file must be loaded and these sections and
attributes must be present in the loaded parameter file. If this is not the case, a
`ValidationError` is raised. Attributes that have default values can be omitted
from the parameter file without problems. Likewise, sections of which all attributes
have default values can also be omitted without problems. That a parameter is
initialized with its default value is logged: as a debug message, or as a warning when
`strict_mode` is set in the section `application_config` (config) or
`application_settings` (settings).

Note that in the dataclass definitions, attributes without default value have to come
before attributes with default values.

### When your parameter file contains additional, unspecified attributes

Entries in a parameter file that are not defined in the Container or Section classes
are ignored and logged as a warning, also without strict mode, so that a misspelled name
does not go unnoticed. This holds at any depth, also in optional sections, lists,
dictionaries and nested dataclasses. A key `$schema` at the root of a file is allowed,
because editors use it.

In strict mode, the difference between config and settings matters:

- A **config** with unknown entries does not load. Each of them is logged as an error and
  an `UnknownParameterError` is raised that lists them all (names only, never values). The
  config that was loaded previously, if any, is not replaced. The same holds for `set()`.
- **Settings** only log a warning. They are written by the application, and an older
  version of an application must be able to read the file of a newer one. For the same
  reason, `update()` only logs a warning for an entry in `changes` that is not defined,
  and ignores it.

### Free keys in strict mode

A class with the pydantic configuration `ConfigDict(extra="allow")` does not accept
unknown keys in a config in strict mode: loading raises an `UnknownParameterError`.
Without strict mode, nothing is refused, but the keys are logged as warnings. Declare a
dictionary parameter for keys that are not known in advance.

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
  `__post_init__` run twice, also without strict mode. If the second time fails, so that
  unknown entries cannot be found, then this is treated as an unknown entry: a strict
  config raises an `UnknownParameterError`, otherwise a warning is logged.
- With a union of dataclasses, the unknown keys of a table are those of the member that
  matches best, which is the one with the fewest unknown keys. The path contains the name
  of that member, e.g. `section.A.key`.
- The report of parameters that are initialized with their default value does not look
  into optional sections, lists or dictionaries.

## Secure use

By default the package is lenient: a deviation is logged and loading continues. The
following helps an application that uses this package to be secure by default.

### Force strict mode

The deployer decides about `strict_mode` in the config file. If your application must not
run leniently, turn strict mode on in the code with one of these:

```python
MyConfig.load(force_strict=True)
MyConfig.set_filepath(path, load=True, force_strict=True)
config_filepath_from_cli(MyConfig, load=True, force_strict=True)
```

`force_strict` can only turn strict mode on: with `False`, the default, the file decides.
It is available for config, not for settings. Keep in mind:

- It applies to that one load. Pass it again every time you reload.
- Load explicitly at startup. The implicit load of `get()` does not force strict mode,
  unless a forced load failed before: then it is forced as well, until you call `load()`.
- A file that does not exist is not refused: the defaults are used and a warning is
  logged. If there has to be a file, use
  `MyConfig.load(throw_if_file_not_found=True, force_strict=True)`.
- With `config_filepath_from_cli` and `parameters_folderpath_from_cli`, the default file
  of your config class is loaded if no path is given on the command line. Without a config
  class of your own there is nothing to load then, and a `ValueError` is raised.
- After such a load, `set()` on a Section applies strict mode as well.

### Choose safe defaults

A parameter that is not in the file gets its default, also in strict mode. Hence, the
defaults in your dataclasses are the configuration that you ship:

- Let the default of a security related parameter be the safe choice, e.g.
  `verify_certificate: bool = True`.
- Do not give a secret a usable default. Declare it without a default, e.g.
  `api_key: Secret[str]`, so that loading fails when the deployer provides none, and let
  the file refer to it, see [environment variables and secrets](./8-secrets.md).
- Strict mode still converts values, e.g. `"no"` into `False`. Where that is not
  acceptable, use a
  [pydantic strict type](#when-your-parameter-file-does-not-adhere-to-the-specified-types).

### Show the warnings

The package leaves the configuration of logging to the application, so its warnings are
only visible if your application configures the `logging` module. Do that before the
config is loaded.

## More advanced typing and validation with pydantic

- Non-standard types useful for configuration or settings, such as FilePath,
  are offered, see [pydantic types](https://docs.pydantic.dev/latest/api/types/)
- In addition, a [network module](https://docs.pydantic.dev/latest/api/networks/) is
  provided by pydantic that contains types for common network-related fields
- The value of numeric types can be restricted using
  [pydantic constrained types](https://docs.pydantic.dev/latest/usage/types/number_types/#constrained-types)
