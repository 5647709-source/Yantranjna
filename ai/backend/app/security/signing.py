import base64
import hashlib
import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_DEFAULT_KEY_PATH = Path(__file__).resolve().parents[2] / "private_key.pem"


def _get_key_path() -> Path:
    configured = os.getenv("SIGNING_KEY_PATH")
    return Path(configured) if configured else _DEFAULT_KEY_PATH


def _load_or_create_private_key() -> Ed25519PrivateKey:
    key_path = _get_key_path()
    if key_path.exists():
        return serialization.load_pem_private_key(key_path.read_bytes(), password=None)

    key_path.parent.mkdir(parents=True, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return private_key


def canonical_json(data: dict) -> str:
    """Serialize a dict deterministically so hashes/signatures stay stable."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def sign_payload(payload: dict) -> dict:
    """Sign canonical JSON payload with Ed25519 and return payload_json, SHA-256 hash, and base64 signature."""
    private_key = _load_or_create_private_key()
    raw = canonical_json(payload)
    raw_bytes = raw.encode("utf-8")

    data_hash = hashlib.sha256(raw_bytes).hexdigest()
    signature = base64.b64encode(private_key.sign(raw_bytes)).decode("ascii")

    return {
        "payload_json": raw,
        "data_hash": data_hash,
        "signature": signature,
    }


def verify_signature(payload: dict, signature_b64: str) -> dict:
    """Verify an Ed25519 signature over canonical JSON payload."""
    private_key = _load_or_create_private_key()
    public_key = private_key.public_key()

    raw_bytes = canonical_json(payload).encode("utf-8")
    computed_hash = hashlib.sha256(raw_bytes).hexdigest()

    try:
        sig_bytes = base64.b64decode(signature_b64)
        public_key.verify(sig_bytes, raw_bytes)
        return {"valid": True, "tampered": False, "computed_hash": computed_hash}
    except (InvalidSignature, ValueError):
        return {"valid": False, "tampered": True, "computed_hash": computed_hash}


def get_public_key_pem() -> str:
    """Return the Ed25519 public key in PEM format for independent verification."""
    private_key = _load_or_create_private_key()
    return (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
