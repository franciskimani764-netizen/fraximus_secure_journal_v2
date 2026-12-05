import os, re, hashlib, secrets, base64, hmac, struct, time, urllib.parse
from argon2 import PasswordHasher
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PH=PasswordHasher(time_cost=3,memory_cost=65536,parallelism=2,hash_len=32,salt_len=16)
def hash_password(p): return PH.hash(p)
def verify_password(p,h):
    try: return PH.verify(h,p)
    except Exception: return False

def validate_password(p,username=""):
    if len(p)<12: return False,"Password must contain at least 12 characters."
    if not re.search(r"[A-Z]",p) or not re.search(r"[a-z]",p) or not re.search(r"\d",p) or not re.search(r"[^A-Za-z0-9]",p):
        return False,"Include uppercase, lowercase, a number and a special character."
    if username and username.lower() in p.lower(): return False,"Password must not contain your username."
    common={"password123!","qwerty123!","letmein123!","admin123456!"}
    if p.lower() in common: return False,"Choose a less common password."
    return True,"Strong password."

def derive_key(password,salt):
    kdf=Scrypt(salt=salt,length=32,n=2**14,r=8,p=1)
    return kdf.derive(password.encode("utf-8"))

def encrypt_bytes(key,data):
    nonce=os.urandom(12); return b"FJ1"+nonce+AESGCM(key).encrypt(nonce,data,None)

def decrypt_bytes(key,blob):
    if not blob: return b""
    if not blob.startswith(b"FJ1"): raise ValueError("Unknown encrypted data format.")
    nonce=blob[3:15]; return AESGCM(key).decrypt(nonce,blob[15:],None)

def make_totp_secret(): return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
def encrypt_totp_secret(key,secret): return encrypt_bytes(key,secret.encode())
def decrypt_totp_secret(key,blob): return decrypt_bytes(key,blob).decode()

def _totp_code(secret, counter):
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset:offset+4])[0] & 0x7fffffff
    return f"{binary % 1_000_000:06d}"

def verify_totp(secret,token):
    token = str(token).strip()
    if not (len(token) == 6 and token.isdigit()): return False
    counter = int(time.time() // 30)
    return any(hmac.compare_digest(_totp_code(secret, counter + drift), token) for drift in (-1,0,1))

def totp_provisioning_uri(secret, name, issuer="Fraximus Secure Journal"):
    label = urllib.parse.quote(f"{issuer}:{name}", safe="")
    query = urllib.parse.urlencode({"secret": secret, "issuer": issuer, "algorithm": "SHA1", "digits": 6, "period": 30})
    return f"otpauth://totp/{label}?{query}"

def make_recovery_codes(): return [secrets.token_urlsafe(9) for _ in range(8)]
def hash_recovery_code(code): return hashlib.sha256(code.encode()).hexdigest()
def verify_recovery_code(code,stored): return secrets.compare_digest(hash_recovery_code(code),stored)
def sha256_bytes(data): return hashlib.sha256(data).hexdigest()
