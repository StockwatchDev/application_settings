# Configuration options

This chapter gives an overview of the parameters of `application_settings` itself. They
are set in your parameter files, next to your own parameters. All of them have a default,
so none of them has to be present.

## Config

TOML table: `[application_config]` (class `ApplicationConfigSection`)

| **Option** | **Type** | **Default** | **Description** |
| --- | --- | --- | --- |
| config_container_class | str | "application_settings.ConfigBase" | Fully qualified name of your config Container class. It is used when the path of the config file is given on the command line and the application does not specify the class. |
| strict_mode | bool | False | Apply [strict mode](./6-handling_deviations.md): unknown parameters and secrets that do not come from a reference are refused, and missing parameters and early access are logged as warnings. It does [not stop type coercion](./6-handling_deviations.md#when-your-parameter-file-does-not-adhere-to-the-specified-types). The application can [force it](./6-handling_deviations.md#force-strict-mode). |
| dotenv_file | str | "" | [Dotenv file](./8-secrets.md#environment-variables) with variables for `${env:...}` references. A relative path is relative to the folder of the config file. `""` means: no dotenv file. |
| secrets_dir | str | "" | [Secrets folder](./8-secrets.md#files-in-the-secrets-folder) with the files for `${secret:...}` references. A relative path is relative to the folder of the config file. `""` means: no secrets folder. |

[References](./8-secrets.md#references) cannot be used in this table.

## Settings

Member of the root object in the `json` file: `application_settings` (class
`ApplicationSettingsSection`)

| **Option** | **Type** | **Default** | **Description** |
| --- | --- | --- | --- |
| settings_container_class | str | "application_settings.SettingsBase" | Fully qualified name of your settings Container class. It is used when the path of the settings file is given on the command line and the application does not specify the class. |
| strict_mode | bool | False | Log missing parameters and early access as warnings. Settings are never refused because of [unknown parameters](./6-handling_deviations.md#when-your-parameter-file-contains-additional-unspecified-attributes). It does [not stop type coercion](./6-handling_deviations.md#when-your-parameter-file-does-not-adhere-to-the-specified-types). |
