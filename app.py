import json, csv, io, math, os, re, secrets, sqlite3, time
from pathlib import Path
from datetime import datetime, timezone, timedelta
from flask import (
    Flask,
    request,
    session,
    abort,
    g,
    jsonify,
    render_template,
    send_from_directory,
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from itsdangerous import URLSafeTimedSerializer, BadSignature
from PIL import Image, ImageOps
from contextlib import closing

ROOT = Path(__file__).parent.resolve()
DATA = Path(os.getenv("CIVIC_DATA", ROOT / "instance")).resolve()
DATA.mkdir(exist_ok=True, parents=True)
app = Flask(__name__)
app.json.sort_keys = False
app.config.update(
    SECRET_KEY=os.getenv("CIVIC_SECRET") or secrets.token_hex(32),
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    MAX_CONTENT_LENGTH=6 * 1024**2,
)
tokens = URLSafeTimedSerializer(app.secret_key, salt="verify")
from config import (
    DEPTS,
    STAFF_GROUPS,
    staff_name,
    DISTRICTS,
    DISTRICT_LAT,
    HOURS,
    RADIUS_M,
    REPORT_RADIUS_M,
    MAX_REPORTS,
    MAX_JOBS,
    REOPEN_LIMIT,
    CONFIRM_DAYS,
    WARN_FRACTION,
)

DAY = 86400


def now():
    return int(time.time())


import threading

writer = threading.Lock()
attempts = {}


def connect():
    db = sqlite3.connect(DATA / "city.db", timeout=15)
    db.row_factory = sqlite3.Row
    db.create_function("inside_jordan", 2, in_jordan, deterministic=True)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=NORMAL")
    return db


def init():
    with closing(connect()) as db, db:
        db.executescript((ROOT / "schema.sql").read_text())
        for i, dept in enumerate(DEPTS.values()):
            for n in range(5):
                crew = i * 5 + n + 1
                db.execute("insert or ignore into crews values (?,?)", (crew, dept))
                db.execute(
                    "insert or ignore into users(subject,role,crew,verified) values (?,'Crew',?,1)",
                    (f"crew{crew}", crew),
                )
        for role in ["Dispatcher", "Supervisor", "Admin"]:
            db.execute(
                "insert or ignore into users(subject,role,verified) values (?,?,1)",
                (role.lower(), role),
            )


def sql(query, *args):
    return g.db.execute(query, args)


def one(query, *args):
    return sql(query, *args).fetchone()


def rows(query, *args):
    return list(map(dict, sql(query, *args)))


def require(ok, msg="Forbidden", code=403):
    if not ok:
        abort(code, msg)


def valid(ok):
    require(ok, "Invalid input", 400)


def field(k, size=1000):
    v = request.form.get(k, "").strip()
    valid(0 < len(v) <= size)
    return v


def role(*roles):
    require(g.user and g.user["role"] in roles)


def login(uid):
    session.clear()
    session.permanent = True
    session["uid"] = uid
    sql("update users set last_seen=? where id=?", now(), uid)


@app.before_request
def begin():
    if request.endpoint == "static":
        return
    if request.method == "POST" and request.endpoint != "issue":
        require(
            session.get("csrf")
            and secrets.compare_digest(
                (
                    request.form.get("csrf", "")
                    if request.endpoint == "select_account"
                    else request.headers.get("X-CSRF-Token", "")
                ).encode(),
                session["csrf"].encode(),
            )
        )
    if request.method == "POST":
        writer.acquire()
        g.writer = True
    g.db = connect()
    if request.method == "POST":
        sql("BEGIN IMMEDIATE")
    g.user = one("select * from users where id=? and verified=1", session.get("uid"))


@app.after_request
def finish(response):
    if g.get("db") and response.status_code < 400:
        g.db.commit()
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
    )
    return response


@app.teardown_request
def cleanup(error):
    if g.get("db"):
        g.db.close()
    if g.get("writer"):
        writer.release()


@app.errorhandler(HTTPException)
def problem(e):
    return jsonify(error=e.description if e.code != 413 else "Invalid photo"), e.code


