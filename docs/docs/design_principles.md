# Design principles

`application_settings` is deliberately small. This chapter describes the principles that
it is built on. It is for contributors, and for anyone who wants to judge whether the
package fits; the table in [The principles](#the-principles) is the short version.

## Purpose and priorities

The parameters of an application are an API, and this package is a means to deliver a
high quality one. There are two kinds of parameters, which differ in who writes them:

- **Config** is read-only for the application. It is edited by hand, and it typically
  deals with deployment concerns such as locations, endpoints, credentials and logging.
- **Settings** are read and written by the application, which saves them. They
  typically deal with preferences and use case concerns.

That is a typical use, not a rule: how the kinds are used is up to the application. For
instance, who may change a setting, or which settings are saved in which file, is for the
application to decide.

The package serves these purposes, in order of priority:

1. Deliver a high quality API for config concerns, such as deployment.
2. Make it effective to create a high quality API for config and for settings
   concerns, with one way of declaring both. This holds for applications and for
   libraries alike.
3. Deliver a high quality API for settings concerns. This has the lowest priority,
   because they are often a front end matter: the front end decides how a preference is
   shown, validated and reacted to, and the package only has to load and save it.

Priority 3 is deliberately thin: the package has to load settings and save them through
`update()`, and the rest is for the front end. When concerns conflict, the higher priority wins.
A convenience for settings is not offered if it weakens a guarantee that config gives to a
deployment.

The package is meant to be developer-friendly for the config and settings of libraries
as well as of applications. A library declares the parameters that it needs as a typed
section, and the application sets them in its own file, in one place, without the
library choosing a file format or a location (see
[Usage in a library package](./5-usage_in_a_library_package.md)).

Config is delivered as a file. That suits deployments, for instance with infrastructure
as code, in which tooling renders or mounts that file, and in which the file refers to
secrets instead of containing them. A deployment that can only set environment variables
is served better by a package that starts from the environment (see
[How this differs from pydantic-settings](#how-this-differs-from-pydantic-settings)).

## The principles

The column Priority refers to the numbered purposes in
[Purpose and priorities](#purpose-and-priorities); "all" means that the principle
serves every one of them.

| Principle                                   | Priority | In short                                                                                                                                  | What it means for the package                                                                                                                                                                                                  |
| ------------------------------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P1. The dataclass is the schema             | 2        | Parameters are declared once, as typed dataclasses, documented in place.                                                                  | Features attach to fields and their types, not to a second description of the parameters.                                                                                                                                      |
| P2. Config is not settings                  | all      | Config is edited by people and is read-only. Settings are written by the application.                                                     | Every feature is decided per kind. References, includes and secrets are for config only, because settings are saved to file. A feature that makes no sense for the other kind is not offered for it.                           |
| P3. The file is in charge                   | 1        | Values are in the file. If a value comes from elsewhere, the file says so explicitly.                                                     | No lookup by naming convention. The origin of a value is visible where the parameter is set; `__include__` takes a literal path, not a reference.                                                                              |
| P4. Zero-conf by default, strict on request | 1, 2     | Defaults make the application work. Deviations are reported; `strict_mode` makes them fatal.                                              | A new check logs by default and raises in strict mode. A feature must not make a default setup fail. Only what cannot work always raises, such as an invalid or circular include or an unresolvable reference.                 |
| P5. Access by class                         | 2        | `MyConfig.get()` works from any module, so there are no objects to pass around. Sections can be used without a container.                 | One singleton per class. A library can define parameters without choosing a file format. For two sets of parameters, see [More than one set of parameters](./5-usage_in_a_library_package.md#more-than-one-set-of-parameters). |
| P6. Secrets stay secret                     | 1        | Secrets are masked in output, logs and errors, and are never written by the package.                                                      | A feature that handles values must keep this true. Where the package cannot be certain, it shows less; weaker cases are reported, or refused in strict mode, and remaining limits are documented.                              |
| P7. Load once, then immutable               | 1, 3     | Parameters are parsed up front and are frozen, so no code has to ask whether a value is still current. A change needs an explicit reload. | No watchers and no mutation of what was loaded. Code may assume that a value does not change; settings change through `update()`, which creates a new instance.                                                                |
| P8. No global side effects                  | 2        | Loading changes nothing outside the loaded values, so the package is safe to use inside a library.                                        | Loading only reads files and the environment. A dotenv file does not change `os.environ`, the real environment wins over files, and logging is left to the application.                                                        |
| P9. Delegate to proven libraries            | all      | pydantic validates, coerces and masks; tomlkit, json and python-dotenv handle the files.                                                  | A thin layer over a library is preferred to a reimplementation. A new dependency must be small and worth it.                                                                                                                   |
| P10. Settings are saved through update()    | 3        | `update()` merges a change into a new instance and saves it.                                                                              | A feature of settings must not bypass `update()`.                                                                                                                                                                              |

## What this means for new features

When a feature is proposed, or when you implement one, check it against these questions:

0. Which of the three priorities does it serve? Does it weaken a higher one?
1. Can it be a field type or a pydantic constraint? Then use that (P1, P9).
2. For which kind is it, config or settings? Does it fit that kind (P2)?
3. Is the origin of every value visible in the file, or is the feature opt-in (P3)?
4. Does a setup without file or without the new option keep working? Is a deviation
   logged, and raised in strict mode (P4)?
5. Could it reveal or save a secret (P6)?
6. Does it keep objects immutable and loaded once (P7)?
7. Does it change the process, such as the environment or the logging configuration
   (P8)?
8. Does it add a dependency, and is that justified (P9)?

And for the implementation: write the tests first, keep the failure messages free of
values, and document the limits of the feature in the chapter that describes it.

Examples of things that are not provided, because they conflict with a principle:

- Writing config back to file (P2).
- Secrets in settings (P2, P6, P10).
- Hot reload, such as a file watcher (P7). Reacting to a changed preference is a front
  end matter, which has the lowest priority for this package.
- Setting `os.environ` from a dotenv file (P8).
- Mapping every parameter to an environment variable by its name (P3). That would need
  a design in which the file says so explicitly.

The package does not fetch secrets from a cloud secret manager either: that needs
credentials, network access and caching, and getting a secret into the deployment is a
task for the deployer, not for the developer. A store such as Azure Key Vault is used
through the platform, which delivers the secrets as files or environment variables (see
[Environment variables and secrets](./8-secrets.md)).

## How this differs from pydantic-settings

[pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) is the
best known package for this purpose and it is built on pydantic as well. The two overlap,
but they start from different places. The comparison was verified against
pydantic-settings 2.16.2 (with pydantic 2.14.3), by reading its source and by running it.

| Aspect                  | application_settings                                                                                                            | pydantic-settings                                                                                                            |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Starting point          | A file (TOML or JSON) that you write                                                                                            | The environment: a `BaseSettings` class is filled from environment variables first                                           |
| Other sources           | Included files, and explicit references to environment variables and secret files                                               | Dotenv files, a secrets directory, command line, cloud secret managers, and TOML, YAML and JSON files through source classes |
| Precedence              | Fixed and explicit: file, included files, references                                                                            | An ordered tuple of sources, which you can change with `settings_customise_sources`                                          |
| Naming                  | Names in the file are the parameter names                                                                                       | Environment variable names follow conventions such as `env_prefix` and `env_nested_delimiter`                                |
| Config versus settings  | Two kinds: read-only config, and read-write settings that are saved                                                             | One kind: values are loaded, and nothing is saved                                                                            |
| Access                  | A singleton per class, `MyConfig.get()`                                                                                         | An instance that you create and pass around, or cache                                                                        |
| Use in a library        | Sections without a container, parametrized by the application                                                                   | Possible; each library reads its own environment variables                                                                   |
| Namespace for a library | Section name in the file, chosen by the application                                                                             | `env_prefix`, chosen by the library author; two libraries can collide                                                        |
| Secrets                 | `Secret[T]`, masked, with origin checks and a strict mode; the deployment delivers the values as environment variables or files | `secrets_dir` and cloud managers as sources; masking through pydantic's `SecretStr`                                          |

Choose application_settings when you want parameters in a file that people edit, with a
clear separation between config that is edited and settings that the application saves,
when you want to parametrize a library, when your deployment tooling delivers the
configuration as a file, or when you want the file to show where each value comes from.

It is not a fit when the environment is the main source of your configuration
(twelve-factor style applications), or when you need flexibility and want to compose
your own sources.
