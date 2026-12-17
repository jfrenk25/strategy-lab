"""Signs read requests to Kalshi with the key held in GitHub secrets. Never prints the key, its ID or any account detail."""
import base64, os, time
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, padding

def load():
    kid, pem = os.environ.get("KALSHI_KEY_ID", "").strip(), os.environ.get("KALSHI_PRIVATE_KEY", "").strip()
    if not kid or not pem: raise SystemExit(f"missing secret: KALSHI_KEY_ID {'ok' if kid else 'EMPTY'}, KALSHI_PRIVATE_KEY {'ok' if pem else 'EMPTY'}")
    try: return kid, serialization.load_pem_private_key((pem.replace("\r", "") + "\n").encode(), password=None)
    except Exception as e: raise SystemExit(f"the private key could not be read ({type(e).__name__}): starts with BEGIN line {pem.startswith('-----BEGIN')}, ends with END line {pem.endswith('-----')}, lines {pem.count(chr(10)) + 1}")

def headers(kid, key, path, method="GET"):
    ts = str(int(time.time() * 1000)); m = (ts + method + path).encode()
    s = key.sign(m) if isinstance(key, ed25519.Ed25519PrivateKey) else key.sign(m, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH), hashes.SHA256())
    return {"KALSHI-ACCESS-KEY": kid, "KALSHI-ACCESS-SIGNATURE": base64.b64encode(s).decode(), "KALSHI-ACCESS-TIMESTAMP": ts}
