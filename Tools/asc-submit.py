#!/usr/bin/env python3
"""Checks that version 1.4 is complete in App Store Connect and, on request, sends it to App Review.

    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-submit.py            # check only, changes nothing
    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-submit.py --submit   # create the submission, add items, submit

What it checks (and refuses to submit without): the version exists in PREPARE_FOR_SUBMISSION with release type
AFTER_APPROVAL, a VALID build is attached, all 18 locales have text + keywords + whatsNew + a full set of 6 screenshots,
the review notes are there, no other submission is open. Purchase versions waiting for review (the localisations of the
subscriptions and the lifetime purchase) go into the same submission where the API accepts them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402

BUNDLE_ID = "app.sunfold"
VERSION = "1.4"
LOCALES = 18
SHOTS = 6


def ref(kind, identifier):
    return {"data": {"type": kind, "id": identifier}}


def first(result):
    return result[0] if isinstance(result, tuple) else result


def main():
    submit = "--submit" in sys.argv
    app = asc.request("GET", "/v1/apps", params={"filter[bundleId]": BUNDLE_ID})["data"][0]["id"]
    versions = first(asc.get_all(f"/v1/apps/{app}/appStoreVersions", params={"filter[platform]": "IOS"}))
    version = next((v for v in versions if v["attributes"]["versionString"] == VERSION), None)
    problems = []
    if version is None:
        sys.exit(f"version {VERSION} does not exist")
    vid, attrs = version["id"], version["attributes"]
    print(f"version {VERSION}: {attrs['appStoreState']}, release {attrs.get('releaseType')}")
    if attrs["appStoreState"] != "PREPARE_FOR_SUBMISSION":
        problems.append(f"state is {attrs['appStoreState']}")
    if attrs.get("releaseType") != "AFTER_APPROVAL":
        problems.append("release type is not AFTER_APPROVAL")

    build = asc.request("GET", f"/v1/appStoreVersions/{vid}/build", params={"fields[builds]": "version,processingState"})["data"]
    if not build:
        problems.append("no build attached")
    else:
        print(f"build: {build['attributes']['version']} {build['attributes']['processingState']}")
        if build["attributes"]["processingState"] != "VALID":
            problems.append("build is not VALID")

    locs = first(asc.get_all(f"/v1/appStoreVersions/{vid}/appStoreVersionLocalizations", params={"limit": 50}))
    print(f"locales: {len(locs)}")
    if len(locs) != LOCALES:
        problems.append(f"{len(locs)} locales, expected {LOCALES}")
    for loc in locs:
        a = loc["attributes"]
        if not (a.get("description") and a.get("keywords") and a.get("whatsNew") and a.get("promotionalText")):
            problems.append(f"{a['locale']}: text fields missing")
        sets = asc.get_all(f"/v1/appStoreVersionLocalizations/{loc['id']}/appScreenshotSets",
                           params={"include": "appScreenshots", "limit": 10})
        included = sets[1] if isinstance(sets, tuple) else []
        done = sum(1 for i in included if i["type"] == "appScreenshots"
                   and i["attributes"].get("assetDeliveryState", {}).get("state") == "COMPLETE")
        if done != SHOTS:
            problems.append(f"{a['locale']}: {done} of {SHOTS} screenshots")

    detail = asc.request("GET", f"/v1/appStoreVersions/{vid}/appStoreReviewDetail")["data"]["attributes"]
    notes = detail.get("notes") or ""
    print(f"review notes: {len(notes)} characters; contact {'ok' if detail.get('contactEmail') else 'MISSING'}")
    if len(notes) < 500 or "AppsFlyer" not in notes:
        problems.append("review notes missing or do not mention AppsFlyer")

    subs = first(asc.get_all(f"/v1/apps/{app}/reviewSubmissions", params={"limit": 20}))
    open_ones = [s for s in subs if s["attributes"]["state"] in ("READY_FOR_REVIEW", "WAITING_FOR_REVIEW", "IN_REVIEW", "UNRESOLVED_ISSUES")]
    for s in open_ones:
        print(f"open submission {s['id']}: {s['attributes']['state']}")
    pending = [s for s in open_ones if s["attributes"]["state"] != "READY_FOR_REVIEW"]
    if pending:
        problems.append("another submission is already in the queue")

    if problems:
        print("\nNOT READY:\n  - " + "\n  - ".join(problems))
        sys.exit(1)
    print("\nREADY: everything the version needs is in place.")
    if not submit:
        print("check only — add --submit to send it to App Review")
        return

    draft = next((s for s in open_ones if s["attributes"]["state"] == "READY_FOR_REVIEW"), None)
    if draft:
        sid = draft["id"]
    else:
        sid = asc.request("POST", "/v1/reviewSubmissions", {"data": {
            "type": "reviewSubmissions", "attributes": {"platform": "IOS"},
            "relationships": {"app": ref("apps", app)}}})["data"]["id"]
    # A draft started on the web (subscription group, subscriptions, purchase) already holds items, so
    # "is it empty" says nothing about the version: just add it, and treat "already in" as fine.
    try:
        asc.request("POST", "/v1/reviewSubmissionItems", {"data": {
            "type": "reviewSubmissionItems",
            "relationships": {"reviewSubmission": ref("reviewSubmissions", sid),
                              "appStoreVersion": ref("appStoreVersions", vid)}}})
        print("added: version", VERSION)
    except asc.APIError as error:
        if "already" not in str(error).lower() and "duplicate" not in str(error).lower():
            raise
        print("version", VERSION, "was already in the submission")

    # Purchase versions that are waiting (new localisations on approved products).
    for purchase in first(asc.get_all(f"/v1/apps/{app}/inAppPurchasesV2", params={"limit": 20})):
        state = purchase["attributes"]["state"]
        if state in ("READY_TO_SUBMIT", "MISSING_METADATA"):
            try:
                asc.request("POST", "/v1/reviewSubmissionItems", {"data": {
                    "type": "reviewSubmissionItems",
                    "relationships": {"reviewSubmission": ref("reviewSubmissions", sid),
                                      "inAppPurchaseVersion": ref("inAppPurchaseVersions", purchase["id"])}}})
                print("added: purchase", purchase["attributes"]["productId"])
            except asc.APIError as error:
                print(f"purchase {purchase['attributes']['productId']} not added: {str(error)[:200]}")

    result = asc.request("PATCH", f"/v1/reviewSubmissions/{sid}", {"data": {
        "type": "reviewSubmissions", "id": sid, "attributes": {"submitted": True}}})["data"]["attributes"]
    print(f"submitted: {result['state']} {result.get('submittedDate')}")


if __name__ == "__main__":
    try:
        main()
    except asc.APIError as error:
        sys.exit(str(error))
