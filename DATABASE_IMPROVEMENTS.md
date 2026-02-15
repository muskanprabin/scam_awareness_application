# Database Structure Review & Improvement Suggestions

## Current Database Tables Analysis

### ✅ Well-Designed Tables
1. **users** - Core user table with proper authentication fields
2. **scam_reports** - Main reporting table with comprehensive fields
3. **user_reports_summary** - Efficient summary table for quick stats
4. **user_activity_logs** - Good audit trail
5. **scam_categories** - Proper categorization system
6. **report_verification_logs** - Good for tracking admin actions

### 🔧 Suggested Improvements

#### 1. **scam_reports Table**
**Current Issues:**
- Missing relationship to `scam_categories` (category_id exists but may not be properly linked)
- No soft delete mechanism
- Missing tags/keywords for better searchability

**Suggested Additions:**
```sql
-- Add tags for better searchability
ALTER TABLE scam_reports 
ADD tags NVARCHAR(500) NULL,  -- Comma-separated tags
ADD is_deleted BIT DEFAULT 0,  -- Soft delete
ADD deleted_at DATETIME NULL,
ADD search_vector NVARCHAR(MAX) NULL;  -- For full-text search

-- Add index for tags
CREATE INDEX idx_report_tags ON scam_reports(tags);
CREATE INDEX idx_report_deleted ON scam_reports(is_deleted);
```

#### 2. **users Table**
**Current Issues:**
- Missing profile picture URL
- No notification preferences
- Missing two-factor authentication fields

**Suggested Additions:**
```sql
ALTER TABLE users 
ADD profile_picture_url NVARCHAR(500) NULL,
ADD notification_email BIT DEFAULT 1,
ADD notification_sms BIT DEFAULT 0,
ADD two_factor_enabled BIT DEFAULT 0,
ADD two_factor_secret VARCHAR(100) NULL,
ADD preferred_language VARCHAR(10) DEFAULT 'en',
ADD timezone VARCHAR(50) DEFAULT 'Asia/Kathmandu';
```

#### 3. **New Table: scam_report_attachments**
**Purpose:** Store evidence files (images, documents) separately
```sql
CREATE TABLE scam_report_attachments (
    attachment_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    file_name NVARCHAR(255) NOT NULL,
    file_path NVARCHAR(500) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_size INT NOT NULL,
    uploaded_by INT NOT NULL,
    created_at DATETIME DEFAULT GETDATE(),
    CONSTRAINT fk_attachment_report FOREIGN KEY (report_id) 
        REFERENCES scam_reports(report_id) ON DELETE CASCADE,
    CONSTRAINT fk_attachment_user FOREIGN KEY (uploaded_by) 
        REFERENCES users(user_id)
);

CREATE INDEX idx_attachment_report ON scam_report_attachments(report_id);
```

#### 4. **New Table: scam_report_comments**
**Purpose:** Allow admins and users to add comments/updates to reports
```sql
CREATE TABLE scam_report_comments (
    comment_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    user_id INT NOT NULL,
    comment_text NVARCHAR(MAX) NOT NULL,
    is_internal BIT DEFAULT 0,  -- Internal admin notes vs public comments
    created_at DATETIME DEFAULT GETDATE(),
    updated_at DATETIME NULL,
    CONSTRAINT fk_comment_report FOREIGN KEY (report_id) 
        REFERENCES scam_reports(report_id) ON DELETE CASCADE,
    CONSTRAINT fk_comment_user FOREIGN KEY (user_id) 
        REFERENCES users(user_id)
);

CREATE INDEX idx_comment_report ON scam_report_comments(report_id, created_at);
```

#### 5. **New Table: user_notifications**
**Purpose:** Store user notifications (report status updates, etc.)
```sql
CREATE TABLE user_notifications (
    notification_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL,
    notification_type VARCHAR(50) NOT NULL,
    title NVARCHAR(200) NOT NULL,
    message NVARCHAR(MAX) NOT NULL,
    related_report_id INT NULL,
    is_read BIT DEFAULT 0,
    created_at DATETIME DEFAULT GETDATE(),
    CONSTRAINT fk_notification_user FOREIGN KEY (user_id) 
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_notification_report FOREIGN KEY (related_report_id) 
        REFERENCES scam_reports(report_id) ON DELETE SET NULL
);

CREATE INDEX idx_notification_user ON user_notifications(user_id, is_read, created_at);
CREATE INDEX idx_notification_unread ON user_notifications(user_id, is_read) WHERE is_read = 0;
```

#### 6. **New Table: scam_patterns**
**Purpose:** Identify common scam patterns for better prevention
```sql
CREATE TABLE scam_patterns (
    pattern_id INT IDENTITY(1,1) PRIMARY KEY,
    pattern_name NVARCHAR(200) NOT NULL,
    description NVARCHAR(MAX) NULL,
    keywords NVARCHAR(500) NULL,
    common_locations NVARCHAR(500) NULL,
    frequency_score INT DEFAULT 0,
    severity_level VARCHAR(20) DEFAULT 'medium',
    is_active BIT DEFAULT 1,
    created_at DATETIME DEFAULT GETDATE(),
    updated_at DATETIME DEFAULT GETDATE()
);

CREATE INDEX idx_pattern_active ON scam_patterns(is_active, frequency_score);
```

#### 7. **Enhanced: report_analytics Table**
**Add more granular analytics:**
```sql
ALTER TABLE report_analytics 
ADD scam_type VARCHAR(50) NULL,
ADD age_group VARCHAR(20) NULL,
ADD gender VARCHAR(10) NULL,
ADD resolution_time_hours INT NULL,
ADD prevention_success_rate DECIMAL(5,2) NULL;
```

