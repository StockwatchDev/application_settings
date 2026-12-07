# application_settings - version develop (to become 0.7.0)

[![pypi](https://img.shields.io/pypi/v/application-settings.svg)](https://pypi.python.org/pypi/application-settings)
[![versions](https://img.shields.io/pypi/pyversions/application-settings.svg)](https://github.com/StockwatchDev/application_settings)
[![Build Status](https://github.com/StockwatchDev/application_settings/actions/workflows/merge_checks.yml/badge.svg?branch=develop)](https://github.com/StockwatchDev/application_settings/actions)
[![codecov](https://codecov.io/gh/StockwatchDev/application_settings/branch/develop/graph/badge.svg)](https://app.codecov.io/gh/StockwatchDev/application_settings)
[![Checked with mypy](http://www.mypy-lang.org/static/mypy_badge.svg)](http://mypy-lang.org/)
[![linting: pylint](https://img.shields.io/badge/linting-pylint-yellowgreen)](https://github.com/PyCQA/pylint)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat&labelColor=ef8336)](https://pycqa.github.io/isort/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> Typed parameters for your application or library, loaded from a file you can read.

## What and why

Application\_settings is a package for providing a python application or library with
parameters for configuration and settings. It uses [toml](https://toml.io/en/) or
[json](https://www.json.org/) files that are parsed into dataclasses.

Install it with `pip install application-settings` (Python 3.11 or later). You declare
the parameters as dataclasses:

```python
from application_settings import (
    ConfigBase,
    ConfigSectionBase,
    config_filepath_from_cli,
    dataclass,
)


@dataclass(frozen=True)
class ServerSection(ConfigSectionBase):
    port: int = 8000


@dataclass(frozen=True)
class MyConfig(ConfigBase):
    name: str = "my app"
    server: ServerSection = ServerSection()


config_filepath_from_cli(MyConfig, load=True)  # option: -c config.toml
print(MyConfig.get().server.port)  # 9000, from the file below; 8000 without it
```

```toml
# config.toml
[server]
port = 9000
```

Why use it:

- **Typed.** Parameters are dataclass fields, so static analysis checks them and your
  IDE completes them.
- **Little work.** You declare the parameters once. Defaults make the application work
  when there is no file or when entries are missing ("zeroconf").
- **Control over mistakes.** [pydantic](https://docs.pydantic.dev/) validates the file.
  In strict mode, unknown parameters are refused.
- **Access from anywhere.** A file is parsed once, and `MyConfig.get()` returns the
  result in any module.
- **Usable in a library.** The application that uses your library sets its parameters in
  its own config file.

Two kinds of parameters:

- **Config** is read-only for the application and is edited by hand. We recommend
  [toml](https://toml.io/en/), which is human-oriented, flexible and not overly complex.
  A config file can include other files, values can refer to environment variables and
  to files (as provided by Docker or Kubernetes), and parameters declared as `Secret`
  are masked in output, logs and errors.
- **Settings** are read and written by the application, for instance via its UI, and the
  package saves them. We recommend [json](https://www.json.org/), an established,
  machine-oriented format.

Interested? Then have a look at:

- the [quick start](https://stockwatchdev.github.io/application_settings/develop/quick_start/);
- the [full documentation](https://stockwatchdev.github.io/application_settings/develop/);
- [using it in a library](https://stockwatchdev.github.io/application_settings/develop/5-usage_in_a_library_package/);
- the [design principles](https://stockwatchdev.github.io/application_settings/develop/design_principles/),
  which explain what the package is for and what it is not, and how it differs from
  pydantic-settings.

If you appreciate this library package, then give us a star on
[Github](https://github.com/StockwatchDev/application_settings).

[//]: # (Change version in header and link to published quick start and full doc)

## License

This project is licensed under the terms of the MIT license.
