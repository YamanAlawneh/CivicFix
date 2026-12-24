import server
import io, pytest, sqlite3, re
from PIL import Image
import app as a
import maintenance as m
from contextlib import closing


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    global c, clock
    monkeypatch.setattr(a, "DATA", tmp_path)
    monkeypatch.setattr(m, "DATA", tmp_path)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    clock = [1800000000]
    monkeypatch.setattr(a, "now", lambda: clock[0])
    monkeypatch.setattr(m, "now", a.now)
    a.init()
    a.app.testing = True
    c = a.app.test_client()
    with closing(a.connect()) as db, db:
        for i in [1, 2, 3]:
            db.execute(
                "insert into users(role,verified,email,last_seen) values('Resident',1,?,?)",
                (str(i), a.now()),
            )


def who(name):
    with closing(a.connect()) as db:
        uid = db.execute(
            "select id from users where subject=? or email=?", (name, name)
        ).fetchone()[0]
    with c.session_transaction() as s:
        s.update(uid=uid, csrf="test")


def post(path, **kw):
    return c.post("/api/" + path, data=kw, headers={"X-CSRF-Token": "test"})


def get(path):
    return c.get("/api/" + path)


def me():
    return get("me").json


def act(action, i=1, **kw):
    return post(f"reports/{i}/{action}", **kw)


def image():
    f = io.BytesIO()
    Image.new("RGB", (12, 10), "blue").save(f, "PNG")
    f.seek(0)
    return f, "test.png"


def create(user="1", **kw):
    who(user)
    data = dict(
        category="Pothole",
        district="North",
        description="private",
        lat=32.54321,
        lon=35.8,
    )
    data.update(kw)
    data.setdefault("deviceLat", data["lat"])
    data.setdefault("deviceLon", data["lon"])
    data.setdefault("accuracy", 5)
    data.setdefault("fixTime", a.now())
    return post("reports", **data)


def assign(i=1, p="High", crew=1):
    who("dispatcher")
    return act("assign", i, priority=p, crew=crew)


def resolve():
    who("crew1")
    assert act("accept").status_code == 200
    assert act("start").status_code == 200
    assert act("resolve", note="fixed", photo=image()).status_code == 200


def test_auth(capsys):
    c.get("/")
    assert c.post("/api/account/login").status_code == 403
    with c.session_transaction() as s:
        s["csrf"] = "test"

    def account(action):
        return post(
            "account/" + action, email="test@example.invalid", password="abcd1234"
        )

    assert (
        post(
            "account/register", email="test@example.invalid", password="abc1234"
        ).status_code
        == 400
    )
    assert account("register").status_code == 200
    assert account("login").status_code == 403
    token = capsys.readouterr().out.split("#verify=")[1].strip()
    assert post("account/verify", token=token).status_code == 200
    assert me()["role"] == "Resident"
    with c.session_transaction() as s:
        s["csrf"] = "test"
    post("account/logout")
    assert "role" not in me()
    with c.session_transaction() as s:
        s["csrf"] = "test"
    assert account("login").status_code == 200


def test_limit():
    for i in range(5):
        assert create(lat=32.4 + i / 100).status_code == 201
    clock[0] += a.DAY - 1
    assert create(lat=32.46).status_code == 429
    clock[0] += 1
    assert create(lat=32.46).status_code == 201


def test_merge():
    create(original=image())
    assert get("original/1").status_code == 200
    who("2")
    assert get("original/1").status_code == 403
    for distance, expected in [(49, [1]), (50, [1]), (50.01, []), (51, [])]:
        assert (
            post(
                "near",
                category="Pothole",
                lat=32.54321 + distance / 111194.92664,
                lon=35.8,
            ).json["matches"]
            == expected
        )
    assert create("2").status_code == 409
    create("2", **{"continue": "yes"})
    assert act("merge", 2, master=1).status_code == 403
    who("dispatcher")
    assert act("merge", 2, master=1).status_code == 200
    who("3")
    assert act("follow").status_code == 200
    assert act("follow").status_code == 409
    who("1")
    assert act("follow").status_code == 400
    assert get("map").json == [
        dict(
            category="Pothole",
            status="Submitted",
            followers=2,
            lat=32.543,
            lon=35.8,
            id=1,
        )
    ]
    assign()
    resolve()
    for u in ["2", "3"]:
        who(u)
        assert [x["event"] for x in me()["notices"]][:3] == [
            "resolve",
            "start",
            "assign",
        ]
        assert get("photo/1").status_code == 403


