import base64
import hashlib
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

KEY_PATH = Path("private_key.pem")


def _load_or_create_private_key() -> Ed25519PrivateKey:
    if KEY_PATH.exists():
        return serialization.load_pem_private_key(KEY_PATH.read_bytes(), password=None)

    private_key = Ed25519PrivateKey.generate()
    KEY_PATH.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return private_key


def canonical_json(data: dict) -> str:
    """Deterministic JSON string so key order/spaces don't break signatures."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def sign_payload(payload: dict) -> dict:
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
    private_key = _load_or_create_private_key()
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")