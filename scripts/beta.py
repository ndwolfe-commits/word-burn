"""TestFlight for outside testers, through the App Store Connect API.

Usage: python3 scripts/beta.py <action>
  status   show groups, testers, latest builds, test information, review state (changes nothing)
  setup    create the "Friends" external group if missing and add the latest build to it
  info     write the test information from docs/beta-info.json
  submit   send the latest build to Apple's TestFlight review
  invite EMAIL FIRST LAST   invite someone to the App Store Connect team (Marketing role, Word Burn only)
  family EMAIL              add an accepted team member to the internal "Family" group
  who EMAIL                 show whether the invitation is pending or accepted
  link     turn on the public link for "Friends" (limit 10) and print it
Reads ASC_KEY_ID, ASC_ISSUER_ID and ASC_KEY_P8 from the environment.
"""
import json, os, sys, time, urllib.request, urllib.error
import jwt

BUNDLE = "net.nathanwolfe.wordburn"
GROUP = "Friends"
API = "https://api.appstoreconnect.apple.com/v1"
token = jwt.encode(
    {"iss": os.environ["ASC_ISSUER_ID"], "iat": int(time.time()), "exp": int(time.time()) + 900, "aud": "appstoreconnect-v1"},
    os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(method, path, body=None, ok_fail=False):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = f"App Store Connect said {e.code} to {method} {path}: {e.read().decode()[:1500]}"
        if ok_fail:
            print(msg); return None
        print(msg); sys.exit(2)

app = call("GET", f"/apps?filter[bundleId]={BUNDLE}")["data"][0]
APP = app["id"]

def groups():
    return call("GET", f"/apps/{APP}/betaGroups?limit=50")["data"]

def latest_builds(n=5):
    r = call("GET", f"/builds?filter[app]={APP}&sort=-uploadedDate&limit={n}&include=buildBetaDetail,preReleaseVersion")
    inc = {(i["type"], i["id"]): i for i in r.get("included", [])}
    out = []
    for b in r["data"]:
        rel = b["relationships"]
        bd = inc.get(("buildBetaDetails", (rel["buildBetaDetail"]["data"] or {}).get("id")), {}).get("attributes", {})
        pv = inc.get(("preReleaseVersions", (rel["preReleaseVersion"]["data"] or {}).get("id")), {}).get("attributes", {})
        out.append({"id": b["id"], "version": pv.get("version"), "build": b["attributes"]["version"],
                    "uploaded": b["attributes"]["uploadedDate"], "processing": b["attributes"]["processingState"],
                    "expired": b["attributes"]["expired"], "encryption_answered": b["attributes"].get("usesNonExemptEncryption"),
                    "internal": bd.get("internalBuildState"), "external": bd.get("externalBuildState")})
    return out

def friends():
    return next((g for g in groups() if g["attributes"]["name"] == GROUP and not g["attributes"]["isInternalGroup"]), None)

action = sys.argv[1]

if action == "status":
    print("APP:", app["attributes"]["name"], APP, "main language:", app["attributes"].get("primaryLocale"))
    for g in groups():
        a = g["attributes"]
        testers = call("GET", f"/betaGroups/{g['id']}/betaTesters?limit=50")["data"]
        blds = call("GET", f"/betaGroups/{g['id']}/builds?limit=20")["data"]
        print(f"GROUP: {a['name']} | {'internal' if a['isInternalGroup'] else 'external'} | public link on: {a.get('publicLinkEnabled')} | link: {a.get('publicLink')} | limit: {a.get('publicLinkLimit')} (limit on: {a.get('publicLinkLimitEnabled')})")
        for t in testers:
            ta = t["attributes"]
            print(f"   tester: {ta.get('firstName') or ''} {ta.get('lastName') or ''} <{ta.get('email')}> state={ta.get('state')}")
        print(f"   builds in group: {[b['attributes']['version'] for b in blds]}")
    for b in latest_builds():
        print("BUILD:", json.dumps(b))
    print("TEST INFO:", json.dumps([l["attributes"] for l in call("GET", f"/apps/{APP}/betaAppLocalizations")["data"]]))
    print("REVIEW DETAIL:", json.dumps(call("GET", f"/apps/{APP}/betaAppReviewDetail")["data"]["attributes"]))
    lic = call("GET", f"/apps/{APP}/betaLicenseAgreement", ok_fail=True)
    print("LICENSE:", json.dumps(lic["data"]["attributes"] if lic else None))
    subs = call("GET", f"/betaAppReviewSubmissions?filter[build]={latest_builds(1)[0]['id']}", ok_fail=True)
    print("LATEST BUILD REVIEW SUBMISSIONS:", json.dumps([s["attributes"] for s in (subs or {}).get("data", [])]))
    wn = call("GET", f"/builds/{latest_builds(1)[0]['id']}/betaBuildLocalizations", ok_fail=True)
    print("WHAT TO TEST (latest build):", json.dumps([l["attributes"] for l in (wn or {}).get("data", [])]))

elif action == "setup":
    g = friends()
    if not g:
        g = call("POST", "/betaGroups", {"data": {"type": "betaGroups", "attributes": {"name": GROUP},
                 "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]
        print("Created group", GROUP, g["id"])
    else:
        print("Group already there", g["id"])
    b = latest_builds(1)[0]
    call("POST", f"/betaGroups/{g['id']}/relationships/builds", {"data": [{"type": "builds", "id": b["id"]}]})
    print("Added build", b["version"], b["build"], "to", GROUP)

elif action == "info":
    info = json.load(open("docs/beta-info.json"))
    locs = call("GET", f"/apps/{APP}/betaAppLocalizations")["data"]
    attrs = {k: info[k] for k in ("description", "feedbackEmail", "privacyPolicyUrl", "marketingUrl") if info.get(k)}
    # Apple wants the test information in the app's own main language (en-GB here), so write it there and in en-US.
    for locale in dict.fromkeys([app["attributes"].get("primaryLocale") or "en-US", "en-US"]):
        have = next((l for l in locs if l["attributes"]["locale"] == locale), None)
        if have:
            call("PATCH", f"/betaAppLocalizations/{have['id']}", {"data": {"type": "betaAppLocalizations", "id": have["id"], "attributes": attrs}})
        else:
            call("POST", "/betaAppLocalizations", {"data": {"type": "betaAppLocalizations", "attributes": {"locale": locale, **attrs},
                 "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})
        print("Test information written for", locale)
    rd = info["review"]
    call("PATCH", f"/betaAppReviewDetails/{APP}", {"data": {"type": "betaAppReviewDetails", "id": APP, "attributes": rd}})
    print("Review contact written")
    b = latest_builds(1)[0]
    wl = call("GET", f"/builds/{b['id']}/betaBuildLocalizations")["data"]
    for locale in dict.fromkeys([app["attributes"].get("primaryLocale") or "en-US", "en-US"]):
        have = next((l for l in wl if l["attributes"]["locale"] == locale), None)
        if have:
            call("PATCH", f"/betaBuildLocalizations/{have['id']}", {"data": {"type": "betaBuildLocalizations", "id": have["id"], "attributes": {"whatsNew": info["whatToTest"]}}})
        else:
            call("POST", "/betaBuildLocalizations", {"data": {"type": "betaBuildLocalizations", "attributes": {"locale": locale, "whatsNew": info["whatToTest"]},
                 "relationships": {"build": {"data": {"type": "builds", "id": b["id"]}}}}})
        print("What to Test written for build", b["build"], locale)

elif action == "submit":
    b = latest_builds(1)[0]
    r = call("POST", "/betaAppReviewSubmissions", {"data": {"type": "betaAppReviewSubmissions",
             "relationships": {"build": {"data": {"type": "builds", "id": b["id"]}}}}})
    print("Submitted build", b["version"], b["build"], "state:", r["data"]["attributes"])

elif action == "link":
    g = friends()
    r = call("PATCH", f"/betaGroups/{g['id']}", {"data": {"type": "betaGroups", "id": g["id"], "attributes": {
        "publicLinkEnabled": True, "publicLinkLimitEnabled": True, "publicLinkLimit": 10, "feedbackEnabled": True}}})
    print("PUBLIC LINK:", r["data"]["attributes"].get("publicLink"), "limit", r["data"]["attributes"].get("publicLinkLimit"))

elif action == "invite":
    email, first, last = sys.argv[2], sys.argv[3], sys.argv[4]
    r = call("POST", "/userInvitations", {"data": {"type": "userInvitations", "attributes": {
        "email": email, "firstName": first, "lastName": last, "roles": ["MARKETING"],
        "allAppsVisible": False, "provisioningAllowed": False},
        "relationships": {"visibleApps": {"data": [{"type": "apps", "id": APP}]}}}})
    print("INVITED:", email, r["data"]["attributes"].get("expirationDate"))

elif action == "who":
    email = sys.argv[2]
    inv = call("GET", f"/userInvitations?filter[email]={email}")["data"]
    users = call("GET", f"/users?filter[username]={email}")["data"]
    print("PENDING INVITES:", [i["attributes"] for i in inv])
    print("USERS:", [u["attributes"] for u in users])

elif action == "family":
    email = sys.argv[2]
    fam = next(g for g in groups() if g["attributes"]["isInternalGroup"] and g["attributes"]["name"] == "Family")
    users = call("GET", f"/users?filter[username]={email}")["data"]
    if not users:
        print("NOT YET: no accepted team member with", email); sys.exit(3)
    u = users[0]["attributes"]
    r = call("POST", "/betaTesters", {"data": {"type": "betaTesters", "attributes": {
        "email": email, "firstName": u.get("firstName"), "lastName": u.get("lastName")},
        "relationships": {"betaGroups": {"data": [{"type": "betaGroups", "id": fam["id"]}]}}}})
    print("ADDED TO FAMILY:", email, r["data"]["attributes"].get("state"))
