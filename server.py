"""Loopback HTTPS server and simulated municipal OIDC issuer."""

import os, secrets, threading, time, logging
from urllib.parse import urlencode
from flask import redirect, request, session, render_template
from authlib.integrations.flask_client import OAuth
from authlib.integrations.base_client.errors import OAuthError
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser, hashes
from datetime import datetime, timezone, timedelta
from werkzeug.serving import make_server
from app import app, DATA, now, valid, require, one, login, init, tick, sql
from maintenance import daily
from config import STAFF_GROUPS, staff_name

PORT = int(os.getenv("CIVIC_PORT", "5000"))
BASE = f"https://localhost:{PORT}"
os.environ["PUBLIC_URL"] = BASE
ISS = BASE + "/demo"
CALLBACK = BASE + "/callback"
CLIENT = "civicfix"
SECRET = secrets.token_urlsafe(32)
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
codes = {}
cert = DATA / "localhost.pem"
staff = OAuth(app).register(
    "staff",
    client_id=CLIENT,
    client_secret=SECRET,
    server_metadata_url=ISS + "/.well-known/openid-configuration",
    client_kwargs={"scope": "openid"},
)


@app.get("/staff/change")
def change_department():
    return render_template(
        "staff.html", language=session.get("staff_language", "ar"),
        groups=STAFF_GROUPS, selected=session.get("staff_group", ""),
    )


@app.get("/staff")
def staff_login():
    group = request.args.get("group", "")
    valid(not group or group in STAFF_GROUPS)
    previous = session.pop("challenge", None)
    if previous:
        staff.framework.clear_state_data(session, previous[1])
    session["staff_group"] = group
    session["staff_language"] = "en" if request.args.get("lang") == "en" else "ar"
    return staff.authorize_redirect(CALLBACK)


@app.get("/callback")
def callback():
    try:
        token = staff.authorize_access_token()
    except OAuthError:
        return "Invalid staff session", 403
    info = token["userinfo"]
    require(info["iss"] == ISS and info["aud"] == CLIENT and info["exp"] > now())
    u = one("select id from users where subject=?", info["sub"])
    require(u)
    login(u["id"])
    return redirect("/")


@app.get("/demo/.well-known/openid-configuration")
def config():
    return dict(
        issuer=ISS,
        authorization_endpoint=ISS + "/authorize",
        token_endpoint=ISS + "/token",
        jwks_uri=ISS + "/keys",
        response_types_supported=["code"],
        subject_types_supported=["public"],
        id_token_signing_alg_values_supported=["RS256"],
    )


@app.get("/demo/keys")
def keys():
    return dict(
        keys=[
            dict(
                jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True),
                kid="demo",
                use="sig",
                alg="RS256",
            )
        ]
    )


@app.get("/demo/authorize")
def authorize():
    q = request.args
    valid(
        q.get("redirect_uri") == CALLBACK
        and q.get("client_id") == CLIENT
        and q.get("response_type") == "code"
        and q.get("nonce")
        and q.get("state")
    )
    session["challenge"] = [q["nonce"], q["state"]]
    session.setdefault("csrf", secrets.token_hex(24))
    group = session.get("staff_group", "")
    language = session.get("staff_language", "ar")
    accounts = []
    for row in sql("""select subject,u.crew,coalesce(c.department,u.role) as section,
        (select count(*) from reports r where r.crew=u.crew
         and r.status in ('Assigned','In progress')) as active_count
        from users u left join crews c on c.id=u.crew
        where subject is not null order by u.id"""):
        if group and row["section"] != group:
            continue
        name = staff_name(row["section"], row["crew"])[language]
        if row["crew"] is not None:
            label = "بلاغات نشطة" if language == "ar" else "Active reports"
            name += f" · {label}: {row['active_count']}"
        accounts.append((row["subject"], name))
    return render_template(
        "staff.html",
        language=language,
        group=STAFF_GROUPS[group][language] if group else "",
        accounts=accounts,
        selection=q["state"],
        csrf=session["csrf"],
    )


@app.post("/demo/select")
def select_account():
    selection = request.form.get("selection")
    current = session.get("challenge")
    if selection is not None and (not current or selection != current[1]):
        return redirect("/staff/change", code=303)
    challenge = session.pop("challenge", None)
    valid(challenge)
    nonce, state = challenge
    sub = request.form["sub"]
    group = session.pop("staff_group", "")
    account = one(
        """select coalesce(c.department,u.role) from users u
                   left join crews c on c.id=u.crew where u.subject=?""",
        sub,
    )
    valid(account and (not group or account[0] == group))
    code = secrets.token_urlsafe()
    codes[code] = (sub, nonce, now() + 60)
    return redirect(CALLBACK + "?" + urlencode(dict(code=code, state=state)))


@app.post("/demo/token")
def issue():
    auth = request.authorization
    require(
        auth
        and auth.username == CLIENT
        and secrets.compare_digest(auth.password, SECRET)
    )
    valid(
        request.form.get("redirect_uri") == CALLBACK
        and request.form.get("grant_type") == "authorization_code"
    )
    item = codes.pop(request.form.get("code"), None)
    valid(item and item[2] > now())
    sub, nonce, _ = item
    token = jwt.encode(
        dict(iss=ISS, sub=sub, aud=CLIENT, nonce=nonce, iat=now(), exp=now() + 120),
        key,
        algorithm="RS256",
        headers={"kid": "demo"},
    )
    return dict(
        access_token=secrets.token_urlsafe(),
        token_type="Bearer",
        id_token=token,
        expires_in=120,
    )


def tls():
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    t = datetime.now(timezone.utc)
    c = (
        x509.CertificateBuilder()
        .issuer_name(name)
        .subject_name(name)
        .public_key(k.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(t - timedelta(minutes=5))
        .not_valid_after(t + timedelta(days=30))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False)
        .sign(k, hashes.SHA256())
    )
    cert.write_bytes(c.public_bytes(ser.Encoding.PEM))
    path = DATA / "private.pem"
    path.write_bytes(
        k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
    )
    os.environ["REQUESTS_CA_BUNDLE"] = str(cert)
    os.environ["NO_PROXY"] = "localhost,127.0.0.1"
    return str(cert), str(path)


def schedule():
    while True:
        try:
            tick()
            daily()
        except Exception:
            logging.exception("Maintenance failed")
        time.sleep(60)


if __name__ == "__main__":
    # Check before generating a new certificate for an already running instance.
    import socket

    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(
                f"Port {PORT} already in use. Close the first server before restarting."
            )
    init()
    server = make_server("127.0.0.1", PORT, app, threaded=True, ssl_context=tls())
    threading.Thread(target=schedule, daemon=True).start()
    print("CivicFix:", BASE, flush=True)
    server.serve_forever()
