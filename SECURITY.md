# Security Policy

## Scope

MSI RGB Control interacts with local USB HID devices (`/dev/hidraw*`) and optionally updates local system files (`/etc/systemd/system/keyboard-backlight.service` and `/lib/systemd/system-sleep/keyboard-backlight`) via `sudo -n` when the user explicitly clicks **Save Default**.

## Reporting a Vulnerability

If you discover a security issue (for example, command injection, unsafe file handling, or privilege escalation risk), please **do not** open a public issue.

Instead, report it privately via GitHub Security Advisories on the [fhrrrzy/msi-rgb-control](https://github.com/fhrrrzy/msi-rgb-control/security) repository, and we will respond as quickly as possible.
