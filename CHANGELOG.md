# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.7.0] - Released 2026-12-20

### Added - 0.7.0

- Documentation: a chapter on the design principles of the package, with the purpose and priorities, a
  comparison with pydantic-settings and guidance on what does and does not belong in the package; sections
  on limits and on settings in the chapter on usage in a library package, with an example.
- `UnknownParameterError`, raised when a config in strict mode has unknown parameters.
- The option `force_strict` of `load()` and `set_filepath()` of a config, and of
  `config_filepath_from_cli()` and `parameters_folderpath_from_cli()`, to apply strict mode whatever
  the config file says.
- Documentation: a section on secure use in the chapter on handling deviations; a chapter with an
  overview of the configuration options of the package.

### Changed - 0.7.0

- In strict mode, a config with unknown parameters or sections no longer loads: an
  `UnknownParameterError` is raised, by `load()` and by `set()` (breaking for config files with
  `strict_mode = true` that have such entries). Settings only log a warning. The same applies if the
  check cannot be done, because a validator fails when it runs a second time.
- Unknown parameters and sections are logged as warnings also without strict mode, and for settings.
  Before, they were logged as debug messages.
- `update()` logs a warning for a parameter in `changes` that no class defines. Before, it was
  ignored silently.
- A class with the pydantic configuration `ConfigDict(extra="allow")` no longer accepts unknown keys in a
  config in strict mode (breaking). Declare a `dict[str, Any]` parameter for free keys instead, see
  [free keys in strict mode](https://stockwatchdev.github.io/application_settings/stable/6-handling_deviations/#free-keys-in-strict-mode).
- Requires pydantic 2.12 or higher; pydantic-core is listed as a dependency.
- Validators and `__post_init__` run twice when data is loaded or set, to find unknown parameters.
- `SettingsBase` is now a frozen pydantic dataclass, like `ConfigBase`. A settings class has to be
  declared with `@dataclass(frozen=True)`, as in the documentation (breaking for a subclass that is a
  non-frozen dataclass: it raises a `TypeError`). `update()` now saves the section
  `application_settings` as well.
- File inclusion (`__include__`) now merges files deeply: tables (sections) are merged per key, other
  values are replaced. Before, a section in the including file replaced the whole section of an
  included file (breaking for configs that relied on that).
- When several files are included, a file now overrides the ones listed before it. Before, the first
  file listed took precedence (breaking for configs with overlapping includes). The including file
  still overrides all included files.
- The value of `__include__` is validated: it must be a non-empty path or an array of non-empty paths;
  otherwise a `ValueError` is raised.
- `update()` now merges sections: parameters that are not in `changes` keep their current value. Before,
  a section in `changes` replaced the whole section, and the parameters left out were reset to their
  defaults (breaking for code that relied on that). A parameter whose value is a dictionary is merged
  in the same way. For a parameter with a union of dataclasses as type, `changes` can switch to another
  member, for instance with another value of the discriminator or with keys that only that member
  defines. The new member then gets only what is in `changes`, completed with its defaults.
- Files are read as UTF-8. Before, the default encoding of the platform was used, which on Windows is
  not UTF-8 (breaking for a file in another encoding with non-ASCII characters; JSON saved by earlier
  versions is not affected, because it escaped those characters).
- JSON is saved with an indent of 2 and with non-ASCII characters as they are. They are escaped if a
  string cannot be encoded as UTF-8, such as a file name with a lone surrogate.

### Fixed - 0.7.0

- Files that include each other now raise a `ValueError` instead of a `RecursionError`.
- `update()` no longer resets fields that have an alias, and no longer turns an instance of a subclass
  in a section into an instance of the declared class.
- Settings with an alias are saved under the alias, so that they are read again. Before, they were
  saved under the name of the field and, without `validate_by_name`, lost at the next load. Such lost
  values are not recovered. With `validate_by_name`, saving also moves what a file has under the name of
  a field to the alias; without it, such keys stay in the file and are reported as unknown parameters
  until they are removed.
- Paths in `__include__` are now normalised (`..` is resolved).
- A subclass of `ApplicationConfigSection` or `ApplicationSettingsSection` that a Container declares
  now counts for `strict_mode` everywhere, also for `set()` on a Section. Before, its value was ignored
  there.
- A path given with a long command line option that has an inner dash, like `--config-file`, is no
  longer ignored.
- `__include__` is no longer reported as an extra parameter.
- Strict mode now applies to the first load of a file; before, the flag of the previously loaded
  parameters was used.
- Unknown parameters are now also found in optional sections, lists, dictionaries, nested dataclasses
  and in classes with annotations given as strings; a parameter set via its alias is no longer
  reported as unknown.
- A parameter or section that is set via its alias is no longer reported as initialized with its
  default value.
- `set()` with a section instance as value no longer raises an `AttributeError`.
- The section `application_settings` of a settings file is now read, so `strict_mode` can be set
  there. Before, the section was ignored and reported as an extra parameter. As for config, the value
  in the loaded data (default `False`) replaces one set earlier with `ApplicationSettingsSection.set()`.
- A toml file can include a json file and vice versa. Before, an included file was parsed with the
  loader of the including file, which failed when the formats differed.
- Saving no longer corrupts the file when it fails: the new content is written to a temporary file that
  then replaces the file (or the target of a symlink, so the symlink is kept). Before, the file was
  emptied first, so a failure left it empty or half written.
  If replacing the file fails with a `PermissionError`, as happens on Windows when e.g. a virus scanner
  holds the file for a moment, it is retried for about 150 ms before the error is raised.
  Because the file is replaced, saving now needs write access to its folder (breaking), and access
  control lists and hard links of the file are not kept. Owner and group are kept where permitted,
  otherwise a warning is logged.
- Saving writes UTF-8 on every platform; before, a toml file with a non-ASCII character could fail to
  save on Windows.
- Documentation: the examples now use the keys `config_container_class` and `settings_container_class` in
  the sections `application_config` and `application_settings` (the old keys `__Config_container_class__`
  and `__Settings_container_class__` were no longer in use); a missing parameter without default raises a
  `ValidationError`, not a `TypeError`; unknown entries and defaults that are used are logged, not ignored
  silently; typos.

## [0.6.0] - Released 2026-11-25

### Added - 0.6.0

- Protocol classes so that we can use structural typing for function parameters and return types:
  ParameterContainerProtocol, ParameterContainerSectionProtocol, UpdateableParameterContainerProtocol;
- Configuration - and settings parameters for the package `application_settings` itself, namely the
  import string for the Config class / the Settings class that the application uses and whether or not
  to use `application_settings` in strict mode.
- Support for Python 3.15
- References in config files: the value of a parameter can be `${env:VAR_NAME}`, `${env:VAR_NAME,default}`,
  `${secret:file_name}` or `${secret:file_name,default}` to take the value from an environment variable or from a
  file in a secrets folder. Environment variables can be read from a dotenv file without changing the environment
  of the process. This is configured with the new parameters `dotenv_file` and `secrets_dir` in
  `ApplicationConfigSection`. See the chapter on environment variables and secrets in the docs.
- Support for secrets in config: parameters annotated with `Secret[...]` (`Secret` and the exceptions
  `SecretsError` and `ReferenceResolutionError` are exported by `application_settings`) are masked in
  `repr`, logs and validation errors. A secret that does not come from a reference gives a warning, or
  a `SecretsError` in strict mode. `Secret` is not supported in settings.
- Dependency python-dotenv.

### Changed - 0.6.0

- Logging now done with the standard logger, no longer with loguru
- Minimal version of pydantic is now 2.7, because we use `pydantic.Secret`.

### Fixed - 0.6.0

- Toml files read with `tomlkit` need to be `unwrap`ped before processing with pydantic.

### Removed - 0.6.0

- Type alias PathOpt, use Path | None instead (breaking)
- Support for Python 3.9 and 3.10

## [0.5.0] - Released 2024-10-12

### Added - 0.5.0

- Enable file inclusion for json config files
  (Issue [#79](https://github.com/StockwatchDev/application_settings/issues/79))
- Document parameters by means of docstrings according to (the rejected)
  [PEP224](https://peps.python.org/pep-0224/)
  (Issue [#140](https://github.com/StockwatchDev/application_settings/issues/140))
- Allow to specify the container class that takes care of loading in the parameter file rather than in
  code (Issue [#237](https://github.com/StockwatchDev/application_settings/issues/237))
- Introduced a ParameterKind enum.

### Changed - 0.5.0

- Use [`tomlkit`](https://tomlkit.readthedocs.io/en/latest/) instead of `tomli` and `tomli-w` (non-breaking)
- Rename literal `SectionTypeStr` to `ParameterKindStr` (breaking).

## [0.4.0] - 2023-12-11

### Added - 0.4.0

- Added a GitHub action for PyPi deployment
- Check for presence of the dataclass decorator
  (Issue [#76](https://github.com/StockwatchDev/application_settings/issues/76))
- Enable file inclusion for toml config files
  (Issue [#67](https://github.com/StockwatchDev/application_settings/issues/67))
- Added logging
  (Issue [#17](https://github.com/StockwatchDev/application_settings/issues/17))
- Added a recipe for handling configurable initialization of module global variables
  and class variables

### Changed - 0.4.0

- pydantic.dataclasses.dataclass and pydantic.ValidationError now exported from our
  namespace (Issue [#36](https://github.com/StockwatchDev/application_settings/issues/36))
- Exceptions added to docstrings (Issue [#16](https://github.com/StockwatchDev/application_settings/issues/16))
- Upgraded pydantic to version 2.0, which has a different way of doing type conversion,
  see the [conversion table](https://docs.pydantic.dev/2.0/usage/conversion_table/)
  (Issue [#75](https://github.com/StockwatchDev/application_settings/issues/75))

## [0.3.0] - 2023-06-21

### Added - 0.3.0

- Multiple versions of documentation served on Github Pages.
- You can now request a (re-) load when setting the filepath or via a method `load`.
- You can choose whether or not to throw a `FileNotFoundError` during `load`
  when the parameter file is not found in the expected location
  (Issue [#51](https://github.com/StockwatchDev/application_settings/issues/51))
- Support for parameters in the main container (Issue
  [#20](https://github.com/StockwatchDev/application_settings/issues/20)).
- Support for subsections (arbitrary depth) (Issue
  [#5](https://github.com/StockwatchDev/application_settings/issues/5)).
- Sections also stored as a singleton, so that libs can define and access parameters
  via their own Section (Issue [#46](https://github.com/StockwatchDev/application_settings/issues/46)).
- Literal SectionTypeStr exported.
- Convenience functions to specify filepath for config and settings via command-line
  [[#53](https://github.com/StockwatchDev/application_settings/issues/53)]

### Changed - 0.3.0

- The method `update` now is a class method (breaking).
- You cannot request a reload via method `get` anymore, use separate method `load`
  (breaking).
- A Container now is a specialization of a ContainerSection.

### Fixed - 0.3.0

- Default folder name no longer just a dot if container class is called Config or
  Settings.

## [0.2.0] - 2023-03-19

### Added - 0.2.0

- Files can be formatted as `toml` or `json`.
- Introduced settings, i.e., read-write parameters (where config is read-only).
- Now also useable with python 3.9.
- Documentation extended and served on Github Pages.

### Changed - 0.2.0

- File path for config / settings now via `set_filepath()` and no longer as argument of
  `get()`.

## [0.1.0] - 2023-02-13

### Added - 0.1.0

- Loading a `toml` file.
- Initializing a dataclass with the loaded toml and storing it as a singleton.
- Default path, folder and file name.
- Specification of a config file path via argument of `get()`.
- Validation using pydantic.
- README that explains it all.

[//]: # (Header for a release: ## [1.1.0] - 2019-02-15)

[//]: # (Sections: Added / Changed / Deprecated / Removed / Fixed)
