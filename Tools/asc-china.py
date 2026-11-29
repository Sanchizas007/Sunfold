#!/usr/bin/env python3
"""Takes mainland China (CHN) out of the availability of the APP, and reports what the purchases still have.

    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-china.py            # what is there now (read only)
    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-china.py --apply    # remove CHN from the app

Why: since 20 Nov 2026 App Store Connect asks for a security assessment and an AIGC declaration for the mainland
China storefront (new apps at once, released apps by 31 Jan 2027). We have no Chinese entity or ICP filing, so the
owner's decision is to leave that storefront. Hong Kong, Macao and Taiwan stay. Pattern: Renuqo/Tools/asc-china.py.

It takes effect at once, for every build. People in China who already have the app keep it; nobody there can buy.

The app itself is a flag on its territory record (PATCH). Subscriptions and in-app purchases have no per-territory
record and are the owner's to change on the web (Pricing and Availability), so this script only reports them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402

BUNDLE_ID = "app.sunfold"
TERRITORY = "CHN"


def main():
    apply = "--apply" in sys.argv
    app = asc.request("GET", "/v1/apps", params={"filter[bundleId]": BUNDLE_ID})["data"][0]["id"]
    availability = asc.request("GET", f"/v1/apps/{app}/appAvailabilityV2")["data"]["id"]
    items, _ = asc.get_all(f"/v2/appAvailabilities/{availability}/territoryAvailabilities",
                           {"include": "territory", "limit": 200})
    total = len(items)
    record = next((i for i in items if i["relationships"]["territory"]["data"]["id"] == TERRITORY), None)
    if record is None:
        sys.exit(f"{TERRITORY} is not among the {total} territories of the app")
    available = sum(1 for i in items if i["attributes"]["available"])
    on = record["attributes"]["available"]
    print(f"app: {available} of {total} territories available; {TERRITORY} is {'ON' if on else 'off'}")
    if on and apply:
        asc.request("PATCH", f"/v1/territoryAvailabilities/{record['id']}", {"data": {
            "type": "territoryAvailabilities", "id": record["id"], "attributes": {"available": False}}})
        print(f"  {TERRITORY} removed from the app")

    # Report only: purchases are changed on the web.
    groups, _ = asc.get_all(f"/v1/apps/{app}/subscriptionGroups")
    for group in groups:
        subs, _ = asc.get_all(f"/v1/subscriptionGroups/{group['id']}/subscriptions")
        for sub in subs:
            av = asc.request("GET", f"/v1/subscriptions/{sub['id']}/subscriptionAvailability")["data"]
            terr, _ = asc.get_all(f"/v1/subscriptionAvailabilities/{av['id']}/availableTerritories", {"limit": 200})
            has = any(t["id"] == TERRITORY for t in terr)
            print(f"{sub['attributes']['productId']}: {len(terr)} territories; {TERRITORY} is {'ON' if has else 'off'}")
    purchases, _ = asc.get_all(f"/v1/apps/{app}/inAppPurchasesV2")
    for purchase in purchases:
        av = asc.request("GET", f"/v2/inAppPurchases/{purchase['id']}/inAppPurchaseAvailability")["data"]
        terr, _ = asc.get_all(f"/v1/inAppPurchaseAvailabilities/{av['id']}/availableTerritories", {"limit": 200})
        has = any(t["id"] == TERRITORY for t in terr)
        print(f"{purchase['attributes']['productId']}: {len(terr)} territories; {TERRITORY} is {'ON' if has else 'off'}")
    if not apply:
        print("read only — add --apply to remove it from the app")


if __name__ == "__main__":
    try:
        main()
    except asc.APIError as error:
        sys.exit(str(error))
