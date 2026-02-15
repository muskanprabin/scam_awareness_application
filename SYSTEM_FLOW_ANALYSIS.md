# System Flow Analysis & Navigation Review

## Authentication & Authorization Flow

### ✅ Current Implementation

#### 1. **Registration Flow**
```
User → /register → Form Submission → Database Insert → Redirect to /login
```
- ✅ Password hashing using Werkzeug
- ✅ Email uniqueness check
- ✅ Error handling for duplicate emails
- ⚠️ Missing: Email verification, password strength validation

#### 2. **Login Flow**
```
User → /login → Form Submission → Password Check → Session Creation → Role-based Redirect
```
- ✅ Secure password verification
- ✅ Session management
- ✅ Role-based routing (admin → admin_dashboard, user → user_dashboard)
- ⚠️ Missing: Failed login attempt tracking, account lockout, last_login update

#### 3. **Authorization Decorator**
```python
@login_required(role="admin")  # Role-specific access
@login_required()  # Any authenticated user
```
- ✅ Checks session for user_id
- ✅ Role-based access control
- ✅ Proper redirects for unauthorized access
- ✅ Flash messages for user feedback

### 🔧 Suggested Improvements

#### 1. **Enhanced Login Function**
```python
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if account is locked
        cursor.execute("""
            SELECT user_id, full_name, password_hash, role, 
                   account_locked_until, failed_login_attempts
            FROM users WHERE email=?
        """, (email,))
        user = cursor.fetchone()
        
        if user:
            if user[4] and user[4] > datetime.now():
                flash("Account temporarily locked. Please try again later.", "danger")
                conn.close()
                return render_template("login.html")
            
            if check_password_hash(user[2], password):
                # Successful login
                session["user_id"] = user[0]
                session["full_name"] = user[1]
                session["role"] = user[3]
                
                # Update last login and reset failed attempts
                cursor.execute("""
                    UPDATE users 
                    SET last_login = GETDATE(), 
                        failed_login_attempts = 0,
                        account_locked_until = NULL
                    WHERE user_id = ?
                """, (user[0],))
                conn.commit()
                
                flash("Login successful!", "success")
                
                if user[3] == "admin":
                    return redirect(url_for("admin_dashboard"))
                return redirect(url_for("user_dashboard"))
            else:
                # Failed login - increment attempts
                failed_attempts = (user[5] or 0) + 1
                lock_until = None
                
                if failed_attempts >= 5:
                    lock_until = datetime.now() + timedelta(minutes=30)
                    flash("Too many failed attempts. Account locked for 30 minutes.", "danger")
                
                cursor.execute("""
                    UPDATE users 
                    SET failed_login_attempts = ?,
                        account_locked_until = ?
                    WHERE user_id = ?
                """, (failed_attempts, lock_until, user[0]))
                conn.commit()
        
        flash("Invalid email or password", "danger")
        conn.close()
    
    return render_template("login.html")
```

#### 2. **Session Security Enhancement**
```python
from datetime import timedelta

app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['SESSION_COOKIE_SECURE'] = True  # HTTPS only
app.config['SESSION_COOKIE_HTTPONLY'] = True  # Prevent XSS
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # CSRF protection
```

## Navigation Flow

### ✅ Current Routes

#### Public Routes:
- `/` → Home page (index.html)
- `/register` → Registration
- `/login` → Login
- `/about` → About page

#### User Routes (Requires Authentication):
- `/user/dashboard` → User Dashboard (user_dashboard.html) ✅ NEW
- `/submit_report` → Submit new report
- `/report_history` → View all reports

#### Admin Routes (Requires Admin Role):
- `/admin/dashboard` → Admin Dashboard
- `/admin/users` → User Management
- `/admin/reports` → Report Management
- `/admin/report/approve/<id>` → Approve report
- `/admin/report/reject/<id>` → Reject report
- `/admin/report/view/<id>` → View report details (JSON API)

### Navigation Structure

#### User Dashboard Navigation:
```
Sidebar:
├── Dashboard (active)
├── Submit Report → /submit_report
├── Report History → /report_history
└── About → /about

Header Actions:
└── Report New Scam → /submit_report
```

#### Admin Dashboard Navigation:
```
Sidebar:
├── Dashboard
├── Reports → /admin/reports
├── Users → /admin/users
└── Logout → /logout
```

### ✅ Navigation Verification

1. **User Flow:**
   - ✅ Login → Redirects to user_dashboard
   - ✅ User dashboard → Can navigate to submit_report, report_history
   - ✅ Submit report → Redirects to report_history
   - ✅ Report history → Shows all user reports

2. **Admin Flow:**
   - ✅ Login → Redirects to admin_dashboard
   - ✅ Admin dashboard → Can navigate to admin_reports, admin_users
   - ✅ Admin reports → Can approve/reject reports
   - ✅ Admin users → Can view all users

