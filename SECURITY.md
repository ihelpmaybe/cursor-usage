# Security

## Scope

This is a **local** Cursor weekly-usage desk. It reads a Cursor session token from the desktop install on the same machine and calls Cursor’s usage APIs. It is not a hosted multi-tenant service.

## Reporting

Email security issues to the repository owner via GitHub Security Advisories on the public repo (preferred) or open a private report if Advisories are unavailable.

## Expectations

- Do not expose the bind address to the public internet.
- Do not commit `data/last-usage.json`, ledgers, tasks, or `burn-config.json`.
- Do not put API tokens or passwords in the optional burn-script field.
- Vendor cryptography under `_vendor/` is for optional DPAPI/keyring paths; keep versions pinned in `requirements.txt`.