@app.get("/")
def home():
    session.setdefault("csrf", secrets.token_hex(24))
    return render_template("index.html", csrf=session["csrf"])


@app.post("/api/account/<action>")
def account(action):
    if action in ("login", "register"):
        key = request.remote_addr
        recent = [t for t in attempts.get(key, []) if t > now() - 60]
        require(len(recent) < 20, "Too many attempts", 429)
        attempts[key] = recent + [now()]
    if action == "logout":
        session.clear()
        return {}
    if action == "verify":
        try:
            uid = tokens.loads(field("token"), max_age=1800)
        except BadSignature:
            abort(400, "Invalid link")
        valid(
            sql("update users set verified=1 where id=? and verified=0", uid).rowcount
        )
        login(uid)
        return {}
    valid(action in ("register", "login"))
    email = field("email", 254).lower()
    password = request.form.get("password", "")
    valid(
        re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) and 8 <= len(password) <= 128
    )
    u = one("select * from users where email=?", email)
    if action == "register":
        require(not u or not u["verified"], "Already registered", 409)
        if u:
            sql("delete from users where id=?", u["id"])
        uid = sql(
            "insert into users(email,password,role,last_seen) values (?,?,'Resident',?)",
            email,
            generate_password_hash(password),
            now(),
        ).lastrowid
        link = (
            os.getenv("PUBLIC_URL", "https://localhost:5000")
            + "/#verify="
            + tokens.dumps(uid)
        )
        if os.getenv("SMTP_HOST"):
            import smtplib
            from email.message import EmailMessage

            msg = EmailMessage()
            msg["To"] = email
            msg["From"] = os.getenv("SMTP_USER", "")
            msg["Subject"] = "CivicFix verification"
            msg.set_content(link)
            import ssl

            try:
                with smtplib.SMTP_SSL(
                    os.environ["SMTP_HOST"],
                    465,
                    timeout=10,
                    context=ssl.create_default_context(),
                ) as mail:
                    mail.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
                    mail.send_message(msg)
            except (OSError, smtplib.SMTPException, KeyError):
                abort(503, "Email delivery unavailable")
        else:
            print("Local mailbox", email, link, flush=True)
        return {"delivery": "smtp" if os.getenv("SMTP_HOST") else "console"}
    require(
        u and check_password_hash(u["password"], password) and u["verified"],
        "Check credentials and verification",
    )
    login(u["id"])
    return {}


BORDER = json.loads((ROOT / "static" / "jordan.json").read_text())["border"]
# Index the boundary by latitude so the public map need not scan every edge.
BANDS = {}
for (y, x), (v, u) in zip(BORDER, BORDER[1:]):
    for band in range(int(min(y, v) * 100), int(max(y, v) * 100) + 1):
        BANDS.setdefault(band, []).append((y, x, v, u))


def in_jordan(lat, lon):
    if not (29 <= lat <= 34 and 34 <= lon <= 40):
        return False
    inside = False
    for y, x, v, u in BANDS.get(int(lat * 100), ()):
        if (y > lat) != (v > lat) and lon < x + (lat - y) * (u - x) / (v - y):
            inside = not inside
    return inside


def location():
    cat = field("category")
    try:
        lat, lon = float(field("lat")), float(field("lon"))
    except ValueError:
        abort(400, "Invalid input")
    valid(cat in DEPTS and -90 <= lat <= 90 and -180 <= lon <= 180)
    require(in_jordan(lat, lon), "Choose a location inside Jordan", 400)
    return cat, lat, lon


def verify_proximity(lat, lon):
    # One recent browser fix, used for this submission only. Never persist it.
    y, x, accuracy, stamp = (
        request.form.get(k, type=float)
        for k in ("deviceLat", "deviceLon", "accuracy", "fixTime")
    )
    require(all(v is not None and math.isfinite(v) for v in (y, x, accuracy, stamp))
            and -90 <= y <= 90 and -180 <= x <= 180
            and 0 < accuracy <= REPORT_RADIUS_M and -10 <= now() - stamp <= 60,
            "Fresh precise location required", 400)
    dy, dx = math.radians(y - lat), math.radians(x - lon)
    h = (math.sin(dy / 2) ** 2 + math.cos(math.radians(y))
         * math.cos(math.radians(lat)) * math.sin(dx / 2) ** 2)
    require(h <= math.sin((REPORT_RADIUS_M + 1e-7) / (2 * 6371000)) ** 2,
            "Report must be within 100 m of your location", 400)


