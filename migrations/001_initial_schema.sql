CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    display_name VARCHAR(120),
    department VARCHAR(100),
    role VARCHAR(20) DEFAULT 'viewer',
    is_active BOOLEAN DEFAULT TRUE,
    is_ldap BOOLEAN DEFAULT FALSE,
    last_login TIMESTAMP,
    failed_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP,
    api_key VARCHAR(64),
    avatar_path VARCHAR(512),
    preferences JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tags (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    color VARCHAR(7) DEFAULT '#6B7280'
);

CREATE TABLE IF NOT EXISTS assets (
    id SERIAL PRIMARY KEY,
    asset_id VARCHAR(20) UNIQUE NOT NULL,
    hostname VARCHAR(255),
    ip_address VARCHAR(45),
    mac_address VARCHAR(17),
    os_type VARCHAR(50),
    os_version VARCHAR(100),
    asset_type VARCHAR(50),
    location VARCHAR(200),
    owner_id INTEGER REFERENCES users(id),
    status VARCHAR(20) DEFAULT 'active',
    risk_score FLOAT DEFAULT 0.0,
    last_scan TIMESTAMP,
    notes TEXT,
    metadata_blob BYTEA,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS asset_tags_association (
    asset_id INTEGER REFERENCES assets(id) ON DELETE CASCADE,
    tag_id INTEGER REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (asset_id, tag_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id SERIAL PRIMARY KEY,
    ticket_id VARCHAR(20) UNIQUE NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    severity VARCHAR(20) DEFAULT 'medium',
    status VARCHAR(20) DEFAULT 'open',
    category VARCHAR(50),
    asset_id_ref INTEGER REFERENCES assets(id),
    assigned_to INTEGER REFERENCES users(id),
    created_by INTEGER REFERENCES users(id),
    due_date TIMESTAMP,
    resolved_at TIMESTAMP,
    resolution_notes TEXT,
    attachments JSONB DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ticket_comments (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER REFERENCES tickets(id) ON DELETE CASCADE,
    author_id INTEGER REFERENCES users(id),
    content TEXT NOT NULL,
    is_internal BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT NOW(),
    user_id INTEGER REFERENCES users(id),
    action VARCHAR(50) NOT NULL,
    resource_type VARCHAR(50),
    resource_id VARCHAR(50),
    ip_address VARCHAR(45),
    user_agent VARCHAR(512),
    details JSONB,
    status VARCHAR(20) DEFAULT 'success'
);

CREATE INDEX idx_assets_asset_id ON assets(asset_id);
CREATE INDEX idx_assets_status ON assets(status);
CREATE INDEX idx_tickets_ticket_id ON tickets(ticket_id);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_severity ON tickets(severity);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp);
CREATE INDEX idx_audit_action ON audit_log(action);
CREATE INDEX idx_audit_user ON audit_log(user_id);

INSERT INTO users (username, email, password_hash, display_name, department, role, is_active) VALUES
('svc_meridian', 'svc_meridian@calloway-hughes.local', '$2b$10$rK8v2mNpQr1zL5xYb3WdXe.placeholder', 'Service Account', 'Platform', 'admin', TRUE),
('jthomas', 'jake.thomas@calloway-hughes.local', '$2b$10$8Ql3.vKmZnBxWcRtYuIoP.hashed_pw_here', 'Jake Thomas', 'Engineering', 'editor', TRUE),
('mwilliams', 'maria.williams@calloway-hughes.local', '$2b$10$9Xm4.wLnCyDzXdStZvJqQ.hashed_pw_here', 'Maria Williams', 'Security', 'editor', TRUE),
('apark', 'alex.park@calloway-hughes.local', '$2b$10$1Yn5.xMoDzEaYeSuAwKrR.hashed_pw_here', 'Alex Park', 'IT Operations', 'admin', TRUE),
('lchen', 'lisa.chen@calloway-hughes.local', '$2b$10$2Zo6.yNpEaFbZfTvBxLsS.hashed_pw_here', 'Lisa Chen', 'Compliance', 'viewer', TRUE),
('testuser', 'test@calloway-hughes.local', '$2b$10$wT7Q.mJkFgGcAgUwCyMtT.hashed_pw_here', 'Test User', 'Engineering', 'viewer', TRUE),
('dkim', 'david.kim@calloway-hughes.local', '$2b$10$3Ap7.zOpFbHcBgVxDzNuU.hashed_pw_here', 'David Kim', 'Engineering', 'editor', TRUE),
('rjohnson', 'rachel.johnson@calloway-hughes.local', '$2b$10$4Bq8.aPqGcIdChWyEaOvV.hashed_pw_here', 'Rachel Johnson', 'Marketing', 'viewer', TRUE);

INSERT INTO tags (name, color) VALUES
('production', '#EF4444'),
('staging', '#F59E0B'),
('development', '#10B981'),
('pci-scope', '#8B5CF6'),
('hipaa', '#EC4899'),
('dmz', '#F97316'),
('internal', '#6366F1');
