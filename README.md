# Fraximus Secure Journal — Single Administrator Network Edition

A Streamlit project journal based on the supplied Fraximus Secure Journal v2 source and logo.

## What changed in this edition

- **No public Create Account page.** One administrator account is initialized once from the command line.
- **No email verification / SMTP dependency.** Login is by administrator email and password.
- **Password login remains enabled.** The email supplied during setup is the administrator login identifier, not a passwordless access route.
- Optional authenticator-app TOTP remains available under Security Settings.
- One-time recovery codes are now accepted at login when TOTP is enabled; each successful recovery code is consumed.
- Argon2 password hashing; Scrypt-derived per-account encryption key; AES-256-GCM encryption for project descriptions, confidential notes, photographs and stored TOTP secret.
- Account-level login throttling: five failed attempts trigger a 15-minute lockout.
- 30-minute inactive-session timeout.
- SQLite WAL mode, full synchronous writes, foreign-key enforcement and configurable persistent data directory.
- Fixed Sign & Export startup-order bug: `sign_export_page` is defined before the app calls `main()`.
- Existing project directory, dashboard, photos, PDF export, signature option, audit trail, backup/restore and branding retained.

## Important credential handling

The administrator email is preconfigured as `franciskimani764@gmail.com` by default. The password supplied in the request is **not embedded in the Python source, ZIP archive, Git history, or `.env.example`**. On first setup, you enter it privately in a terminal prompt. This prevents the password from being exposed to anyone who can inspect the source archive or repository.

Use a unique, strong password. The initializer enforces at least 12 characters, uppercase, lowercase, a number and a special character. The password is also used to derive the encryption key. If it is lost, encrypted journal content cannot be decrypted; there is no password-reset recovery for encrypted data.

## Windows 10 / VS Code setup

1. Extract the ZIP into a normal folder.
2. Open that folder in VS Code.
3. Open Terminal → New Terminal.
4. Run:

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python initialize_admin.py
```

5. Start locally:

```powershell
.\run_local.bat
```

6. Open `http://127.0.0.1:8501` and sign in using the administrator email and password entered during initialization.

If you already used the previous Fraximus build and have `data/fraximus.db`, make a separate backup first, then copy the entire old `data` folder into this new project before the first launch. This preserves your existing account, encrypted projects and photographs; the new app adds its login-throttling table automatically. If an account already exists in the database, the initializer will not overwrite it. The old account's password and TOTP setting remain in effect. Do not delete the database to fix login issues; doing so deletes the only copy of local records unless you have a verified backup.

## Access from another device on the same trusted Wi-Fi/LAN

1. On the host computer, run `run_lan.ps1` from PowerShell.
2. Find the host's private IPv4 address using `ipconfig`.
3. From another device on the same trusted network, open `http://HOST_PRIVATE_IP:8501`.
4. Allow access only on a trusted **Private** Windows network profile. Do not create a public firewall rule or router port-forward.

This LAN mode uses plain HTTP and is intended only for a trusted private network. Do not use it across untrusted Wi-Fi or the public internet.

## Internet deployment requirements

This application is a security-conscious starter, **not a production-certified multi-user service**. Do not expose Streamlit's raw port directly to the internet. Before remote internet access:

- Run behind a maintained HTTPS reverse proxy (TLS 1.2+), with strict host allow-listing and secure headers.
- Restrict inbound firewall access to the reverse proxy; keep port 8501 private.
- Use a persistent encrypted server volume and set `FRAXIMUS_DATA_DIR` to that mounted directory **before first initialization**. Back up the database and encryption material separately and test restore.
- Restrict server/host access, apply OS and dependency updates, monitor logs, and run independent security testing.
- Use a private VPN (for example, WireGuard or a managed zero-trust access layer) for personal access where possible, rather than publishing the journal openly.
- Do not store real customer, investor, or highly sensitive data until a qualified security review has been completed.

Streamlit session state is not a substitute for a dedicated identity provider or a hardened session-management system. This edition is designed for one administrator account, not concurrent separate user accounts. The built-in lockout is per account identifier; a production reverse proxy should also enforce request/IP rate limits. SQLite on a network share is not supported; keep the database on a local persistent disk attached to the application host.

## Data and backups

- Default database: `data/fraximus.db` (or `$FRAXIMUS_DATA_DIR/fraximus.db` when configured).
- Photographs are stored encrypted as database blobs.
- Encrypted backup archives are created by the application in `backups/`.
- Keep at least one offline backup and periodically test restoration.
- Never commit `.env`, database files, backups, or Streamlit secrets to GitHub.

## Git / version control workflow

Use a **private** GitHub repository. Commit application source only. Keep `.env`, `data/`, `backups/`, `exports/`, and secrets out of Git. Test every change locally before deploying it. Keep a tagged known-good release so you can roll back code without overwriting the persistent data volume.

## PDF footer and logo

Every generated PDF should include the requested Fraximus property footer. The supplied logo remains in `assets/fraximus_logo.png` and is used by the application/PDF layout.

## Checks

```powershell
python -m compileall .
python -m unittest discover -s tests -v
```

These checks do not constitute a penetration test or production security certification.