#### 8. **New Table: user_feedback**
**Purpose:** Collect user feedback on the platform
```sql
CREATE TABLE user_feedback (
    feedback_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NULL,  -- Allow anonymous feedback
    feedback_type VARCHAR(50) NOT NULL,  -- bug, feature, general
    subject NVARCHAR(200) NOT NULL,
    message NVARCHAR(MAX) NOT NULL,
    rating INT NULL,  -- 1-5 stars
    status VARCHAR(20) DEFAULT 'pending',
    admin_response NVARCHAR(MAX) NULL,
    created_at DATETIME DEFAULT GETDATE(),
    CONSTRAINT fk_feedback_user FOREIGN KEY (user_id) 
        REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE INDEX idx_feedback_status ON user_feedback(status, created_at);
```

## Database Performance Optimizations

### Indexes to Add:
```sql
-- Composite indexes for common queries
CREATE INDEX idx_reports_user_status ON scam_reports(user_id, status);
CREATE INDEX idx_reports_status_created ON scam_reports(status, created_at DESC);
CREATE INDEX idx_reports_type_location ON scam_reports(scam_type, location);
CREATE INDEX idx_users_role_active ON users(role, is_active);

-- Full-text search index (if SQL Server version supports it)
CREATE FULLTEXT INDEX ON scam_reports(title, description) 
KEY INDEX PK_scam_reports;
```

### Views for Common Queries:
```sql
-- View for dashboard statistics
CREATE VIEW vw_dashboard_stats AS
SELECT 
    (SELECT COUNT(*) FROM users WHERE is_active = 1) as total_active_users,
    (SELECT COUNT(*) FROM scam_reports WHERE status = 'pending') as pending_reports,
    (SELECT COUNT(*) FROM scam_reports WHERE status = 'approved') as approved_reports,
    (SELECT SUM(amount_lost) FROM scam_reports WHERE amount_lost IS NOT NULL) as total_amount_lost,
    (SELECT COUNT(DISTINCT location) FROM scam_reports WHERE location IS NOT NULL) as unique_locations;

-- View for user report summary
CREATE VIEW vw_user_report_summary AS
SELECT 
    u.user_id,
    u.full_name,
    u.email,
    COUNT(sr.report_id) as total_reports,
    SUM(CASE WHEN sr.status = 'pending' THEN 1 ELSE 0 END) as pending_reports,
    SUM(CASE WHEN sr.status = 'approved' THEN 1 ELSE 0 END) as approved_reports,
    SUM(CASE WHEN sr.status = 'rejected' THEN 1 ELSE 0 END) as rejected_reports,
    MAX(sr.created_at) as last_report_date
FROM users u
LEFT JOIN scam_reports sr ON u.user_id = sr.user_id
WHERE u.is_active = 1
GROUP BY u.user_id, u.full_name, u.email;
```

## Data Integrity Improvements

### Constraints to Add:
```sql
-- Ensure amount_lost is positive
ALTER TABLE scam_reports 
ADD CONSTRAINT chk_amount_positive CHECK (amount_lost IS NULL OR amount_lost >= 0);

-- Ensure priority is valid
ALTER TABLE scam_reports 
ADD CONSTRAINT chk_priority CHECK (priority IN ('low', 'medium', 'high', 'critical'));

-- Ensure email format (basic check)
ALTER TABLE users 
ADD CONSTRAINT chk_email_format CHECK (email LIKE '%@%.%');
```

## Security Enhancements

### Audit Trail:
```sql
-- Enhanced audit table
CREATE TABLE audit_logs (
    audit_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NULL,
    action_type VARCHAR(50) NOT NULL,
    table_name VARCHAR(100) NOT NULL,
    record_id INT NULL,
    old_values NVARCHAR(MAX) NULL,
    new_values NVARCHAR(MAX) NULL,
    ip_address VARCHAR(45) NULL,
    user_agent NVARCHAR(MAX) NULL,
    created_at DATETIME DEFAULT GETDATE()
);

CREATE INDEX idx_audit_user ON audit_logs(user_id, created_at);
CREATE INDEX idx_audit_table ON audit_logs(table_name, record_id);
```

## Recommendations Summary

### High Priority:
1. ✅ Add `scam_report_attachments` table for file storage
2. ✅ Add `user_notifications` table for better user engagement
3. ✅ Add proper indexes for performance
4. ✅ Add soft delete mechanism

### Medium Priority:
1. ✅ Add `scam_report_comments` for better communication
2. ✅ Enhance user table with notification preferences
3. ✅ Add audit logging table
4. ✅ Create useful database views

### Low Priority:
1. ✅ Add `scam_patterns` table for pattern recognition
2. ✅ Add `user_feedback` table
3. ✅ Add two-factor authentication fields

## Migration Script Template

```sql
-- Migration: Add new tables and enhancements
BEGIN TRANSACTION;

-- Add new columns
ALTER TABLE users ADD profile_picture_url NVARCHAR(500) NULL;
ALTER TABLE scam_reports ADD is_deleted BIT DEFAULT 0;

-- Create new tables
CREATE TABLE scam_report_attachments (...);
CREATE TABLE user_notifications (...);
CREATE TABLE scam_report_comments (...);

-- Add indexes
CREATE INDEX idx_reports_user_status ON scam_reports(user_id, status);

-- Update existing data
UPDATE scam_reports SET is_deleted = 0 WHERE is_deleted IS NULL;

COMMIT TRANSACTION;
```