def near(cat, lat, lon):
    result = []
    for r in sql(
        "select * from reports where category=? and status in (?,?,?) and lat between ? and ?",
        cat,
        *OPEN,
        lat - RADIUS_M / 110000,
        lat + RADIUS_M / 110000,
    ):
        a, b, d = map(math.radians, [lat, r["lat"], lon - r["lon"]])
        h = (
            math.sin((a - b) / 2) ** 2
            + math.cos(a) * math.cos(b) * math.sin(d / 2) ** 2
        )
        if (
            in_jordan(r["lat"], r["lon"])
            and h <= math.sin((RADIUS_M + 1e-7) / 2 / 6371000) ** 2
        ):
            result.append(r["id"])
    return result


def event(r, action, status, targets=None):
    rid = r["id"]
    sql("update reports set status=? where id=?", status, rid)
    audit_id = sql(
        "insert into audit(actor,report,event,due,previous,status,created) values(?,?,?,?,?,?,?)",
        (
            None
            if action in ("warning", "breach", "auto-close", "capacity")
            else g.get("user") and g.user["id"]
        ),
        rid,
        action,
        report(rid)["due"],
        r["status"] if action != "create" else None,
        status,
        now(),
    ).lastrowid
    if targets is None:
        targets = [
            x[0]
            for x in sql(
                "select owner from reports where id=? union select user from followers where report=?",
                rid,
                rid,
            )
        ]
    for uid in set(targets) - {None}:
        sql(
            "insert into notices(user,report,event,created) values(?,?,?,?)",
            uid,
            rid,
            action,
            now(),
        )
    return audit_id


@app.post("/api/reports/<int:rid>/message")
def crew_message(rid):
    role("Admin", "Supervisor")
    r = report(rid)
    valid(r["status"] in ("Assigned", "In progress") and r["crew"] is not None)
    require(request.form.get("crew", type=int) == r["crew"], "Crew changed", 409)
    message = field("message", 500)
    recipient = one("select id from users where role='Crew' and crew=?", r["crew"])
    valid(recipient)
    kind = "manual-warning" if now() > r["due"] else "reminder"
    audit_id = event(r, kind, r["status"], [])
    notice_id = sql(
        "insert into notices(user,report,event,created) values(?,?,?,?)",
        recipient["id"], rid, kind, now(),
    ).lastrowid
    sql("insert into crew_messages(audit_id,notice_id,crew,sender,message) values(?,?,?,?,?)",
        audit_id, notice_id, r["crew"], g.user["role"], message)
    return {"sent": True}


@app.post("/api/reports")
@app.post("/api/near")
def create():
    role("Resident")
    cat, lat, lon = location()
    if request.path == "/api/reports":
        verify_proximity(lat, lon)
        district = "North" if lat >= DISTRICT_LAT else "South"
        require(field("district") == district, "District does not match location", 400)
    matches = near(cat, lat, lon)
    if request.path.endswith("near"):
        return dict(matches=matches)
    if matches and request.form.get("continue") != "yes":
        return dict(matches=matches), 409
    uid = g.user["id"]
    require(
        one(
            "select count(*) from reports where owner=? and created>?", uid, now() - DAY
        )[0]
        < MAX_REPORTS,
        "Daily limit",
        429,
    )
    rid = sql(
        "insert into reports(owner,category,district,lat,lon,description,created) values(?,?,?,?,?,?,?)",
        uid,
        cat,
        district,
        lat,
        lon,
        field("description"),
        now(),
    ).lastrowid
    if request.files.get("original"):
        sql("update reports set original=? where id=?", photo("original"), rid)
    event(report(rid), "create", "Submitted")
    return dict(id=rid), 201


