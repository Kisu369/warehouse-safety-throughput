-- 00_schema.sql : star-ish schema for warehouse shift operations (SQLite dialect)
DROP TABLE IF EXISTS sites;
CREATE TABLE sites (
    site_id     TEXT PRIMARY KEY,
    site_name   TEXT NOT NULL,
    "group"     TEXT NOT NULL CHECK ("group" IN ('ergonomic','control','micro_breaks','forklift_zoning')),
    headcount   INTEGER NOT NULL
);

DROP TABLE IF EXISTS interventions;
CREATE TABLE interventions (
    site_id      TEXT PRIMARY KEY REFERENCES sites(site_id),
    intervention TEXT NOT NULL,
    start_date   DATE NOT NULL,
    capex_inr    REAL NOT NULL,
    description  TEXT
);

DROP TABLE IF EXISTS workers;
CREATE TABLE workers (
    worker_id       TEXT PRIMARY KEY,
    site_id         TEXT NOT NULL REFERENCES sites(site_id),
    tenure_months   INTEGER,
    hourly_wage_inr REAL NOT NULL
);

DROP TABLE IF EXISTS shifts;
CREATE TABLE shifts (
    shift_id           INTEGER PRIMARY KEY,
    site_id            TEXT NOT NULL REFERENCES sites(site_id),
    worker_id          TEXT NOT NULL REFERENCES workers(worker_id),
    shift_date         DATE NOT NULL,
    paid_hours         REAL NOT NULL,
    overtime_hours     REAL NOT NULL,
    avg_cycle_sec      REAL NOT NULL,   -- seconds per order line while actively picking
    order_lines_picked INTEGER NOT NULL,
    pick_errors        INTEGER NOT NULL
);
CREATE INDEX ix_shifts_site_date ON shifts(site_id, shift_date);

DROP TABLE IF EXISTS downtime_events;
CREATE TABLE downtime_events (
    event_id INTEGER PRIMARY KEY,
    shift_id INTEGER NOT NULL REFERENCES shifts(shift_id),
    category TEXT NOT NULL,             -- fatigue_recovery | injury_first_aid | equipment | congestion | planned_break
    minutes  INTEGER NOT NULL
);
CREATE INDEX ix_dt_shift ON downtime_events(shift_id);

DROP TABLE IF EXISTS incidents;
CREATE TABLE incidents (
    incident_id     INTEGER PRIMARY KEY,
    site_id         TEXT NOT NULL REFERENCES sites(site_id),
    worker_id       TEXT NOT NULL REFERENCES workers(worker_id),
    incident_date   DATE NOT NULL,
    incident_type   TEXT NOT NULL,
    severity        TEXT NOT NULL,      -- first_aid | recordable | lost_time
    lost_days       INTEGER NOT NULL,
    direct_cost_inr REAL NOT NULL
);
