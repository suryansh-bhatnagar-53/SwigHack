"""List your saved Swiggy addresses as ID + label ONLY, to pick SWIGGY_ADDRESS_ID. Read-only.

Run from backend/ (after scripts/swiggy_login.py):
    .venv\\Scripts\\python scripts/swiggy_addresses.py

Swiggy needs one saved address id to load menus and coupons. This prints each address's id
and its labels (addressTag, addressCategory), never the address line or the phone number.
Copy the id you want into backend/.env as SWIGGY_ADDRESS_ID=...
To add a new address (e.g. your hostel), use the Swiggy app: this project never creates one.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "app" imports from backend/
from app.providers.mcp_client import SETUP_TOOLS, McpClient, McpError  # noqa: E402

# Field names as Swiggy's get_addresses returns them (seen 18 Dec 2026).
SHOWN_FIELDS = ("addressTag", "addressCategory")


def main() -> None:
    client = McpClient(allowed_tools=SETUP_TOOLS)  # the only place get_addresses is allowed
    page = 1
    while True:
        try:
            data = client.call_tool("get_addresses", {"page": page})
        except McpError as error:
            sys.exit(str(error))
        for address in data.get("addresses", []):
            labels = " / ".join(str(address.get(field) or "-") for field in SHOWN_FIELDS)
            print(f"{address.get('id')}   {labels}")
        if not data.get("pagination", {}).get("hasMore"):
            break
        page += 1
    if not data.get("pagination", {}).get("total"):
        print("No saved addresses. Add your hostel in the Swiggy app first, then run this again.")


if __name__ == "__main__":
    main()
