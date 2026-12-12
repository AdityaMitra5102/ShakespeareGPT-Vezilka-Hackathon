import subprocess
from pathlib import Path

FOLDER = "shared_drive"

NETWORK = "*S-1-5-2"
OWNER = "*S-1-3-4"
EVERYONE = "*S-1-1-0"

DENY = "/deny"
ALLOW = "/grant"


def perms(path, *args):
    subprocess.run(["icacls", path, *args], check=True)


def get_abs_path():
    Path(FOLDER).mkdir(parents=True, exist_ok=True)
    abs_path = Path(FOLDER).resolve(strict=True)
    return str(abs_path)


def get_cert_dir_path():
    folder_path = get_abs_path()
    cert_path = Path(folder_path) / "cert"
    cert_path.mkdir(parents=True, exist_ok=True)
    return str(cert_path.resolve(strict=True))


def get_pvt_path():
    path = Path.home() / "secret_dir"
    path.mkdir(exist_ok=True)
    perms(path, DENY, f"{NETWORK}:(OI)(CI)(F)", "/T")
    return str(path.resolve())


def create_share(name="shared", grant="Everyone,CHANGE"):
    folder_path = get_abs_path()
    try:
        r = subprocess.run(
            ["net", "share", f"{name}={folder_path}", f"/GRANT:{grant}"], check=True
        )
    except:
        print(f"Either it is already shared or share {folder_path} manually")
    cert_dir = get_cert_dir_path()
    perms(cert_dir, ALLOW, f"{OWNER}:(OI)(CI)(RC)")
    perms(cert_dir, ALLOW, f"{EVERYONE}:(OI)(CI)(RX)")
    subprocess.run(["icacls", str(cert_dir), "/remove:d", NETWORK], check=True)
    perms(cert_dir, DENY, f"{NETWORK}:(WD,AD,DC)")
    perms(cert_dir, DENY, f"{NETWORK}:(OI)(IO)(WD,AD)")
    perms(cert_dir, DENY, f"{NETWORK}:(CI)(IO)(WD,AD,DC)")