def report(rid):
    r = one("select * from reports where id=?", rid)
    require(r, "Unknown report", 404)
    return r


def photo(key="photo"):
    f = request.files.get(key)
    require(f, "Invalid photo", 400)
    require(len(f.stream.read(5242881)) <= 5242880, "Invalid photo", 400)
    f.stream.seek(0)
    name = secrets.token_hex(16) + ".jpg"
    try:
        with Image.open(f.stream, formats=["JPEG", "PNG"]) as im:
            if im.width * im.height > 16000000:
                raise ValueError()
            clean = ImageOps.exif_transpose(im).convert("RGB")
            clean.thumbnail((1800, 1800))
            clean.info.clear()
            clean.save(DATA / name, "JPEG")
    except (OSError, ValueError, Image.DecompressionBombError):
        abort(400, "Invalid photo")
    return name


def supervisors():
    return [x[0] for x in sql("select id from users where role='Supervisor'")]


@app.post("/api/reports/<int:rid>/<action>")
def change(rid, action):
    role("Resident", "Dispatcher", "Crew")
    r = report(rid)
    state = r["status"]
    uid = g.user["id"]
    if action == "follow":
        role("Resident")
        valid(state in OPEN and r["owner"] != uid)
        require(
            sql("insert or ignore into followers values(?,?)", rid, uid).rowcount,
            "Already following",
            409,
        )
        event(r, action, state, [])
        return {}
    if action == "reassign":
        role("Dispatcher")
        valid(state == "In progress" and r["crew"] is None and r["reopens"] > 0)
        crew = request.form.get("crew", type=int)
        valid(
            one(
                "select 1 from crews where id=? and department=?",
                crew,
                DEPTS[r["category"]],
            )
        )
        capacity(crew)
        sql("update reports set crew=? where id=?", crew, rid)
        sql("delete from task_acceptance where report=?", rid)
        event(r, action, "Assigned")
        check_sla(report(rid), now())
        return {}
    if action in ("assign", "reject", "merge"):
        role("Dispatcher")
        valid(state == "Submitted")
        if action == "reject":
            sql("update reports set reason=? where id=?", field("reason"), rid)
            state = "Rejected"
        elif action == "merge":
            master = report(request.form.get("master", type=int))["id"]
            valid(master != rid and master in near(r["category"], r["lat"], r["lon"]))
            sql(
                "insert or ignore into followers select ?,user from followers where report=?",
                master,
                rid,
            )
            if r["owner"] is not None:
                sql("insert or ignore into followers values(?,?)", master, r["owner"])
            sql(
                "delete from followers where report=? and user=(select owner from reports where id=?)",
                master,
                master,
            )
            sql("update reports set master=? where master=?", master, rid)
            sql("update reports set master=? where id=?", master, rid)
            state = "Merged"
        else:
            priority = field("priority")
            crew = request.form.get("crew", type=int)
            valid(
                priority in HOURS
                and one(
                    "select 1 from crews where id=? and department=?",
                    crew,
                    DEPTS[r["category"]],
                )
            )
            capacity(crew)
            t = now()
            sql(
                "update reports set crew=?,priority=?,triaged=?,due=? where id=?",
                crew,
                priority,
                t,
                t + 3600 * HOURS[priority],
                rid,
            )
            state = "Assigned"
    elif action in ("accept", "start", "resolve"):
        role("Crew")
        require(g.user["crew"] == r["crew"])
        if action == "accept":
            valid(state == "Assigned")
            require(sql("insert or ignore into task_acceptance values(?,?,?)",
                        rid, r["crew"], now()).rowcount, "Already accepted", 409)
            event(r, action, state, [])
            return {}
        if action == "start":
            valid(state == "Assigned")
            require(one("select 1 from task_acceptance where report=? and crew=?",
                        rid, r["crew"]), "Accept task first", 409)
            state = "In progress"
        else:
            valid(state == "In progress")
            note = field("note")
            proof_name = photo()
            finished = now()
            check_sla(r, finished)
            sql(
                "update reports set note=?,photo=?,resolved=? where id=?",
                note,
                proof_name,
                finished,
                rid,
            )
            state = "Resolved"
    else:
        role("Resident")
        require(uid == r["owner"])
        valid(
            action in ("confirm", "reopen")
            and state == "Resolved"
            and now() < r["resolved"] + CONFIRM_DAYS * DAY
        )
        if action == "confirm":
            state = "Closed"
            sql("update reports set closed=? where id=?", now(), rid)
        elif r["reopens"] == REOPEN_LIMIT:
            require(not r["disputed"], "Already disputed", 409)
            sql("update reports set disputed=? where id=?", now(), rid)
            event(r, "dispute", state, supervisors())
            return dict(dispute=True)
        else:
            # Never restart the SLA or give a full crew a ninth job.
            state = "In progress"
            full = active(r["crew"]) >= MAX_JOBS
            sql(
                """update reports set status='In progress',reopens=reopens+1,
                    resolved=null,note=null,photo=null,crew=? where id=?""",
                None if full else r["crew"],
                rid,
            )
            if full:
                event(
                    r,
                    "capacity",
                    state,
                    [x[0] for x in sql("select id from users where role='Dispatcher'")],
                )
            check_sla(report(rid), now())
    event(r, action, state)
    return {}


