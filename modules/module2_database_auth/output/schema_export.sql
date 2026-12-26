-- VoxTel Multilingual Telecom Speech Assistant — MySQL 8.0 Schema
-- Run manually with: mysql -u root -p < modules/m01_database/schema.sql
-- Or automatically with: python modules/m01_database/init_db.py

CREATE DATABASE IF NOT EXISTS voxtel_telecom
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE voxtel_telecom;

CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    account_number VARCHAR(32) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    phone_number VARCHAR(24) NOT NULL UNIQUE,
    email VARCHAR(160) NOT NULL,
    preferred_language VARCHAR(12) NOT NULL DEFAULT 'en-IN',
    city VARCHAR(80) NOT NULL,
    segment VARCHAR(32) NOT NULL DEFAULT 'Postpaid',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS service_packages (
    package_id INT AUTO_INCREMENT PRIMARY KEY,
    package_code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(40) NOT NULL,
    monthly_price DECIMAL(10, 2) NOT NULL,
    currency VARCHAR(8) NOT NULL DEFAULT 'INR',
    data_gb DECIMAL(8, 2) NOT NULL,
    voice_minutes VARCHAR(32) NOT NULL,
    sms_count VARCHAR(32) NOT NULL,
    validity_days INT NOT NULL DEFAULT 30,
    roaming_included TINYINT(1) NOT NULL DEFAULT 0,
    description TEXT NOT NULL,
    features_json JSON NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customer_subscriptions (
    subscription_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    package_id INT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'active',
    start_date DATE NOT NULL,
    renewal_date DATE NOT NULL,
    data_used_gb DECIMAL(8, 2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_sub_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    CONSTRAINT fk_sub_package FOREIGN KEY (package_id) REFERENCES service_packages(package_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS bills (
    bill_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    bill_number VARCHAR(36) NOT NULL UNIQUE,
    billing_period VARCHAR(40) NOT NULL,
    amount_due DECIMAL(10, 2) NOT NULL,
    amount_paid DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    currency VARCHAR(8) NOT NULL DEFAULT 'INR',
    due_date DATE NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'unpaid',
    line_items_json JSON NOT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_bill_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS complaints (
    complaint_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_number VARCHAR(36) NOT NULL UNIQUE,
    customer_id INT NOT NULL,
    category VARCHAR(48) NOT NULL,
    subject VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    status VARCHAR(28) NOT NULL DEFAULT 'open',
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
    assigned_team VARCHAR(80) NOT NULL DEFAULT 'Tier-1 Support',
    resolution_note TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_comp_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS kb_documents (
    doc_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_key VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(180) NOT NULL,
    category VARCHAR(48) NOT NULL,
    language VARCHAR(12) NOT NULL DEFAULT 'en',
    content TEXT NOT NULL,
    tags_json JSON NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS conversation_sessions (
    session_id VARCHAR(64) PRIMARY KEY,
    customer_id INT NOT NULL,
    channel VARCHAR(24) NOT NULL DEFAULT 'web_voice',
    detected_language VARCHAR(12) NOT NULL DEFAULT 'en-IN',
    status VARCHAR(24) NOT NULL DEFAULT 'active',
    started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_sess_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS conversation_turns (
    turn_id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL,
    trace_id VARCHAR(64) NOT NULL,
    role VARCHAR(16) NOT NULL,
    raw_text TEXT NOT NULL,
    normalized_text TEXT NULL,
    detected_language VARCHAR(12) NOT NULL,
    language_confidence DECIMAL(5, 4) NOT NULL DEFAULT 0.0000,
    intent VARCHAR(48) NULL,
    intent_confidence DECIMAL(5, 4) NOT NULL DEFAULT 0.0000,
    rag_score DECIMAL(5, 4) NOT NULL DEFAULT 0.0000,
    rag_sources_json JSON NULL,
    response_text TEXT NULL,
    audio_file_path VARCHAR(255) NULL,
    handover_triggered TINYINT(1) NOT NULL DEFAULT 0,
    handover_score DECIMAL(5, 4) NOT NULL DEFAULT 0.0000,
    provider VARCHAR(48) NULL,
    latency_ms INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_turn_session (session_id),
    INDEX idx_turn_trace (trace_id),
    CONSTRAINT fk_turn_session FOREIGN KEY (session_id) REFERENCES conversation_sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS handover_tickets (
    handover_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_code VARCHAR(36) NOT NULL UNIQUE,
    session_id VARCHAR(64) NOT NULL,
    customer_id INT NOT NULL,
    reason VARCHAR(255) NOT NULL,
    escalation_score DECIMAL(5, 4) NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'high',
    queue_name VARCHAR(64) NOT NULL DEFAULT 'General Escalations',
    detected_language VARCHAR(12) NOT NULL DEFAULT 'en-IN',
    conversation_summary TEXT NOT NULL,
    transcript_json JSON NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    assigned_agent VARCHAR(100) NULL,
    agent_note TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME NULL,
    CONSTRAINT fk_ho_session FOREIGN KEY (session_id) REFERENCES conversation_sessions(session_id) ON DELETE CASCADE,
    CONSTRAINT fk_ho_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS module_outputs (
    output_id INT AUTO_INCREMENT PRIMARY KEY,
    module_name VARCHAR(64) NOT NULL,
    artifact_type VARCHAR(48) NOT NULL,
    artifact_path VARCHAR(255) NOT NULL,
    trace_id VARCHAR(64) NULL,
    summary_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_mod_name (module_name),
    INDEX idx_mod_trace (trace_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NULL,
    auth_provider VARCHAR(24) NOT NULL DEFAULT 'local',
    google_sub VARCHAR(128) NULL,
    avatar_url VARCHAR(500) NULL,
    preferred_language VARCHAR(16) NOT NULL DEFAULT 'en-IN',
    phone_number VARCHAR(24) NULL,
    role VARCHAR(24) NOT NULL DEFAULT 'user',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS auth_sessions (
    token VARCHAR(128) PRIMARY KEY,
    user_id INT NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_auth_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS emergency_alerts (
    alert_id INT AUTO_INCREMENT PRIMARY KEY,
    alert_code VARCHAR(32) NOT NULL UNIQUE,
    user_id INT NULL,
    reporter_name VARCHAR(120) NOT NULL,
    phone_number VARCHAR(24) NULL,
    category VARCHAR(32) NOT NULL,
    helpline_number VARCHAR(32) NOT NULL,
    language_code VARCHAR(16) NOT NULL DEFAULT 'en-IN',
    message TEXT NOT NULL,
    spoken_phrase TEXT NULL,
    latitude DECIMAL(10, 6) NULL,
    longitude DECIMAL(10, 6) NULL,
    location_text VARCHAR(120) NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'dispatched',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
