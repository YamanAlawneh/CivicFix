"""Single local WSGI burst. No network, TLS, rendering or production data."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
from contextlib import closing
import app as a


def run():
    with TemporaryDirectory() as folder:
        a.DATA = Path(folder)
        a.init()
        with closing(a.connect()) as db, db:
            db.executemany(
                "insert into users(email,role,verified) values (?,'Resident',1)",
                [(f"user{i}@example.invalid",) for i in range(3000)],
            )
            db.executemany(
                """insert into reports(owner,category,district,lat,lon,description,created,crew,triaged,due,resolved,closed,status,note,photo)
   values (?,'Pothole','North',32,35,'example',?,?,?, ?,?,?,'Closed','fixture',null)""",
                [
                    (
                        24 + i % 3000,
                        a.now() - 200000,
                        1 + i % 5,
                        a.now() - 180000,
                        a.now() - 93600,
                        a.now() - 100000,
                        a.now() - 90000,
                    )
                    for i in range(5000)
                ],
            )
        gate = Barrier(300, timeout=60)

        def call(i):
            c = a.app.test_client()
            with c.session_transaction() as s:
                s.update(uid=22 if i % 2 else 24 + i, csrf="load")
            gate.wait()
            start = perf_counter()
            if i % 2:
                r = c.get(
                    "/api/dashboard?department=Roads&from=2025-01-01&to=2035-01-01"
                )
            else:
                r = c.post(
                    "/api/reports",
                    data=dict(
                        category="Pothole",
                        lat=31.8 + i / 1000,
                        lon=35.9,
                        deviceLat=31.8 + i / 1000, deviceLon=35.9,
                        accuracy=5, fixTime=a.now(),
                        district="North",
                        description="load",
                    ),
                    headers={"X-CSRF-Token": "load"},
                )
            return perf_counter() - start, r.status_code

        with ThreadPoolExecutor(300) as pool:
            results = list(pool.map(call, range(300)))
        print(
            "300 concurrent Flask clients / 3000 residents / 20 crews / 5000 initial reports"
        )
        for name, group in [
            ("POST reports", results[::2]),
            ("GET dashboard", results[1::2]),
            ("Total", results),
        ]:
            print(
                name,
                len(group),
                "p95",
                round(sorted(group)[int(0.95 * len(group) + 0.999) - 1][0], 3),
                "s, errors",
                sum(c >= 400 for t, c in group),
                "under 2s",
                round(100 * sum(t < 2 and c < 400 for t, c in group) / len(group), 2),
                "%",
            )


if __name__ == "__main__":
    run()