def active(crew):
    return one(
        "select count(*) from reports where crew=? and status in ('Assigned','In progress')",
        crew,
    )[0]


def capacity(crew):
    require(active(crew) < MAX_JOBS, "Crew full", 409)


def tick():
    with app.app_context(), closing(connect()) as db, db:
        g.db = db
        sql("BEGIN IMMEDIATE")
        t = now()
        for r in rows(
            "select * from reports where status in ('Assigned','In progress','Resolved')"
        ):
            rid = r["id"]
            if r["status"] == "Resolved":
                if t >= r["resolved"] + CONFIRM_DAYS * DAY:
                    sql("update reports set closed=? where id=?", t, rid)
                    event(r, "auto-close", "Closed")
                continue
            check_sla(r, t)


def check_sla(r, t):
    """Run at each tick and before resolution, in the same write transaction."""
    rid = r["id"]
    if (
        r["crew"] is not None
        and not r["warned"]
        and (t - r["triaged"]) >= (r["due"] - r["triaged"]) * WARN_FRACTION
    ):
        sql("update reports set warned=? where id=?", t, rid)
        event(
            r,
            "warning",
            r["status"],
            [x[0] for x in sql("select id from users where crew=?", r["crew"])],
        )
    if not r["escalated"] and t > r["due"]:
        sql("update reports set escalated=? where id=?", t, rid)
        event(r, "breach", r["status"], supervisors())


@app.get("/api/map")
def public():
    return rows(
        """select id,category,status,round(lat,3) lat,round(lon,3) lon,
 (select count(*) from followers where report=reports.id) followers
 from reports where status in (?,?,?) and inside_jordan(lat,lon)""",
        *OPEN,
    )


@app.get("/api/me")
def me():
    u = g.user
    data = dict(depts=DEPTS, districts=DISTRICTS, districtLat=DISTRICT_LAT, reportRadius=REPORT_RADIUS_M, staffGroups=STAFF_GROUPS)
    if not u:
        return data
    uid = u["id"]
    kind = u["role"]
    data.update(
        role=kind,
        name=u["email"] or u["subject"],
        notices=rows(
            "select n.report,n.event,n.created,m.message,m.sender,m.crew,case when n.event='reject' and n.user=r.owner then r.reason end as reason from notices n left join crew_messages m on m.notice_id=n.id join reports r on r.id=n.report where n.user=? order by n.id desc limit 100",
            uid,
        ),
    )
    if kind != "Resident":
        group = (
            one("select department from crews where id=?", u["crew"])[0]
            if kind == "Crew"
            else kind
        )
        data["staffName"] = staff_name(group, u["crew"])
    if kind == "Resident":
        data.update(
            reports=rows("select * from reports where owner=? order by id desc", uid),
            following=[
                x[0] for x in sql("select report from followers where user=?", uid)
            ],
        )
    elif kind == "Crew":
        data.update(
            reports=rows(
                "select r.*,t.accepted from reports r left join task_acceptance t on t.report=r.id and t.crew=r.crew where r.crew=? and r.status in ('Assigned','In progress') order by r.due",
                u["crew"],
            )
        )
    elif kind == "Dispatcher":
        data.update(
            reports=rows(
                "select * from reports where status='Submitted' or (status='In progress' and crew is null) order by id"
            ),
            crews=rows("select * from crews"),
        )
        for r in data["reports"]:
            r["matches"] = [
                i for i in near(r["category"], r["lat"], r["lon"]) if i != r["id"]
            ]
    elif kind == "Admin":
        data.update(audit=rows("select a.*,m.message,m.sender,m.crew from audit a left join crew_messages m on m.audit_id=a.id order by a.id desc"))
    for r in data.get("reports", []):
        r.pop("owner")
        r["original"] = bool(r["original"])
        r["photo"] = bool(r["photo"])
    return data


