"""The App Store listing and submission, through the App Store Connect API.

Usage: python3 scripts/appstore.py <action>
  status    show the version, listing, category, age rating, price, availability, screenshots and review state (changes nothing)
  prepare   write the listing from docs/appstore/listing.json: version 1.0, texts, URLs, category, age rating (all none),
            content rights, price (free), availability (every territory except the EU until the EU trader question is
            answered on the website), review contact and notes
  shots     upload docs/appstore/*.png as the 6.9-inch iPhone screenshots (replaces what is there)
  eu        turn on the EU territories (after the EU trader question is answered on the website)
  submit    attach the newest processed 1.0 build and send the version to App Review
Apple does not allow the App Privacy answers or the EU trader status through this API: they are set on the website.
Reads ASC_KEY_ID, ASC_ISSUER_ID and ASC_KEY_P8 from the environment.
"""
import hashlib, json, os, sys, time, urllib.request, urllib.error
import jwt

BUNDLE = "net.nathanwolfe.wordburn"
VERSION = "1.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(ROOT, "docs", "appstore", "listing.json")))
EU = "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split()
token = jwt.encode(
    {"iss": os.environ["ASC_ISSUER_ID"], "iat": int(time.time()), "exp": int(time.time()) + 1200, "aud": "appstoreconnect-v1"},
    os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(method, path, body=None, ok_fail=False, base="https://api.appstoreconnect.apple.com/v1"):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = f"App Store Connect said {e.code} to {method} {path}: {e.read().decode()[:2500]}"
        print(msg)
        if ok_fail: return None
        sys.exit(2)

app = call("GET", f"/apps?filter[bundleId]={BUNDLE}")["data"][0]
APP = app["id"]

def version():
    vs = call("GET", f"/apps/{APP}/appStoreVersions?limit=20")["data"]
    open_v = [v for v in vs if v["attributes"]["appStoreState"] in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "INVALID_BINARY")]
    return (open_v or vs or [None])[0], vs

def app_info():
    infos = call("GET", f"/apps/{APP}/appInfos")["data"]
    return next((i for i in infos if i["attributes"].get("appStoreState") != "READY_FOR_SALE" and i["attributes"].get("state") != "READY_FOR_DISTRIBUTION"), infos[0])

def loc_of(path):
    locs = call("GET", path)["data"]
    main = app["attributes"]["primaryLocale"]
    return next((l for l in locs if l["attributes"]["locale"] == main), locs[0] if locs else None)

action = sys.argv[1]

if action == "status":
    print("APP:", app["attributes"]["name"], APP, "main language:", app["attributes"]["primaryLocale"], "content rights:", app["attributes"].get("contentRightsDeclaration"))
    v, vs = version()
    print("VERSIONS:", json.dumps([{k: x["attributes"].get(k) for k in ("versionString", "appStoreState", "releaseType", "copyright")} for x in vs]))
    info = app_info()
    print("APP INFO:", json.dumps(info["attributes"]))
    cat = call("GET", f"/appInfos/{info['id']}/primaryCategory", ok_fail=True)
    print("CATEGORY:", (cat or {}).get("data", {}) and cat["data"]["id"])
    il = loc_of(f"/appInfos/{info['id']}/appInfoLocalizations")
    print("APP INFO TEXT:", json.dumps(il and il["attributes"]))
    age = call("GET", f"/appInfos/{info['id']}/ageRatingDeclaration", ok_fail=True)
    print("AGE RATING:", json.dumps(age and age["data"]["attributes"]))
    if v:
        vl = loc_of(f"/appStoreVersions/{v['id']}/appStoreVersionLocalizations")
        print("VERSION TEXT:", json.dumps(vl and {k: (str(val)[:60] if val else val) for k, val in vl["attributes"].items()}))
        if vl:
            sets = call("GET", f"/appStoreVersionLocalizations/{vl['id']}/appScreenshotSets")["data"]
            for s in sets:
                n = call("GET", f"/appScreenshotSets/{s['id']}/appScreenshots")["data"]
                print("SCREENSHOTS:", s["attributes"]["screenshotDisplayType"], [(x["attributes"]["fileName"], (x["attributes"].get("assetDeliveryState") or {}).get("state")) for x in n])
        rd = call("GET", f"/appStoreVersions/{v['id']}/appStoreReviewDetail", ok_fail=True)
        print("REVIEW DETAIL:", json.dumps(rd and rd.get("data") and rd["data"]["attributes"]))
        b = call("GET", f"/appStoreVersions/{v['id']}/build", ok_fail=True)
        print("BUILD:", json.dumps(b and b.get("data") and b["data"]["attributes"].get("version")))
    ps = call("GET", f"/apps/{APP}/appPriceSchedule", ok_fail=True)
    print("PRICE SCHEDULE:", "set" if ps and ps.get("data") else "none")
    av = call("GET", f"/apps/{APP}/appAvailabilityV2", ok_fail=True)
    print("AVAILABILITY:", json.dumps(av and av.get("data") and av["data"]["attributes"]))
    subs = call("GET", f"/reviewSubmissions?filter[app]={APP}&limit=5", ok_fail=True)
    print("REVIEW SUBMISSIONS:", json.dumps([s["attributes"] for s in (subs or {}).get("data", [])]))

