from pathlib import Path

from datetime import datetime, timezone

from cryptography import x509

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from pathlib import Path
import traceback

SHARED = Path("Z:/")


def validate_cert_get_pubkey(cert_pem):
    cert = x509.load_pem_x509_certificate(cert_pem)

    now = datetime.now(timezone.utc)
    if now < cert.not_valid_before_utc:
        raise ValueError(
            f"Certificate not yet valid (starts {cert.not_valid_before_utc})"
        )
    if now > cert.not_valid_after_utc:
        raise ValueError(f"Certificate expired ({cert.not_valid_after_utc})")

    try:
        cert.verify_directly_issued_by(cert)
    except Exception as e:
        raise ValueError(f"Self-signature verification failed: {e}")

    return cert.public_key()


def get_pub():
    cert_path = SHARED / "cert" / "cert.pem"
    with open(cert_path, "rb") as f:
        cert_pem = f.read()
    pub_key = validate_cert_get_pubkey(cert_pem)
    return pub_key


def validate_signature(data, sig):
    pub_key = get_pub()
    pub_key.verify(sig, data, ec.ECDSA(hashes.SHA256()))


def hash(data):
    digest = hashes.Hash(hashes.SHA256())
    digest.update(data)
    return digest.finalize()


def validate_embeddings_err(filename):
    with open(f"{filename}:meta", "rb") as f:
        metadata = f.read()
    file_hash = metadata[:32]
    embed_hash = metadata[32:64]
    sig = metadata[64:]
    validate_signature(file_hash + embed_hash, sig)
    with open(filename, "rb") as f:
        assert hash(f.read()) == file_hash
    with open(f"{filename}:vector", "rb") as f:
        vector = f.read()
        assert hash(vector) == embed_hash

    return vector


def validate_embeddings(filename):
    try:
        return validate_embeddings_err(filename)
    except:
        # traceback.print_exc()
        print(f"{filename} might have been tampered. Not using.")
        return None