@pytest.mark.parametrize("priority,hours", a.HOURS.items())
def test_sla(priority, hours):
    create()
    assign(p=priority)
    who("crew1")
    r = me()["reports"][0]
    assert r["due"] == r["triaged"] + hours * 3600
    clock[0] += hours * 2880 - 1
    a.tick()
    assert not me()["notices"]
    clock[0] += 1
    a.tick()
    assert len(me()["notices"]) == 1
    who("supervisor")
    clock[0] = r["due"]
    a.tick()
    assert not me()["notices"]
    clock[0] += 1
    a.tick()
    a.tick()
    assert [n["event"] for n in me()["notices"]] == ["breach"]


def test_capacity():
    for i in range(9):
        create(str(i // 5 + 1), lat=32.4 + i / 100)
    assert assign(crew=6).status_code == 400
    for i in range(1, 9):
        assert assign(i).status_code == 200
    assert assign(9).status_code == 409


def test_repair_and_dispute():
    create()
    assign()
    who("crew2")
    assert act("start").status_code == 403
    who("crew1")
    assert act("accept").status_code == 200
    act("start")
    for data in [
        dict(note=" "),
        dict(note="fixed"),
        dict(note="fixed", photo=(io.BytesIO(b"junk"), "a.jpg")),
    ]:
        assert act("resolve", **data).status_code == 400
    with closing(a.connect()) as db, pytest.raises(sqlite3.IntegrityError):
        db.execute("update reports set status='Resolved'")
    act("resolve", photo=image(), note="ok")
    for i in range(2):
        who("1")
        assert act("reopen").status_code == 200
        who("crew1")
        assert me()["reports"][0]["status"] == "In progress"
        assert act("resolve", note="again", photo=image()).status_code == 200
    who("1")
    assert act("reopen").json["dispute"]
    assert me()["reports"][0]["status"] == "Resolved"
    who("supervisor")
    assert me()["notices"][0]["event"] == "dispute"


def test_week():
    create()
    assign()
    resolve()
    clock[0] += 7 * a.DAY - 1
    a.tick()
    who("1")
    assert me()["reports"][0]["status"] == "Resolved"
    clock[0] += 1
    assert act("reopen").status_code == 400
    a.tick()
    assert me()["reports"][0]["status"] == "Closed"


def test_stats_export_recovery(tmp_path):
    for i in range(3):
        create(lat=32.4 + i / 100)
        assign(i + 1)
    resolve()
    who("1")
    assert get("photo/1").status_code == 200
    assert act("confirm").status_code == 200
    clock[0] += a.DAY + 1
    who("crew1")
    assert act("accept", 2).status_code == 200
    act("start", 2)
    act("resolve", 2, note="late", photo=image())
    url = "dashboard?department=Roads&from=2027-01-01&to=2027-01-31"
    assert get(url).status_code == 403
    who("supervisor")
    stats = get(url).json
    assert (stats["resolved"], stats["ontime"], stats["overdue"]) == (2, 50, 1)
    assert stats["pending"] == stats["unaccepted"] == 1
    assert "audit" not in me()
    who("admin")
    assert len(me()["audit"]) == 15
    data = get("month.csv?month=2027-01").text
    assert len(data.splitlines()) == 2 and "private" not in data
    m.daily()
    dest = tmp_path / "restored"
    m.restore(next((tmp_path / "backups").iterdir()), dest)
    assert len(list(dest.glob("*.jpg"))) == 2
    with closing(sqlite3.connect(dest / "city.db")) as db:
        assert db.execute("select count(*) from reports").fetchone()[0] == 3


def test_reject():
    create()
    who("dispatcher")
    assert act("reject", reason=" ").status_code == 400
    assert act("reject", reason="outside").status_code == 200
    who("1")
    assert me()["reports"][0]["reason"] == "outside"
    assert get("map").json == []


def test_oidc_provider():

    from urllib.parse import urlparse, parse_qs
    import jwt

    who("1")
    assert c.get("/demo/.well-known/openid-configuration").json["issuer"] == server.ISS
    assert c.get("/demo/keys").json["keys"][0]["kid"] == "demo"
    assert (
        c.get(
            "/demo/authorize",
            query_string=dict(
                client_id=server.CLIENT,
                redirect_uri=server.CALLBACK,
                nonce="nonce",
                state="state",
                response_type="code",
            ),
        ).status_code
        == 200
    )
    location = c.post("/demo/select", data=dict(csrf="test", sub="supervisor")).location
    args = parse_qs(urlparse(location).query)
    assert args["state"] == ["state"]
    data = dict(
        code=args["code"][0],
        grant_type="authorization_code",
        redirect_uri=server.CALLBACK,
    )
    auth = (server.CLIENT, server.SECRET)
    assert c.post("/demo/token", data=data).status_code == 403
    token = c.post("/demo/token", data=data, auth=auth).json["id_token"]
    payload = jwt.decode(
        token,
        server.key.public_key(),
        algorithms=["RS256"],
        audience=server.CLIENT,
        issuer=server.ISS,
    )
    assert payload["nonce"] == "nonce" and payload["sub"] == "supervisor"
    assert c.post("/demo/token", data=data, auth=auth).status_code == 400


def test_expired_session(monkeypatch):
    from datetime import timedelta

    who("1")
    monkeypatch.setitem(
        a.app.config, "PERMANENT_SESSION_LIFETIME", timedelta(seconds=-1)
    )
    assert "role" not in me()


def test_report_scope():
    create()
    who("2")
    assert not me()["reports"]
    assert act("assign", priority="High", crew=1).status_code == 403
    assert act("confirm").status_code == 403
    who("admin")
    assert act("reject", reason="test").status_code == 403
    assert post("reports").status_code == 403
    assert "audit" in me()
    who("crew1")
    assert not me()["reports"]
    assert act("merge", master=1).status_code == 403
    assert act("follow").status_code == 403
    assert get("dashboard").status_code == 403


def test_reopen_with_full_crew_keeps_deadline():
    create()
    assign()
    resolve()
    for i in range(8):
        create("2" if i < 4 else "3", lat=32.4 + i / 100)
        assert assign(i + 2).status_code == 200
    who("1")
    due = me()["reports"][0]["due"]
    clock[0] += 60
    assert act("reopen").status_code == 200
    r = me()["reports"][0]
    assert (r["status"], r["crew"], r["due"]) == ("In progress", None, due)
    who("dispatcher")
    assert me()["notices"][0]["event"] == "capacity"
    assert act("reassign", crew=1).status_code == 409
    assert act("reassign", crew=6).status_code == 400
    assert act("reassign", crew=2).status_code == 200
    who("crew2")
    assert me()["reports"][0]["due"] == due
    assert act("start").status_code == 409
    assert act("accept").status_code == 200
    assert act("start").status_code == 200
    assert act("resolve", note="fixed", photo=image()).status_code == 200


def test_finish_between_timer_checks():
    create()
    assign()
    clock[0] += a.DAY + 1
    resolve()
    a.tick()
    assert [n["event"] for n in me()["notices"]] == ["warning"]
    who("supervisor")
    assert [n["event"] for n in me()["notices"]] == ["breach"]
    who("1")
    act("reopen")
    a.tick()
    who("supervisor")
    assert len(me()["notices"]) == 1


def test_merged_master_chain_and_rejection():
    create()
    create("2", **{"continue": "yes"})
    create("3", **{"continue": "yes"})
    who("dispatcher")
    assert act("merge", 1, master=2).status_code == 200
    assert act("merge", 2, master=3).status_code == 200
    assert get("map").json[0]["followers"] == 2
    assert act("reject", 3, reason="Private site").status_code == 200
    who("1")
    assert me()["reports"][0]["master"] == 3
    assert me()["notices"][0]["reason"] is None
    who("3")
    assert me()["notices"][0]["reason"] == "Private site"


def test_deadline_and_month_boundary():
    from datetime import datetime, timezone

    clock[0] = int(datetime(2028, 2, 28, tzinfo=timezone.utc).timestamp())
    create()
    assign()
    clock[0] += a.DAY
    resolve()
    who("1")
    act("confirm")
    assert "2028-02-29" in get("month.csv?month=2028-02").text
    assert len(get("month.csv?month=2028-03").text.splitlines()) == 1
    who("supervisor")
    assert (
        get("dashboard?department=Roads&from=2028-02-28&to=2028-02-28").json["ontime"]
        == 100
    )
    assert (
        get("dashboard?department=Roads&from=2028-02-29&to=2028-02-29").json["resolved"]
        == 0
    )


def test_retention(tmp_path):
    create(original=image())
    assign()
    resolve()
    who("1")
    act("confirm")
    clock[0] += 731 * a.DAY
    m.daily()
    assert not list(tmp_path.glob("*.jpg"))
    with closing(a.connect()) as db:
        assert not db.execute("select 1 from users where role='Resident'").fetchone()
        row = db.execute(
            "select owner,description,note,original,photo from reports"
        ).fetchone()
        assert tuple(row) == (None, "", None, None, None)
        assert not db.execute("select 1 from notices").fetchone()


def test_nearby_excludes_other_categories_and_terminal_states():
    create()
    assert create("2", category="Garbage").status_code == 201
    who("dispatcher")
    assert act("merge", 2, master=1).status_code == 400
    act("reject", 1, reason="Out of scope")
    assert create("3").status_code == 201
    assert get("map").json[0]["id"] != 1


def test_photos_private_and_validated():
    create(original=image())
    assign()
    who("crew1")
    assert get("original/1").status_code == 200
    assert act("accept").status_code == 200
    act("start")
    assert (
        act(
            "resolve", note="fix", photo=(io.BytesIO(b"x" * 5242881), "big.png")
        ).status_code
        == 400
    )
    assert act("resolve", note="fix", photo=image()).status_code == 200
    who("crew2")
    assert get("original/1").status_code == 403
    assert get("photo/1").status_code == 403
    assert get("map").json == []


def test_email_delivery_adapter(monkeypatch):
    import smtplib
    from unittest.mock import MagicMock

    smtp = MagicMock()
    monkeypatch.setattr(smtplib, "SMTP_SSL", smtp)
    for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
        monkeypatch.setenv(k, "test@example.invalid")
    who("1")
    result = post(
        "account/register", email="new@example.invalid", password="test1234567"
    )
    assert result.json == {"delivery": "smtp"}
    msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    assert msg["To"] == "new@example.invalid" and "#verify=" in msg.get_content()


def test_email_failure_can_retry(monkeypatch):
    import smtplib
    from unittest.mock import MagicMock

    monkeypatch.setenv("SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setattr(smtplib, "SMTP_SSL", MagicMock(side_effect=OSError()))
    who("1")
    data = dict(email="retry@example.invalid", password="local-login-123")
    assert post("account/register", **data).status_code == 503
    monkeypatch.delenv("SMTP_HOST")
    assert post("account/register", **data).json == {"delivery": "console"}


@pytest.mark.parametrize(
    "lat,lon",
    [
        (31.9539, 35.9106),
        (32.555, 35.85),
        (29.53, 35.01),
        (30.33, 35.44),
        (32.072, 36.09),
    ],
)
def test_jordan_cities(lat, lon):
    district = "South" if lat in (29.53, 30.33) else "North"
    assert create(lat=lat, lon=lon, district=district).status_code == 201
    assert me()["reports"][0]["district"] == district


@pytest.mark.parametrize("lat,lon", [(31.77, 35.22), (33.3, 36.3), (30, 38), (25, 55)])
def test_outside_jordan(lat, lon):
    assert create(lat=lat, lon=lon).status_code == 400
    assert post("near", category="Pothole", lat=lat, lon=lon).status_code == 400
    assert get("map").json == []


@pytest.mark.parametrize("lat,district", [(31.5,"North"), (31.49999,"South"), (31.18,"South")])
def test_service_boundary(lat, district):
    wrong = "North" if district == "South" else "South"
    assert create(lat=lat, district=wrong).status_code == 400
    assert not me()["reports"]
    assert create(lat=lat, district=district).status_code == 201
    assert me()["districtLat"] == 31.5


def test_service_dashboard():
    create(lat=29.53, lon=35.01, district="South")
    assign()
    resolve()
    who("supervisor")
    path = "dashboard?department=Roads&from=2020-01-01&to=2035-01-01&district="
    assert get(path+"South").json["resolved"] == 1
    assert get(path+"North").json["resolved"] == 0
    assert get(path).json["resolved"] == 1
    assert get(path+"other").status_code == 400


def test_existing_foreign_report_hidden():
    create()
    with closing(a.connect()) as db, db:
        db.execute("update reports set lat=31.77,lon=35.22")
    assert get("map").json == []
    assert len(me()["reports"]) == 1


@pytest.mark.parametrize(
    "group,subject,count",
    [
        ("Roads", "crew1", 5),
        ("Lighting", "crew6", 5),
        ("Sanitation", "crew11", 5),
        ("Drainage", "crew16", 5),
        ("Supervisor", "supervisor", 1),
        ("Admin", "admin", 1),
        ("Dispatcher", "dispatcher", 1),
    ],
)
def test_staff_department_filter(group, subject, count):
    who("1")
    with c.session_transaction() as session:
        session.update(staff_group=group, staff_language="en")
    page = c.get(
        "/demo/authorize",
        query_string=dict(
            client_id=server.CLIENT,
            redirect_uri=server.CALLBACK,
            nonce="n",
            state="s",
            response_type="code",
        ),
    )
    assert page.status_code == 200
    assert page.text.count("<option ") == count
    assert f'value="{subject}"' in page.text
    other = "admin" if group != "Admin" else "dispatcher"
    assert c.post("/demo/select", data=dict(csrf="test", sub=other)).status_code == 400
    who(subject)
    assert set(me()["staffName"]) == {"ar", "en"}


def test_accept_and_pending():
    create()
    assign()
    url = "dashboard?department=Roads&from=2027-01-01&to=2027-01-31"
    who("crew2")
    assert act("accept").status_code == 403
    who("crew1")
    due = me()["reports"][0]["due"]
    assert act("start").status_code == 409
    assert act("accept").status_code == 200
    assert act("accept").status_code == 409
    assert me()["reports"][0]["accepted"]
    who("admin")
    d = get(url).json
    assert (d["pending"], d["unaccepted"]) == (1, 0)
    assert get(url+"&district=South").json["pending"] == 0
    assert d["tasks"][0]["due"] == due
    who("crew1")
    assert act("start").status_code == 200
    who("supervisor")
    assert get(url).json["pending"] == 0


@pytest.mark.parametrize("sender", ["admin", "supervisor"])
def test_manual_message(sender):
    create()
    assign()
    for other in ("crew1", "dispatcher", "1"):
        who(other)
        assert act("message", crew=1, message="no").status_code == 403
    who(sender)
    assert act("message", crew=2, message="wrong").status_code == 409
    assert act("message", crew=1, message="  ").status_code == 400
    assert act("message", crew=1, message="x"*501).status_code == 400
    assert act("message", crew=1, message="Please accept").json["sent"]
    who("crew1")
    n = me()["notices"][0]
    assert (n["message"],n["sender"],n["event"]) == ("Please accept",sender.title(),"reminder")
    who("crew2")
    assert not me()["notices"]
    who("1")
    assert not any(n["message"] for n in me()["notices"])
    clock[0] += a.DAY+1
    who(sender)
    assert act("message", crew=1, message="Late").status_code == 200
    who("admin")
    entry = me()["audit"][0]
    assert entry["event"] == "manual-warning" and entry["message"] == "Late"
    assert entry["actor"] and entry["crew"] == 1 and entry["created"] == clock[0]
    resolve()
    who(sender)
    assert act("message", crew=1, message="closed").status_code == 400


@pytest.mark.parametrize("metres,expected", [(0,201),(50,201),(99.99,201),(100,201),(100.01,400),(150,400)])
def test_report_radius(metres, expected):
    import math
    y = 32.54321 + math.degrees(metres / 6371000)
    assert create(deviceLat=y).status_code == expected
    assert len(me()["reports"]) == int(expected == 201)
    assert me()["reportRadius"] == 100


@pytest.mark.parametrize("bad", [
    {"deviceLat": 31.95, "deviceLon": 35.91}, {"deviceLon": 35.802},
    {"deviceLat": "nan"}, {"deviceLon": "inf"}, {"accuracy": 101},
    {"accuracy": 0}, {"fixTime": 0}, {"fixTime": 9999999999},
])
def test_location_invalid(bad):
    assert create(**bad).status_code == 400
    assert not me()["reports"]


def test_location_required_even_on_duplicate_override():
    assert create().status_code == 201
    who("2")
    assert post("reports", category="Pothole", district="North", lat=32.54321,
                lon=35.8, description="missing fix").status_code == 400
    assert create("2", deviceLat=32.55, **{"continue":"yes"}).status_code == 400
    assert not me()["reports"]


@pytest.mark.parametrize("lang,label", [("ar", "بلاغات نشطة"), ("en", "Active reports")])
def test_crew_picker_counts(lang, label):
    def picker():
        with c.session_transaction() as session:
            session.update(staff_group="Roads", staff_language=lang)
        page = c.get("/demo/authorize", query_string=dict(
            client_id=server.CLIENT, redirect_uri=server.CALLBACK,
            nonce="n", state="s", response_type="code"))
        assert page.status_code == 200
        return dict(re.findall(r'<option value="([^"]+)">([^<]+)</option>', page.text))

    create()
    assign()
    create(lat=32.44)
    assign(2)
    who("crew1")
    assert act("accept").status_code == 200
    assert act("start").status_code == 200
    choices = picker()
    assert len(choices) == 5
    assert choices["crew1"].endswith(label + ": 2")
    assert choices["crew2"].endswith(label + ": 0")
    assert act("resolve", note="done", photo=image()).status_code == 200
    assert picker()["crew1"].endswith(label + ": 1")

def test_dispatch_deadlines():
    assert create().status_code == 201
    start = clock[0]
    assert get("dispatch").status_code == 403
    who("crew1")
    assert get("dispatch").status_code == 403
    for elapsed, state in [(1439, "pending"), (1440, "warning"),
                           (1800, "warning"), (1801, "overdue"), (1900, "overdue")]:
        clock[0] = start + elapsed
        a.tick()
        a.tick()
        for sub in ("dispatcher", "admin", "supervisor"):
            who(sub)
            item = get("dispatch").json["items"][0]
            assert item["state"] == state and item["elapsed"] == elapsed
            assert item["deadline"] == start + 1800 and "owner" not in item
            expected = (["dispatch-warning"] if elapsed >= 1440 else []) if sub == "dispatcher" else (
                ["dispatch-overdue"] if elapsed > 1800 else [])
            assert [n["event"] for n in me()["notices"]] == expected
    assert assign().status_code == 200
    assert get("dispatch").json["items"] == []
    who("admin")
    events = [x for x in me()["audit"] if x["event"].startswith("dispatch-")]
    assert len(events) == 2 and all(e["actor"] is None and e["due"] == start+1800 for e in events)
    who("crew1")
    assert me()["reports"][0]["due"] == clock[0] + 86400
    who("1")
    assert not any(n["event"].startswith("dispatch-") for n in me()["notices"])


def test_dispatch_between_checks():
    create()
    clock[0] += 1801
    assign()
    who("supervisor")
    assert [x["event"] for x in me()["notices"]] == ["dispatch-overdue"]


def test_dispatch_stops_on_merge_reject():
    create()
    create("2", **{"continue": "yes"})
    who("dispatcher")
    assert act("merge", 2, master=1).status_code == 200
    assert act("reject", 1, reason="invalid").status_code == 200
    clock[0] += 2000
    a.tick()
    assert not get("dispatch").json["items"]
    assert not me()["notices"]


@pytest.mark.parametrize("sub", ["admin", "supervisor"])
def test_crew_demo(sub):
    from config import DEPTS, staff_name
    who("dispatcher")
    assert c.get("/sla-demo").status_code == 403
    who(sub)
    before = me()
    for i, dept in enumerate(DEPTS.values()):
        crew = 5*i+3
        url = f"/sla-demo?dept={dept}&crew={crew}"
        for stage, counts in enumerate(["000", "000", "100", "100", "111", "111"]):
            lang = "ar" if stage % 2 else "en"
            response = c.get(f"{url}&lang={lang}&step={stage}")
            assert response.status_code == 200
            assert staff_name(dept, crew)[lang] in response.text
            assert "".join(re.findall(r'<b id="(?:crew|late|super)">(\d+)', response.text)) == counts
    assert c.get("/sla-demo?dept=Lighting&crew=1").status_code == 400
    assert me() == before


@pytest.mark.parametrize("fmt", ["HEIF", "AVIF", "WEBP", "TIFF", "GIF", "BMP", "JPEG"])
def test_camera_upload(fmt):
    buf = io.BytesIO()
    size = (5200, 3300) if fmt == "JPEG" else (2100, 1050) if fmt == "BMP" else (80, 60)
    Image.new("RGB", size, "green").save(buf, fmt)
    buf.seek(0)
    assert create(original=(buf, "camera." + fmt.lower())).status_code == 201
    with Image.open(io.BytesIO(get("original/1").data)) as saved:
        assert saved.format == "JPEG" and max(saved.size) <= 1800


@pytest.mark.parametrize("sub", ["admin", "supervisor"])
def test_dispatch_demo(sub):
    create()
    url = "/sla-demo?mode=dispatcher"
    for other in ("1", "crew1", "dispatcher"):
        who(other)
        assert c.get(url).status_code == 403
    who(sub)
    before = me(), get("dispatch").json
    for lang in ("ar", "en"):
        for stage, expected in enumerate(["000", "000", "100", "100", "111", "111"]):
            page = c.get(f"{url}&lang={lang}&step={stage}")
            assert page.status_code == 200
            assert "".join(re.findall(r'id="count-\w+">(\d+)', page.text)) == expected
            assert page.text.count("mode=dispatcher&amp;step=") == 8
            assert "00:24:00" in page.text and "00:30:01" in page.text
            assert "sla_picker.js" not in page.text
    assert c.get(url + "&step=6").status_code == 400
    assert (me(), get("dispatch").json) == before

@pytest.mark.parametrize("lang", ["ar", "en"])
def test_change_department_and_stale_tab(lang, monkeypatch):
    who("1")
    def redirect_to_provider(callback):
        from flask import redirect, request
        return redirect("/demo/authorize?" + server.urlencode(dict(
            client_id=server.CLIENT, redirect_uri=callback, nonce="n",
            state=request.args["group"], response_type="code")))
    monkeypatch.setattr(server.staff, "authorize_redirect", redirect_to_provider)
    for group, subject in [("Admin", "admin"), ("Supervisor", "supervisor"), ("Roads", "crew1")]:
        page = c.get(f"/staff?lang={lang}&group={group}", follow_redirects=True)
        assert page.status_code == 200 and f'value="{subject}"' in page.text
        assert 'href="/staff/change"' in page.text
        picker = c.get("/staff/change")
        assert f'lang="{lang}"' in picker.text and f'value="{group}" selected' in picker.text
    old = c.post("/demo/select", data=dict(csrf="test", sub="admin", selection="Admin"))
    assert old.status_code == 303 and old.location == "/staff/change"
    current = c.post("/demo/select", data=dict(csrf="test", sub="crew1", selection="Roads"))
    assert current.status_code == 302 and "state=Roads" in current.location