elif action == "prepare":
    assert len(L["keywords"]) <= 100, "keywords over 100 characters"
    v, _ = version()
    if not v or v["attributes"]["versionString"] != VERSION and v["attributes"]["appStoreState"] != "PREPARE_FOR_SUBMISSION":
        v = call("POST", "/appStoreVersions", {"data": {"type": "appStoreVersions", "attributes": {"platform": "IOS", "versionString": VERSION},
                 "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]
        print("Created version", VERSION)
    call("PATCH", f"/appStoreVersions/{v['id']}", {"data": {"type": "appStoreVersions", "id": v["id"],
         "attributes": {"versionString": VERSION, "copyright": L["copyright"], "releaseType": "AFTER_APPROVAL"}}})
    vl = loc_of(f"/appStoreVersions/{v['id']}/appStoreVersionLocalizations")
    attrs = {"description": L["description"], "keywords": L["keywords"], "supportUrl": L["supportUrl"], "promotionalText": L["promotionalText"]}
    if L.get("marketingUrl"): attrs["marketingUrl"] = L["marketingUrl"]
    call("PATCH", f"/appStoreVersionLocalizations/{vl['id']}", {"data": {"type": "appStoreVersionLocalizations", "id": vl["id"], "attributes": attrs}})
    print("Version text written")
    info = app_info()
    il = loc_of(f"/appInfos/{info['id']}/appInfoLocalizations")
    call("PATCH", f"/appInfoLocalizations/{il['id']}", {"data": {"type": "appInfoLocalizations", "id": il["id"],
         "attributes": {"subtitle": L["subtitle"], "privacyPolicyUrl": L["privacyPolicyUrl"]}}})
    if il["attributes"].get("name") != L["name"]:
        r = call("PATCH", f"/appInfoLocalizations/{il['id']}", {"data": {"type": "appInfoLocalizations", "id": il["id"], "attributes": {"name": L["name"]}}}, ok_fail=True)
        print("Name set to", L["name"] if r else "(kept " + str(il["attributes"].get("name")) + ")")
    call("PATCH", f"/appInfos/{info['id']}", {"data": {"type": "appInfos", "id": info["id"],
         "relationships": {"primaryCategory": {"data": {"type": "appCategories", "id": L["category"]}}}}})
    print("Subtitle, privacy URL and category written")
    age = call("GET", f"/appInfos/{info['id']}/ageRatingDeclaration")["data"]
    # Every question answered "none" or "no", all in one go (Apple wants the full set together). Apple's list and types
    # change, so the answers are corrected from Apple's own complaints: wrong type, or a question missing.
    import re
    skip = {"kidsAgeBand", "ageRatingOverride", "koreaAgeRatingOverride", "ageRatingOverrideV2", "developerAgeRatingInfoUrl", "gracRatingClassificationNumber"}
    want = {k: (False if isinstance(val, bool) else "NONE") for k, val in age["attributes"].items() if k not in skip}
    for attempt in range(60):
        req = urllib.request.Request(f"https://api.appstoreconnect.apple.com/v1/ageRatingDeclarations/{age['id']}", method="PATCH",
              data=json.dumps({"data": {"type": "ageRatingDeclarations", "id": age["id"], "attributes": want}}).encode(),
              headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req).read(); print("Age rating answered (all none/no):", json.dumps(want)); break
        except urllib.error.HTTPError as e:
            err = e.read().decode()
            m = re.search(r"attribute '(\w+)'\. Expected a (BOOLEAN|STRING)", err)
            n = re.search(r"value for the attribute '(\w+)'", err)
            if m: want[m.group(1)] = False if m.group(2) == "BOOLEAN" else "NONE"
            elif n: want[n.group(1)] = "NONE"
            else: print("Age rating NOT written:", err[:800]); break
    call("PATCH", f"/apps/{APP}", {"data": {"type": "apps", "id": APP, "attributes": {"contentRightsDeclaration": "DOES_NOT_USE_THIRD_PARTY_CONTENT"}}})
    print("Content rights answered")
    ps = call("GET", f"/apps/{APP}/appPriceSchedule/manualPrices?limit=1", ok_fail=True)
    if not (ps or {}).get("data") or "price" in sys.argv[2:]:
        pts = call("GET", f"/apps/{APP}/appPricePoints?filter[territory]=USA&limit=200")["data"]
        free = next(p for p in pts if float(p["attributes"]["customerPrice"]) == 0)
        call("POST", "/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {
                "app": {"data": {"type": "apps", "id": APP}}, "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                "manualPrices": {"data": [{"type": "appPrices", "id": "${price}"}]}}},
              "included": [{"type": "appPrices", "id": "${price}", "attributes": {"startDate": None},
                            "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free["id"]}}}}]})
        print("Price set: free")
    if not (call("GET", f"/apps/{APP}/appAvailabilityV2", ok_fail=True) or {}).get("data"):
        terrs = [t["id"] for t in call("GET", "/territories?limit=200")["data"]]
        keep = [t for t in terrs if t not in EU]
        call("POST", "/appAvailabilities", {"data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": False},
                "relationships": {"app": {"data": {"type": "apps", "id": APP}},
                                  "territoryAvailabilities": {"data": [{"type": "territoryAvailabilities", "id": "${" + t + "}"} for t in terrs]}}},
              "included": [{"type": "territoryAvailabilities", "id": "${" + t + "}", "attributes": {"available": t in keep},
                            "relationships": {"territory": {"data": {"type": "territories", "id": t}}}} for t in terrs]},
             base="https://api.appstoreconnect.apple.com/v2")
        print(f"Availability set: {len(keep)} territories (EU left out for now)")
    rv = L["review"]
    rd = call("GET", f"/appStoreVersions/{v['id']}/appStoreReviewDetail", ok_fail=True)
    if rd and rd.get("data"):
        call("PATCH", f"/appStoreReviewDetails/{rd['data']['id']}", {"data": {"type": "appStoreReviewDetails", "id": rd["data"]["id"], "attributes": rv}})
    else:
        call("POST", "/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": rv,
             "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": v["id"]}}}}})
    print("Review contact and notes written")

