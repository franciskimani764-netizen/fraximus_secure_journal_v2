"""Create the one permitted administrator account. Run once from the project folder."""
import os, getpass, secrets
from dotenv import load_dotenv
load_dotenv()
from database import init_db, create_user, get_user
from security import hash_password, derive_key, validate_password

init_db()
email = os.getenv("ADMIN_EMAIL", "franciskimani764@gmail.com").strip().lower()
existing = get_user(email)
if existing:
    print(f"Administrator account already exists for {email}. No changes made.")
    raise SystemExit(0)
print("Fraximus first-run administrator setup")
print(f"Administrator email: {email}")
print("Enter the administrator password privately. It will not be saved in this script.")
password = getpass.getpass("Password: ")
confirm = getpass.getpass("Confirm password: ")
if password != confirm:
    raise SystemExit("Passwords do not match.")
ok, message = validate_password(password, email.split("@")[0])
if not ok:
    raise SystemExit(message)
salt = secrets.token_bytes(16)
uid = create_user("fraximus_admin", email, hash_password(password), salt.hex())
if not uid:
    raise SystemExit("Could not create administrator. Check whether this email or username already exists.")
# Derive once here to validate the configured KDF path; the encrypted journal key is derived at login.
derive_key(password, salt)
print("Administrator initialized. Start the app and sign in with this email and password.")
print("Keep an independent secure backup of the password: encrypted journal content cannot be recovered without it.")
