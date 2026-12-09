import json

from jsonschema import Draft202012Validator, FormatChecker

from config import Config


FIXTURE_DIR = Config.OFFICIAL_DIR / "fixtures"

FIXTURE_NAMES = (
    "normal-d1-a",
    "normal-d1-b",
    "normal-d2",
    "timeout",
    "auth-401",
    "rate-429",
    "offline",
    "schema-break",
    "recover-d2",
)


def load_fixture(fixture_name):

    if fixture_name not in FIXTURE_NAMES:
        raise ValueError("Unsupported fixture name")

    fixture_path = FIXTURE_DIR / f"{fixture_name}.json"

    schema_path = Config.OFFICIAL_DIR / "fixture.schema.json"

    with schema_path.open("r", encoding="utf-8") as file:
        schema = json.load(file)

    with fixture_path.open("r", encoding="utf-8") as file:
        fixture = json.load(file)

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )

    validator.validate(fixture)

    return fixture


def list_fixtures():

    return [
        {
            "name": name,
            "fixture_id": fixture["fixture_id"],
            "description": fixture["description_ko"],
        }
        for name in FIXTURE_NAMES
        for fixture in [load_fixture(name)]
    ]