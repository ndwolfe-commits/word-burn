#!/usr/bin/env python3
"""Make, or take away, what Apple needs to sign one upload, using the API key in the environment (never printed).

  signing.py make  BUNDLE NAME OUTDIR   new private key and distribution certificate, and an App Store profile for BUNDLE
  signing.py clean OUTDIR               delete that profile and revoke that certificate

Everything lives for one run only: nothing has to be kept anywhere between runs, and revoking the certificate afterwards
does not affect builds already sent to Apple. OUTDIR gets key.pem, cert.pem, profile.mobileprovision and ids.json."""
import base64, json, os, subprocess, sys, time, urllib.request, urllib.error
import jwt

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 900, "aud": "appstoreconnect-v1"},
                      os.environ["ASC_KEY_P8"], algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"]})

def call(method, path, body=None, ok_missing=False):
    req = urllib.request.Request("https://api.appstoreconnect.apple.com" + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read(); return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if ok_missing and e.code == 404: return {}
        sys.exit("App Store Connect said no (%s) to %s %s: %s" % (e.code, method, path.split("?")[0], e.read().decode()[:800]))

def make(bundle, name, out):
    os.makedirs(out, exist_ok=True)
    key, csr = os.path.join(out, "key.pem"), os.path.join(out, "csr.pem")
    subprocess.run(["openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", csr,
                    "-subj", "/CN=Word Burn upload/O=Word Burn/C=GB"], check=True, capture_output=True)
    csr_text = "".join(l for l in open(csr).read().splitlines() if "-----" not in l)
    cert = call("POST", "/v1/certificates", {"data": {"type": "certificates", "attributes": {"certificateType": "DISTRIBUTION", "csrContent": csr_text}}})["data"]
    ids = {"certificate": cert["id"]}
    json.dump(ids, open(os.path.join(out, "ids.json"), "w"))                     # written at once, so clean can revoke even if a later step fails
    der = base64.b64decode(cert["attributes"]["certificateContent"])
    pem = "-----BEGIN CERTIFICATE-----\n" + "\n".join(base64.b64encode(der).decode()[i:i + 64] for i in range(0, len(base64.b64encode(der)), 64)) + "\n-----END CERTIFICATE-----\n"
    open(os.path.join(out, "cert.pem"), "w").write(pem)
    bid = [b for b in call("GET", "/v1/bundleIds?filter[identifier]=" + bundle + "&limit=200")["data"] if b["attributes"]["identifier"] == bundle]
    if not bid: sys.exit("The bundle ID %s is not registered with Apple." % bundle)
    prof = call("POST", "/v1/profiles", {"data": {"type": "profiles", "attributes": {"name": name, "profileType": "IOS_APP_STORE"},
        "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": bid[0]["id"]}},
                          "certificates": {"data": [{"type": "certificates", "id": cert["id"]}]}}}})["data"]
    ids["profile"] = prof["id"]; json.dump(ids, open(os.path.join(out, "ids.json"), "w"))
    open(os.path.join(out, "profile.mobileprovision"), "wb").write(base64.b64decode(prof["attributes"]["profileContent"]))
    print("Made a one-run certificate and the profile", name, file=sys.stderr)

def clean(out):
    try: ids = json.load(open(os.path.join(out, "ids.json")))
    except Exception: print("Nothing to clean up.", file=sys.stderr); return
    if ids.get("profile"): call("DELETE", "/v1/profiles/" + ids["profile"], ok_missing=True); print("Deleted the profile.", file=sys.stderr)
    if ids.get("certificate"): call("DELETE", "/v1/certificates/" + ids["certificate"], ok_missing=True); print("Revoked the certificate.", file=sys.stderr)

if __name__ == "__main__":
    if sys.argv[1] == "make": make(*sys.argv[2:5])
    elif sys.argv[1] == "clean": clean(sys.argv[2])
    else: sys.exit("make or clean")
