from Aditya.share import create_share
from Aditya.watcher import start_watch
from Aditya.crypto import get_cert
import ctypes


def main():
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise SystemExit("Run this script from an elevated (Administrator) prompt.")
    create_share()
    get_cert()
    start_watch()


if __name__ == "__main__":
    main()
