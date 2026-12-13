from pathlib import Path
from io import BytesIO
from zipfile import ZipFile

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
OFFICIAL_DIR = BASE_DIR / "official"

ASSET_URL = (
    "https://aleph-omega.vercel.app/assets/"
    "studio-task-assets/t04-real-information-board/"
    "t04-real-information-board-public-v1.zip"
)


def main():

    print("[1/3] Downloading official ALEPH assets")

    response = requests.get(
        ASSET_URL,
        timeout=(10, 60),
        allow_redirects=False,
    )

    response.raise_for_status()

    if response.status_code != 200:
        raise RuntimeError("Unexpected download status")

    OFFICIAL_DIR.mkdir(parents=True, exist_ok=True)

    print("[2/3] Validating archive paths")

    with ZipFile(BytesIO(response.content)) as archive:

        for member in archive.infolist():

            target = (OFFICIAL_DIR / member.filename).resolve()

            if not target.is_relative_to(OFFICIAL_DIR.resolve()):
                raise RuntimeError("Unsafe archive path")

        print("[3/3] Extracting official assets")

        archive.extractall(OFFICIAL_DIR)

    print("OFFICIAL ASSETS: DOWNLOAD SUCCESS")


if __name__ == "__main__":
    main()
