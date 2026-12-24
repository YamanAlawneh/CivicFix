PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS crews(id INTEGER PRIMARY KEY, department TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,email TEXT UNIQUE, password TEXT, verified INTEGER DEFAULT 0, subject TEXT UNIQUE, role TEXT CHECK(role IN ('Resident','Dispatcher','Crew','Supervisor','Admin')),crew INTEGER REFERENCES crews,last_seen INTEGER);
CREATE TABLE IF NOT EXISTS reports(
 id INTEGER PRIMARY KEY AUTOINCREMENT,owner INTEGER REFERENCES users ON DELETE SET NULL,
 category TEXT, district TEXT, lat REAL, lon REAL, original TEXT,description TEXT, created INTEGER,
 status TEXT DEFAULT 'Submitted' CHECK(status IN ('Submitted','Assigned','In progress','Resolved','Closed','Merged','Rejected')),
 priority TEXT,crew INTEGER REFERENCES crews, triaged INTEGER,due INTEGER,resolved INTEGER,closed INTEGER,
 note TEXT,photo TEXT,reason TEXT,master INTEGER REFERENCES reports,
 warned INTEGER,escalated INTEGER,reopens INTEGER DEFAULT 0 CHECK(reopens BETWEEN 0 AND 2), disputed INTEGER,
 CHECK(status!='Resolved' OR (length(trim(coalesce(note,'')))>0 AND photo IS NOT NULL)));
CREATE INDEX IF NOT EXISTS resident ON reports(owner,created);
CREATE INDEX IF NOT EXISTS jobs ON reports(status,crew);
CREATE TABLE IF NOT EXISTS followers(report INTEGER REFERENCES reports,user INTEGER REFERENCES users ON DELETE CASCADE,PRIMARY KEY(report,user));
CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY,user INTEGER REFERENCES users ON DELETE CASCADE,report INTEGER REFERENCES reports,event TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor INTEGER REFERENCES users ON DELETE SET NULL,report INTEGER REFERENCES reports,event TEXT,due INTEGER,previous TEXT,status TEXT,created INTEGER);
CREATE INDEX IF NOT EXISTS nearby ON reports(category,status,lat);

CREATE TABLE IF NOT EXISTS task_acceptance(
 report INTEGER PRIMARY KEY REFERENCES reports ON DELETE CASCADE,
 crew INTEGER NOT NULL REFERENCES crews, accepted INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS crew_messages(
 audit_id INTEGER PRIMARY KEY REFERENCES audit ON DELETE CASCADE,
 notice_id INTEGER UNIQUE NOT NULL REFERENCES notices ON DELETE CASCADE,
 crew INTEGER NOT NULL REFERENCES crews, sender TEXT NOT NULL, message TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS dispatch_events ON audit(report,event)
 WHERE event IN ('dispatch-warning','dispatch-overdue');
