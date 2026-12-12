import datetime
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pathlib import Path

from .share import get_pvt_path, get_cert_dir_path


def get_pvt_key():
    filepath = Path(get_pvt_path()) / "pvt.pem"
    try:
        with open(filepath, "rb") as f:
            pvt = serialization.load_pem_private_key(f.read(), password=None)
            print("Existing key read")
    except:
        pvt = ec.generate_private_key(ec.SECP256R1())
        with open(filepath, "wb") as f:
            f.write(
                pvt.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption(),
                )
            )
    return pvt


def ensure_valid_cert(
    cert_pem, private_key, common_name="ShakespeareGPT", valid_days=365
):
    pub_fmt = dict(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    now = datetime.datetime.now(datetime.timezone.utc)

    try:
        cert = x509.load_pem_x509_certificate(cert_pem)

        not_before = getattr(
            cert, "not_valid_before_utc", None
        ) or cert.not_valid_before.replace(tzinfo=datetime.timezone.utc)
        not_after = getattr(
            cert, "not_valid_after_utc", None
        ) or cert.not_valid_after.replace(tzinfo=datetime.timezone.utc)

        in_window = not_before <= now <= not_after
        key_matches = cert.public_key().public_bytes(
            **pub_fmt
        ) == private_key.public_key().public_bytes(**pub_fmt)
        if in_window and key_matches:
            return None
    except (ValueError, TypeError):
        pass  # missing / unparsable cert -> regenerate

    # --- Generate self-signed cert ---
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    new_cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))  # clock-skew margin
        .not_valid_after(now + datetime.timedelta(days=valid_days))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(private_key, hashes.SHA256())
    )
    return new_cert.public_bytes(serialization.Encoding.PEM)


def get_cert():
    cert_path = Path(get_cert_dir_path()) / "cert.pem"
    cert_val = None
    try:
        with open(cert_path, "rb") as f:
            cert_val = f.read()
    except:
        pass
    cert_val2 = ensure_valid_cert(cert_val, get_pvt_key())
    if cert_val2:
        cert_val = cert_val2
        with open(cert_path, "wb") as f:
            f.write(cert_val)
    return cert_val


def get_pub_key():
    pvt = get_pvt_key()
    pub = pvt.public_key()
    return pub


def validate_signature(data, sig):
    pub = get_pub_key()
    pub.verify(sig, data, ec.ECDSA(hashes.SHA256()))


def sign(data):
    return get_pvt_key().sign(data, ec.ECDSA(hashes.SHA256()))


def hash(data):
    digest = hashes.Hash(hashes.SHA256())
    digest.update(data)
    return digest.finalize()
