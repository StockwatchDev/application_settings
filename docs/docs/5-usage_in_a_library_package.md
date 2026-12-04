# Usage in a library package

You can use `application_settings` also to parametrize a library package:

- Define parameters in one or more Section classes (i.e., not in a Container) - best
  practice is to have a single main section with possibly nested sub-sections;
- Use parameters in the code of your library by invoking class method `get()` on your
  Section class(es) (see [chapter on using parameters](./4-using_parameters.md));
- The application that uses your library has to take care of loading stored values into
  your parameters. This can be done in two ways:
  - If the application also uses `application_settings`, it's simple; the main Section
      of your library package just needs to be contained in the Container of the
      application;
  - If the application does not use `application_settings`, then the application
      should invoke class method `set(data: dict[str, Any])` on your main Section, where
      `data` holds key-value-pairs with the name of the parameter and the value.
      Subsections can be set by the name of the section as key and a nested dictionary
      for the subsection parameters. Note that `set()` should be invoked before any
      `get()` is done.

## Example

The library defines a Section and uses it where it needs a parameter:

```python
# lib_config.py, in the library package
from application_settings import ConfigSectionBase, attributes_doc, dataclass


@attributes_doc
@dataclass(frozen=True)
class MyLibConfigSection(ConfigSectionBase):
    """Config of my library"""

    timeout: int = 10
    """Timeout in seconds for a request"""


# anywhere in the library
timeout = MyLibConfigSection.get().timeout
```

The application includes the Section in its Container, under a name of its own choice,
and loads the config:

```python
# app_config.py, in the application
from lib_config import MyLibConfigSection

from application_settings import ConfigBase, config_filepath_from_cli, dataclass


@dataclass(frozen=True)
class MyAppConfig(ConfigBase):
    """Config of my application"""

    lib_config: MyLibConfigSection = MyLibConfigSection()


config_filepath_from_cli(MyAppConfig, load=True)
```

Whoever deploys the application sets the parameter of the library in the config file of
the application, next to the parameters of the application itself:

```toml
[lib_config]
timeout = 30
```

The library did not choose a file format or a location, and without a file it still works
with its defaults. References such as `${env:NAME}` and `${secret:NAME}` can be used in
`[lib_config]` as well, because the file belongs to the application.

A runnable version of this example is in the folder
[`examples/recipes/loading`](https://github.com/StockwatchDev/application_settings/tree/develop/examples/recipes/loading).
A real library that is built this way is
[loguru_configurable](https://github.com/StockwatchDev/loguru_configurable), which adds a
Section to [loguru](https://github.com/Delgan/loguru): the application includes it in its
Container as `loguru_config`, and the deployer sets the handlers and levels of the logging
in the `[loguru_config]` part of the config file.

## More than one set of parameters

`get()` returns one instance per Section class. If your library has to work with several
sets of parameters in one process, for instance for two databases, let the caller say
which one to use:

```python
# in the library package
from application_settings import ConfigSectionBase, dataclass


@dataclass(frozen=True)
class DatabaseSection(ConfigSectionBase):
    name: str = "main.db"


def database_name(section: type[DatabaseSection] = DatabaseSection) -> str:
    return section.get().name
```

The application subclasses the Section for each additional set. The subclass needs the
`dataclass` decorator as well, and has its own `get()`:

```python
# in the application
from application_settings import ConfigBase, dataclass


@dataclass(frozen=True)
class AuditDatabaseSection(DatabaseSection):
    pass


@dataclass(frozen=True)
class MyAppConfig(ConfigBase):
    database: DatabaseSection = DatabaseSection()
    audit_database: AuditDatabaseSection = AuditDatabaseSection()


# after loading MyAppConfig
database_name()
database_name(AuditDatabaseSection)
```

```toml
[database]
name = "app.db"

[audit_database]
name = "audit.db"
```

Alternatively, let the library take the instance instead of the class, as in
`def database_name(section: DatabaseSection)`, and pass `MyAppConfig.get().database` or
another attribute of the Container. Then no subclass is needed. Pass it anew after a
reload or an `update()`, because these create new instances.

Nested sections are still shared: if `DatabaseSection` has a subsection, then `get()` on
the class of that subsection returns the one that was stored last. Read it through its
parent, as in `section.get().connection`.

## Limits

- `set()` on a Section raises an `UnknownParameterError` for unknown keys only if a
  strict `ApplicationConfigSection` has been stored before, for instance by loading a
  config with `strict_mode = true`. Hence, it depends on the order of the calls.
- If a Section class occurs twice in a Container, then each attribute keeps its own
  values, but `get()` on the class returns the one that was stored last.
- Section and Container have to be of the same kind: a config Section belongs in a
  config Container, a settings Section in a settings Container. This is not checked
  yet.

## Settings in a library

A library can also define settings, with a settings Section. Then keep in mind that:

- the application has to include the Section in its settings Container, and changes are
  saved through that Container with `update()`; a Section has no `update()`, so a
  library cannot change and save its own settings;
- values can change after loading, so call `get()` every time you need a value and do not
  keep the result;
- the library is not notified of a change;
- settings can not hold a `Secret`;
- if the application does not use `application_settings` and calls `set()`, the values
  are only kept in memory and the application has to save them itself.
