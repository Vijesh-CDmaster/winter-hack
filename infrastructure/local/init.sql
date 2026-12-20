CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS households (
    household_id TEXT PRIMARY KEY,
    service_area_id TEXT NOT NULL,
    feeder_id TEXT NOT NULL,
    location GEOMETRY(Point, 4326) NOT NULL,
    building_type TEXT NOT NULL,
    tau_hours DOUBLE PRECISION,
    indoor_temp_c DOUBLE PRECISION,
    heating_available BOOLEAN,
    power_available BOOLEAN,
    vulnerability_score DOUBLE PRECISION DEFAULT 0,
    is_synthetic BOOLEAN DEFAULT TRUE,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT,
    payload JSONB,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);