3. **Authorization Checks:**
   - ✅ Regular users cannot access admin routes
   - ✅ Unauthenticated users redirected to login
   - ✅ Proper flash messages for access denied

## Frontend-Backend Data Flow

### ✅ Current Implementation

#### User Dashboard Data Flow:
```
Backend (app.py):
1. Query user info from users table
2. Query user stats from user_reports_summary
3. Query recent reports from scam_reports
4. Query recent activity from user_activity_logs
5. Pass all data to template

Frontend (user_dashboard.html):
1. Display user info in sidebar
2. Show stats cards
3. Display recent reports table
4. Show activity feed
```

#### Admin Dashboard Data Flow:
```
Backend (app.py):
1. Query all users
2. Query all reports with user info
3. Calculate statistics
4. Pass to template

Frontend (admin_dashboard.html):
1. Display statistics
2. Show user list with reports
3. Quick actions
```

### 🔧 Suggested Improvements

#### 1. **Add API Endpoints for AJAX**
```python
@app.route("/api/user/stats")
@login_required()
def api_user_stats():
    user_id = session["user_id"]
    # Return JSON stats for real-time updates
    return jsonify({
        "total_reports": ...,
        "pending_reports": ...,
        ...
    })

@app.route("/api/reports/recent")
@login_required()
def api_recent_reports():
    # Return JSON for recent reports
    return jsonify([...])
```

#### 2. **Add Real-time Updates**
```javascript
// Auto-refresh dashboard every 30 seconds
setInterval(() => {
    fetch('/api/user/stats')
        .then(response => response.json())
        .then(data => updateStatsCards(data));
}, 30000);
```

## Database-Backend Integration

### ✅ Current Implementation

#### Connection Management:
```python
conn = get_db_connection()
cursor = conn.cursor()
# ... queries ...
conn.close()
```
- ✅ Proper connection handling
- ✅ Using parameterized queries (SQL injection protection)
- ⚠️ Missing: Connection pooling, transaction management

### 🔧 Suggested Improvements

#### 1. **Add Connection Pooling**
```python
# In config.py
from flask import g
import pyodbc

def get_db_connection():
    if 'db' not in g:
        g.db = pyodbc.connect(...)
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()
```

#### 2. **Add Transaction Management**
```python
try:
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("INSERT INTO ...")
    cursor.execute("UPDATE ...")
    
    conn.commit()
except Exception as e:
    conn.rollback()
    flash("Error occurred", "danger")
finally:
    conn.close()
```

## Error Handling Flow

### ✅ Current Implementation
- ✅ Flash messages for user feedback
- ✅ Try-except blocks in critical operations
- ⚠️ Missing: Comprehensive error logging, error pages

### 🔧 Suggested Improvements

#### 1. **Add Error Logging**
```python
import logging

logging.basicConfig(
    filename='app.log',
    level=logging.ERROR,
    format='%(asctime)s %(levelname)s %(message)s'
)

@app.errorhandler(500)
def internal_error(error):
    logging.error(f"Internal error: {error}")
    return render_template('error.html', error=500), 500
```

#### 2. **Add Custom Error Pages**
- 404.html - Page not found
- 500.html - Server error
- 403.html - Access denied

## Security Flow

### ✅ Current Security Measures
1. ✅ Password hashing (Werkzeug)
2. ✅ Session management
3. ✅ Role-based access control
4. ✅ SQL injection protection (parameterized queries)

### 🔧 Security Enhancements Needed

#### 1. **CSRF Protection**
```python
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect(app)
```

#### 2. **Input Validation**
```python
from wtforms import Form, StringField, validators

class ReportForm(Form):
    title = StringField('Title', [validators.Length(min=5, max=150)])
    description = StringField('Description', [validators.Length(min=20)])
```

#### 3. **Rate Limiting**
```python
from flask_limiter import Limiter

limiter = Limiter(app, key_func=get_remote_address)

@app.route("/submit_report", methods=["POST"])
@limiter.limit("5 per hour")
def submit_report():
    ...
```

## Summary

### ✅ Working Well:
1. Authentication and authorization system
2. Role-based routing
3. Database queries and data flow
4. Navigation structure
5. User and admin dashboards

### 🔧 Needs Improvement:
1. Login security (failed attempts, account lockout)
2. Session security (timeout, secure cookies)
3. Error handling and logging
4. CSRF protection
5. Input validation
6. API endpoints for AJAX
7. Real-time updates

### 📋 Priority Actions:
1. **High:** Add failed login attempt tracking
2. **High:** Add session timeout
3. **Medium:** Add CSRF protection
4. **Medium:** Add input validation
5. **Low:** Add API endpoints
6. **Low:** Add real-time updates