elif action == "shots":
    v, _ = version()
    vl = loc_of(f"/appStoreVersions/{v['id']}/appStoreVersionLocalizations")
    sets = call("GET", f"/appStoreVersionLocalizations/{vl['id']}/appScreenshotSets")["data"]
    s = next((x for x in sets if x["attributes"]["screenshotDisplayType"] == "APP_IPHONE_67"), None)
    if s:
        for old in call("GET", f"/appScreenshotSets/{s['id']}/appScreenshots")["data"]:
            call("DELETE", f"/appScreenshots/{old['id']}")
    else:
        s = call("POST", "/appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": "APP_IPHONE_67"},
                 "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": vl["id"]}}}}})["data"]
    for name in L["screenshots"]:
        data = open(os.path.join(ROOT, "docs", "appstore", name), "rb").read()
        sh = call("POST", "/appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": name, "fileSize": len(data)},
                  "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": s["id"]}}}}})["data"]
        for op in sh["attributes"]["uploadOperations"]:
            part = data[op["offset"]: op["offset"] + op["length"]]
            req = urllib.request.Request(op["url"], method=op["method"], data=part, headers={h["name"]: h["value"] for h in op.get("requestHeaders", [])})
            urllib.request.urlopen(req).read()
        call("PATCH", f"/appScreenshots/{sh['id']}", {"data": {"type": "appScreenshots", "id": sh["id"],
             "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
        print("Uploaded", name)

elif action == "eu":
    # Turn on the EU territories once the EU trader question is answered on the website.
    av = call("GET", f"/apps/{APP}/appAvailabilityV2")["data"]
    tas, nxt = [], f"/appAvailabilities/{av['id']}/territoryAvailabilities?limit=200&include=territory"
    while nxt:
        r = call("GET", nxt, base="https://api.appstoreconnect.apple.com/v2")
        tas += r["data"]; nxt = (r.get("links") or {}).get("next", "").replace("https://api.appstoreconnect.apple.com/v2", "") or None
    on = 0
    for t in tas:
        terr = t["relationships"]["territory"]["data"]["id"]
        if terr in EU and not t["attributes"].get("available"):
            call("PATCH", f"/territoryAvailabilities/{t['id']}", {"data": {"type": "territoryAvailabilities", "id": t["id"], "attributes": {"available": True}}})
            on += 1
        # China mainland needs a government filing (ICP) and security and AI-content assessments: left out.
        if terr == "CHN" and t["attributes"].get("available"):
            call("PATCH", f"/territoryAvailabilities/{t['id']}", {"data": {"type": "territoryAvailabilities", "id": t["id"], "attributes": {"available": False}}})
            print("China mainland turned off")
    print("EU territories turned on:", on, "of", len(EU))

elif action == "submit":
    v, _ = version()
    bs = call("GET", f"/builds?filter[app]={APP}&filter[preReleaseVersion.version]={VERSION}&filter[processingState]=VALID&sort=-uploadedDate&limit=1")["data"]
    if not bs: print("No processed", VERSION, "build yet"); sys.exit(1)
    b = bs[0]
    if b["attributes"].get("usesNonExemptEncryption") is None:
        call("PATCH", f"/builds/{b['id']}", {"data": {"type": "builds", "id": b["id"], "attributes": {"usesNonExemptEncryption": False}}})
    call("PATCH", f"/appStoreVersions/{v['id']}", {"data": {"type": "appStoreVersions", "id": v["id"],
         "relationships": {"build": {"data": {"type": "builds", "id": b["id"]}}}}})
    print("Attached build", b["attributes"]["version"])
    sub = call("POST", "/reviewSubmissions", {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"},
               "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]
    call("POST", "/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems",
         "relationships": {"reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
                           "appStoreVersion": {"data": {"type": "appStoreVersions", "id": v["id"]}}}}})
    call("PATCH", f"/reviewSubmissions/{sub['id']}", {"data": {"type": "reviewSubmissions", "id": sub["id"], "attributes": {"submitted": True}}})
    print("Submitted version", VERSION, "with build", b["attributes"]["version"], "to App Review")
elif action == "avail":
    # Where the app is on sale: each territory's available flag and Apple's content status (why it may not show yet).
    a = call("GET", f"/apps/{APP}/appAvailabilityV2", ok_fail=True)
    if not (a or {}).get("data"): print("No availability set"); sys.exit(1)
    url = f"/appAvailabilities/{a['data']['id']}/territoryAvailabilities?include=territory&limit=200"
    rows = []
    while url:
        r = call("GET", url, base="https://api.appstoreconnect.apple.com/v2")
        rows += r["data"]; nxt = (r.get("links") or {}).get("next")
        url = nxt.replace("https://api.appstoreconnect.apple.com/v2", "") if nxt else None
    on = [x for x in rows if x["attributes"].get("available")]
    print("AVAILABLE IN", len(on), "of", len(rows), "territories; availableInNewTerritories:", a["data"]["attributes"].get("availableInNewTerritories"))
    for x in rows:
        t = x["relationships"]["territory"]["data"]["id"]
        if t in ("USA", "GBR", "FRA", "DEU", "CHN", "CAN") or x["attributes"].get("contentStatuses") not in (None, [], ["AVAILABLE"]):
            print("TERR:", t, x["attributes"].get("available"), x["attributes"].get("contentStatuses"), x["attributes"].get("releaseDate"))
else:
    print(__doc__); sys.exit(1)
