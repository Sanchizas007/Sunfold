#!/usr/bin/env python3
"""Names and descriptions of the three Sunfold Pro purchases (and the subscription group) in every store locale.

    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-iap.py           # what is missing (read only)
    ASC_KEY_ID=… ASC_ISSUER_ID=… python3 Tools/asc-iap.py --apply   # create the missing localisations

Until 1.4 the group, both subscriptions and the lifetime purchase were localised in three languages only (en-US, ru, uk)
while the store page speaks eighteen. Limits (Apple): name 30 characters, description 45. Safe to re-run: a locale that
already exists is left alone. On a purchase that is already approved, the first new localisation opens a new version of it
that goes to review with the app version.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402

BUNDLE_ID = "app.sunfold"
NAME_LIMIT, DESC_LIMIT = 30, 45

# locale: (monthly, yearly, lifetime, description)
TEXT = {
    "en-GB":   ("Monthly", "Yearly", "Lifetime", "Every schedule, history, charts and widgets."),
    "en-AU":   ("Monthly", "Yearly", "Lifetime", "Every schedule, history, charts and widgets."),
    "en-CA":   ("Monthly", "Yearly", "Lifetime", "Every schedule, history, charts and widgets."),
    "de-DE":   ("Monatlich", "Jährlich", "Lebenslang", "Alle Rhythmen, Verlauf, Diagramme, Widgets."),
    "fr-FR":   ("Mensuel", "Annuel", "À vie", "Rythmes, historique, graphiques et widgets."),
    "es-ES":   ("Mensual", "Anual", "De por vida", "Pautas, historial, gráficos y widgets."),
    "es-MX":   ("Mensual", "Anual", "De por vida", "Pautas, historial, gráficos y widgets."),
    "pt-BR":   ("Mensal", "Anual", "Vitalício", "Ritmos, histórico, gráficos e widgets."),
    "it":      ("Mensile", "Annuale", "A vita", "Schemi, cronologia, grafici e widget."),
    "nl-NL":   ("Maandelijks", "Jaarlijks", "Voor altijd", "Schema’s, geschiedenis, grafieken, widgets."),
    "pl":      ("Miesięczny", "Roczny", "Na zawsze", "Wszystkie plany, historia, wykresy i widżety."),
    "ja":      ("月額", "年額", "買い切り", "すべてのスケジュール、履歴、グラフ、ウィジェット。"),
    "ko":      ("월간", "연간", "평생", "모든 스케줄, 기록, 차트, 위젯."),
    "zh-Hans": ("月付", "年付", "永久", "全部断食方案、历史记录、图表和小组件。"),
    "zh-Hant": ("月付", "年付", "永久", "全部斷食方案、歷史紀錄、圖表和小工具。"),
}
GROUP_NAME = "Sunfold Pro"
PRODUCTS = {"app.sunfold.pro.monthly": 0, "app.sunfold.pro.yearly": 1, "app.sunfold.pro.lifetime": 2}


def ref(kind, identifier):
    return {"data": {"type": kind, "id": identifier}}


def check():
    for locale, (m, y, lt, desc) in TEXT.items():
        for part in (m, y, lt):
            name = f"Sunfold Pro — {part}"
            if len(name) > NAME_LIMIT:
                sys.exit(f"{locale}: name too long ({len(name)}): {name}")
        if len(desc) > DESC_LIMIT:
            sys.exit(f"{locale}: description too long ({len(desc)}): {desc}")


def main():
    check()
    apply = "--apply" in sys.argv
    app = asc.request("GET", "/v1/apps", params={"filter[bundleId]": BUNDLE_ID})["data"][0]["id"]
    made = 0

    def create(kind, attributes, relationship, parent_type, parent_id, what):
        nonlocal made
        made += 1
        if not apply:
            print(f"  [dry run] {what}")
            return
        asc.request("POST", f"/v1/{kind}", {"data": {"type": kind, "attributes": attributes,
                                                   "relationships": {relationship: ref(parent_type, parent_id)}}})
        print(f"  {what}")

    groups, _ = asc.get_all(f"/v1/apps/{app}/subscriptionGroups")
    for group in groups:
        have = {x["attributes"]["locale"] for x in asc.get_all(
            f"/v1/subscriptionGroups/{group['id']}/subscriptionGroupLocalizations", {"limit": 50})[0]}
        print(f"group {group['attributes']['referenceName']}: has {sorted(have)}")
        for locale in TEXT:
            if locale not in have:
                create("subscriptionGroupLocalizations", {"locale": locale, "name": GROUP_NAME},
                       "subscriptionGroup", "subscriptionGroups", group["id"], f"group {locale}: {GROUP_NAME}")
        subs, _ = asc.get_all(f"/v1/subscriptionGroups/{group['id']}/subscriptions")
        for sub in subs:
            product = sub["attributes"]["productId"]
            index = PRODUCTS[product]
            have = {x["attributes"]["locale"] for x in asc.get_all(
                f"/v1/subscriptions/{sub['id']}/subscriptionLocalizations", {"limit": 50})[0]}
            print(f"{product}: has {sorted(have)}")
            for locale, texts in TEXT.items():
                if locale not in have:
                    name = f"Sunfold Pro — {texts[index]}"
                    create("subscriptionLocalizations", {"locale": locale, "name": name, "description": texts[3]},
                           "subscription", "subscriptions", sub["id"], f"{product} {locale}: {name}")

    purchases, _ = asc.get_all(f"/v1/apps/{app}/inAppPurchasesV2")
    for purchase in purchases:
        product = purchase["attributes"]["productId"]
        index = PRODUCTS[product]
        have = {x["attributes"]["locale"] for x in asc.get_all(
            f"/v2/inAppPurchases/{purchase['id']}/inAppPurchaseLocalizations", {"limit": 50})[0]}
        print(f"{product}: has {sorted(have)}")
        for locale, texts in TEXT.items():
            if locale not in have:
                name = f"Sunfold Pro — {texts[index]}"
                create("inAppPurchaseLocalizations", {"locale": locale, "name": name, "description": texts[3]},
                       "inAppPurchaseV2", "inAppPurchases", purchase["id"], f"{product} {locale}: {name}")
    print(f"{made} localisations {'created' if apply else 'missing'}"
          + ("" if apply else " — read only, add --apply to create them"))


if __name__ == "__main__":
    try:
        main()
    except asc.APIError as error:
        sys.exit(str(error))
