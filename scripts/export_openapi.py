"""Write the API's OpenAPI document to web/openapi.json, for generating TypeScript types.

A test compares this file with the code, so the frontend's types cannot drift from the API.
"""

from __future__ import annotations

import json
from pathlib import Path

from api.docs import openapi_document

TARGET = Path(__file__).resolve().parents[1] / "web" / "openapi.json"


def main() -> None:
    TARGET.write_text(json.dumps(openapi_document(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