@app.get("/api/original/<int:rid>")
def original(rid):
    role("Resident", "Crew", "Dispatcher")
    r = report(rid)
    require(
        r["original"]
        and (
            g.user["role"] == "Dispatcher"
            or r["owner"] == g.user["id"]
            or (g.user["crew"] and g.user["crew"] == r["crew"])
        )
    )
    return send_from_directory(DATA, r["original"])


@app.get("/api/photo/<int:rid>")
def proof(rid):
    role("Resident")
    r = report(rid)
    require(r["owner"] == g.user["id"] and r["photo"])
    return send_from_directory(DATA, r["photo"])


def date(s):
    try:
        day = datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return (day - datetime(1970, 1, 1, tzinfo=timezone.utc)).days * DAY
    except ValueError:
        abort(400, "Invalid input")


@app.get("/api/dashboard")
def dashboard():
    role("Supervisor", "Admin")
    dept = request.args.get("department")
    a = date(request.args.get("from", ""))
    b = date(request.args.get("to", "")) + DAY
    district = request.args.get("district", "")
    valid(a < b and dept in DEPTS.values() and (not district or district in DISTRICTS))
    categories = [c for c, d in DEPTS.items() if d == dept]
    placeholders = ",".join("?" for _ in categories)
    cutoff = now()
    filters = f"""category in ({placeholders}) and triaged>=? and triaged<?
                  and (?='' or district=?)"""
    args = (*categories, a, b, district, district)
    stats = dict(
        one(
            f"""select count(resolved) resolved,
 round(100.0*count(case when resolved<=due then 1 end)/max(count(resolved),1),1) ontime,
 count(case when status in ('Assigned','In progress') and due<? then 1 end) overdue
 from reports where {filters}""",
            cutoff, *args,
        )
    )
    tasks = rows(
        f"""select r.id,r.category,r.district,r.crew,r.status,r.due,t.accepted,
                   r.due < ? as overdue
            from reports r left join task_acceptance t on t.report=r.id and t.crew=r.crew
            where {filters} and r.status in ('Assigned','In progress')
            order by r.due,r.id""", cutoff, *args,
    )
    waiting = [r for r in tasks if r["status"] == "Assigned"]
    return dict(stats, pending=len(waiting),
                unaccepted=sum(r["accepted"] is None for r in waiting), tasks=tasks)


@app.get("/api/month.csv")
def export():
    a = date(request.args.get("month", "") + "-01")
    from calendar import monthrange

    start = datetime.strptime(request.args["month"] + "-01", "%Y-%m-%d")
    b = a + monthrange(start.year, start.month)[1] * DAY
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Category", "District", "Priority", "Closed UTC", "On time"])
    w.writerows(
        sql(
            """select category,district,priority,date(closed,'unixepoch'),resolved<=due from reports
 where status='Closed' and closed>=? and closed<? order by closed""",
            a,
            b,
        )
    )
    return app.response_class(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=closed.csv"},
    )


OPEN = ("Submitted", "Assigned", "In progress")
