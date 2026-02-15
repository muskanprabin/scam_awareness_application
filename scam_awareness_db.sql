-- First, create database if it doesn't exist
CREATE DATABASE IF NOT EXISTS scam_awareness_db;
USE scam_awareness_db;

-- 1. Create users table FIRST
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) DEFAULT 'user',
    phone VARCHAR(20) NULL,
    address VARCHAR(500) CHARACTER SET utf8mb4 NULL,
    is_active TINYINT(1) DEFAULT 1,
    email_verified TINYINT(1) DEFAULT 0,
    verification_token VARCHAR(100) NULL,
    last_login DATETIME NULL,
    failed_login_attempts INT DEFAULT 0,
    account_locked_until DATETIME NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_role CHECK (role IN ('admin', 'user', 'moderator'))
);

-- 2. Create scam_categories table (REQUIRED for Dropdown)
CREATE TABLE IF NOT EXISTS scam_categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    is_active TINYINT(1) DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Populate scam_categories if empty
INSERT IGNORE INTO scam_categories (category_id, name) VALUES 
(1, 'Phishing & OTP Theft'), 
(2, 'Online Shopping Scam'), 
(3, 'Job Offer Fraud'), 
(4, 'Social Media Impersonation'), 
(5, 'Investment/Crypto Scam'), 
(6, 'Lottery/Prize Scam'), 
(7, 'Rental/Accommodation Fraud'), 
(8, 'Bank/Financial Fraud'),
(9, 'Other');

-- 3. Create scam_reports table
CREATE TABLE IF NOT EXISTS scam_reports (
    report_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL, -- Allow NULL for anonymous reports
    title VARCHAR(150) NOT NULL,
    description TEXT NOT NULL,
    scam_type VARCHAR(100),
    location VARCHAR(255),
    amount_lost DECIMAL(15, 2),
    contact_number VARCHAR(50),
    scammer_details TEXT,
    evidence TEXT,
    priority VARCHAR(20) DEFAULT 'medium',
    status VARCHAR(20) DEFAULT 'pending',
    latitude DECIMAL(10, 8) NULL,
    longitude DECIMAL(11, 8) NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- 4. Create other tables if needed (user_activity_logs, admin_actions, etc. inferred from app.py)
CREATE TABLE IF NOT EXISTS user_activity_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    activity_type VARCHAR(50),
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS admin_actions (
    action_id INT AUTO_INCREMENT PRIMARY KEY,
    admin_id INT,
    action_type VARCHAR(50),
    target_type VARCHAR(50),
    target_id INT,
    details TEXT,
    ip_address VARCHAR(45),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (admin_id) REFERENCES users(user_id)
);

-- Views for stats (Optional, but convenient for app.py queries)
CREATE OR REPLACE VIEW user_reports_summary AS
SELECT 
    user_id,
    COUNT(*) as total_reports,
    SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending_reports,
    SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved_reports,
    SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected_reports
FROM scam_reports
GROUP BY user_id;

-- Indexes
CREATE INDEX idx_email ON users(email);
CREATE INDEX idx_role ON users(role);
CREATE INDEX idx_status ON users(is_active, email_verified);

-- User insertions (Use IGNORE or specific checks to avoid duplicates on re-run)
-- Admin
INSERT IGNORE INTO users (full_name, email, password_hash, role)
VALUES (
  'Admin User',
  'admin@app.com',
  'scrypt:32768:8:1$2OisIFv25i8qTDXz$77eaf89da1b1fe585ca07c45cd71db9cd3385682c2c985bfafec877bd7f65c379fd9c8310f2854151a7c30949622600d625d52172f509c4cbb7b32bc2d785bd4',
  'admin'
);

-- Regular User
INSERT IGNORE INTO users (full_name, email, password_hash, role)
VALUES (
  'Regular User',
  'user@example.com',
  'hashed_password_here',
  'user'
);

select*from users;

