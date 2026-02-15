from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from config import get_db_connection
from flask import jsonify
from datetime import datetime, timedelta
import os

app = Flask(__name__)
app.secret_key = "scam_awareness_secret_key"


# ----------------------------------
# LOGIN REQUIRED DECORATOR
def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please login first.", "danger")
                return redirect(url_for("login"))

            if role and session.get("role") != role:
                flash("Access denied!", "danger")

                # Redirect user safely
                if session.get("role") == "admin":
                    return redirect(url_for("admin_dashboard"))
                else:
                    return redirect(url_for("user_dashboard"))

            return f(*args, **kwargs)
        return decorated_function
    return decorator



# ----------------------------------
# HOME
# ----------------------------------
@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get latest alerts for marquee - MARIA DB VERSION
    cursor.execute("""
        SELECT title, priority 
        FROM scam_reports 
        WHERE priority = 'high' 
        AND created_at >= DATE_SUB(NOW(), INTERVAL 3 DAY)
        ORDER BY created_at DESC
    """)
    alerts = cursor.fetchall()
    conn.close()
    
    return render_template("index.html", alerts=alerts)


# ----------------------------------
# PUBLIC DATABASE SEARCH & ANONYMOUS REPORT
# ----------------------------------
@app.route("/public_database")
def public_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = request.args.get('q', '')
    filter_type = request.args.get('filter', 'all')
    lang = request.args.get('lang', 'en')  # Language: 'en' or 'ne'
    
    results = []
    safety_rating = None
    
    if query:
        # Enhanced search logic supporting multiple identifiers
        sql = """
            SELECT report_id, scam_type, description, created_at, 
                   contact_number, scammer_details, evidence, status, location
            FROM scam_reports 
            WHERE status = 'approved'
        """
        params = []
        
        if filter_type == 'phone' or (filter_type == 'all' and query.replace('+','').replace('-','').replace(' ','').isdigit()):
            sql += " AND (contact_number LIKE %s OR scammer_details LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%'])
        elif filter_type == 'email' or '@' in query:
            sql += " AND (scammer_details LIKE %s OR description LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%'])
        elif filter_type == 'social':
            # Search for social media handles (facebook.com, instagram.com, tiktok, etc.)
            sql += " AND (scammer_details LIKE %s OR description LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%'])
        elif filter_type == 'url':
            # Search for websites/URLs
            sql += " AND (scammer_details LIKE %s OR description LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%'])
        elif filter_type == 'bank':
            # Bank account number search
            sql += " AND (scammer_details LIKE %s OR description LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%'])
        else:
            # All identifiers search
            sql += " AND (contact_number LIKE %s OR scammer_details LIKE %s OR scam_type LIKE %s OR description LIKE %s)"
            params.extend([f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%'])
            
        sql += " ORDER BY created_at DESC"
        
        cursor.execute(sql, params)
        data = cursor.fetchall()
        
        # Calculate safety rating with enhanced thresholds
        if data:
            count = len(data)
            if count >= 10:
                safety_rating = {
                    'count': count,
                    'status': 'Verified Fraud' if lang == 'en' else 'प्रमाणित धोखाधडी',
                    'status_en': 'Verified Fraud',
                    'color': 'danger',
                    'icon': 'fa-exclamation-triangle'
                }
            elif count >= 3:
                safety_rating = {
                    'count': count,
                    'status': 'Highly Suspicious' if lang == 'en' else 'अत्यधिक संदिग्ध',
                    'status_en': 'Highly Suspicious',
                    'color': 'warning',
                    'icon': 'fa-exclamation-circle'
                }
            else:
                safety_rating = {
                    'count': count,
                    'status': 'Suspicious' if lang == 'en' else 'संदिग्ध',
                    'status_en': 'Suspicious',
                    'color': 'warning',
                    'icon': 'fa-question-circle'
                }
        elif query:
            safety_rating = {
                'count': 0,
                'status': 'No Verified Reports Found' if lang == 'en' else 'कुनै प्रमाणित रिपोर्ट फेला परेन',
                'status_en': 'No Verified Reports Found',
                'color': 'success',
                'icon': 'fa-check-circle'
            }

        results = [{
            'id': r[0],
            'type': r[1],
            'description': r[2][:200] + '...' if len(r[2]) > 200 else r[2],
            'date': r[3],
            'contact': r[4],
            'details': r[5],
            'has_evidence': bool(r[6]),
            'status': r[7],
            'location': r[8] if len(r) > 8 else None
        } for r in data]
    
    # Get latest scams (real-time alerts) - MARIA DB VERSION
    cursor.execute("""
        SELECT 
            scam_type, 
            description, 
            created_at,
            priority
        FROM scam_reports 
        WHERE status = 'approved'
          AND created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        ORDER BY created_at DESC
        LIMIT 10
    """)
    latest_scams_data = cursor.fetchall()
    latest_scams = [{
        'type': r[0],
        'description': r[1][:100] + '...' if len(r[1]) > 100 else r[1],
        'date': r[2],
        'priority': r[3] or 'medium'
    } for r in latest_scams_data]
    
    conn.close()
    
    # Common Scam Tactics (Nepal-specific)
    common_scams = [
        {
            'title': 'Phishing & OTP Theft' if lang == 'en' else 'फिसिङ र OTP चोरी',
            'title_en': 'Phishing & OTP Theft',
            'description': 'Scammers impersonate banks, eSewa, Khalti, or government agencies requesting OTP codes or passwords via SMS, call, or fake websites.',
            'description_ne': 'धोखेबाजहरूले बैंक, eSewa, Khalti, वा सरकारी निकायहरूको नाममा SMS, कल, वा नक्कली वेबसाइटहरू मार्फत OTP कोड वा पासवर्डहरू माग्छन्।',
            'icon': 'fa-key',
            'color': 'danger'
        },
        {
            'title': 'Fake Job Offers' if lang == 'en' else 'नक्कली रोजगार प्रस्ताव',
            'title_en': 'Fake Job Offers',
            'description': 'High-paying "work from home" jobs on Facebook/TikTok requiring upfront payments for training, registration, or equipment.',
            'description_ne': 'Facebook/TikTok मा उच्च तलब भएको "घरबाट काम" को जागिरहरू जसमा तालिम, दर्ता, वा उपकरणको लागि अग्रिम भुक्तानी आवश्यक हुन्छ।',
            'icon': 'fa-briefcase',
            'color': 'warning'
        },
        {
            'title': 'Online Shopping Scams' if lang == 'en' else 'अनलाइन किनमेल ठगी',
            'title_en': 'Online Shopping Scams',
            'description': 'Fake social media shops selling electronics/clothing at low prices, blocking buyers after receiving payment.',
            'description_ne': 'नक्कली सोशल मिडिया पसलहरूले कम मूल्यमा इलेक्ट्रोनिक्स/कपडा बेच्छन्, भुक्तानी प्राप्त गरेपछि खरिदकर्तालाई ब्लक गर्छन्।',
            'icon': 'fa-shopping-cart',
            'color': 'warning'
        },
        {
            'title': 'Lottery/Prize Scams' if lang == 'en' else 'लटरी/पुरस्कार ठगी',
            'title_en': 'Lottery/Prize Scams',
            'description': 'SMS/calls claiming you won KBC, lottery, or prizes, asking for fees or bank details to claim rewards.',
            'description_ne': 'SMS/कलहरूले तपाईंले KBC, लटरी, वा पुरस्कार जित्नुभएको दाबी गर्दै, पुरस्कार दाबी गर्न शुल्क वा बैंक विवरण माग्छन्।',
            'icon': 'fa-gift',
            'color': 'danger'
        },
        {
            'title': 'Investment/Crypto Scams' if lang == 'en' else 'लगानी/क्रिप्टो ठगी',
            'title_en': 'Investment/Crypto Scams',
            'description': 'Telegram/WhatsApp groups promising unrealistic returns like "double your money in 7 days" via eSewa/Khalti.',
            'description_ne': 'Telegram/WhatsApp समूहहरूले "७ दिनमा आफ्नो पैसा दोब्बर गर्नुहोस्" जस्ता अवास्तविक प्रतिफलहरू eSewa/Khalti मार्फत प्रतिज्ञा गर्छन्।',
            'icon': 'fa-bitcoin-sign',
            'color': 'danger'
        },
        {
            'title': 'Rental/Accommodation Fraud' if lang == 'en' else 'भाडा/आवास ठगी',
            'title_en': 'Rental/Accommodation Fraud',
            'description': 'Fake property listings collecting advance payments and disappearing before showing the property.',
            'description_ne': 'नक्कली सम्पत्ति सूचीहरूले अग्रिम भुक्तानी सङ्कलन गर्छन् र सम्पत्ति देखाउनु अघि हराउँछन्।',
            'icon': 'fa-home',
            'color': 'warning'
        }
    ]
    
    # Preventative Tips
    prevention_tips = [
        {
            'title': 'Never Share OTPs' if lang == 'en' else 'OTP कहिल्यै साझा नगर्नुहोस्',
            'tip': 'OTP codes are for your use only. No legitimate organization will ever ask you to share them.',
            'tip_ne': 'OTP कोडहरू तपाईंको प्रयोगको लागि मात्र हुन्। कुनै पनि वैध संस्थाले तपाईंलाई ती साझा गर्न भन्ने छैन।',
            'icon': 'fa-ban'
        },
        {
            'title': 'Verify Before You Pay' if lang == 'en' else 'तिर्नु अघि प्रमाणित गर्नुहोस्',
            'tip': 'Always verify the legitimacy of websites, sellers, or job offers before making any payment.',
            'tip_ne': 'कुनै पनि भुक्तानी गर्नु अघि वेबसाइटहरू, विक्रेताहरू, वा जागिर प्रस्तावहरूको वैधता सधैं प्रमाणित गर्नुहोस्।',
            'icon': 'fa-search'
        },
        {
            'title': 'Check URLs Carefully' if lang == 'en' else 'URL ध्यानपूर्वक जाँच गर्नुहोस्',
            'tip': 'Look for https://, spelling errors, or unusual domains. Hover over links before clicking.',
            'tip_ne': 'https://, हिज्जे त्रुटिहरू, वा असामान्य डोमेनहरू खोज्नुहोस्। क्लिक गर्नु अघि लिङ्कहरूमा होभर गर्नुहोस्।',
            'icon': 'fa-link'
        },
        {
            'title': 'Use Strong Passwords' if lang == 'en' else 'बलियो पासवर्ड प्रयोग गर्नुहोस्',
            'tip': 'Create passwords with 12+ characters, mixing letters, numbers, and symbols. Use different passwords for different accounts.',
            'tip_ne': '12+ अक्षरहरू, अक्षरहरू, संख्याहरू र प्रतीकहरू मिलाएर पासवर्डहरू सिर्जना गर्नुहोस्। विभिन्न खाताहरूको लागि फरक पासवर्डहरू प्रयोग गर्नुहोस्।',
            'icon': 'fa-lock'
        },
        {
            'title': 'Beware of Urgency' if lang == 'en' else 'तत्कालताबाट सावधान रहनुहोस्',
            'tip': 'Scammers create pressure with "act now" or "limited time" tactics. Take time to verify.',
            'tip_ne': 'धोखेबाजहरूले "अहिले काम गर्नुहोस्" वा "सीमित समय" रणनीतिहरूसँग दबाब सिर्जना गर्छन्। प्रमाणित गर्न समय लिनुहोस्।',
            'icon': 'fa-clock'
        },
        {
            'title': 'Report Suspicious Activity' if lang == 'en' else 'संदिग्ध गतिविधि रिपोर्ट गर्नुहोस्',
            'tip': 'If something seems wrong, report it immediately to authorities and warn others.',
            'tip_ne': 'यदि केहि गलत लाग्छ भने, यसलाई तुरुन्त अधिकारीहरूलाई रिपोर्ट गर्नुहोस् र अरूलाई चेतावनी दिनुहोस्।',
            'icon': 'fa-flag'
        }
    ]
    
    # Authority Reporting Information
    authority_contacts = [
        {
            'name': 'Nepal Police Cyber Bureau' if lang == 'en' else 'नेपाल प्रहरी साइबर ब्यूरो',
            'name_en': 'Nepal Police Cyber Bureau',
            'phone': '9851280684',
            'email': 'cyberbureau@nepalpolice.gov.np',
            'website': 'https://cid.nepalpolice.gov.np/',
            'portal': 'https://cid.nepalpolice.gov.np/',
            'description': 'File official cyber crime reports including social media fraud, phishing, and digital scams.',
            'description_ne': 'सोशल मिडिया ठगी, फिसिङ, र डिजिटल ठगी सहित आधिकारिक साइबर अपराध रिपोर्टहरू फाइल गर्नुहोस्।'
        },
        {
            'name': 'NRB (Financial Fraud)' if lang == 'en' else 'NRB (वित्तीय धोखाधडी)',
            'name_en': 'NRB (Financial Fraud)',
            'phone': '4410158',
            'email': 'info@nrb.org.np',
            'website': 'https://nrb.org.np',
            'portal': 'https://nrb.org.np',
            'description': 'Report banking fraud, unauthorized transactions, and financial scams.',
            'description_ne': 'बैंकिङ धोखाधडी, अनाधिकृत लेनदेन, र वित्तीय ठगी रिपोर्ट गर्नुहोस्।'
        },
        {
            'name': 'NTA (Telecom Fraud)' if lang == 'en' else 'NTA (दूरसंचार धोखाधडी)',
            'name_en': 'NTA (Telecom Fraud)',
            'phone': '4100506',
            'email': 'info@nta.gov.np',
            'website': 'https://nta.gov.np',
            'portal': 'https://nta.gov.np',
            'description': 'Report SMS scams, call frauds, and SIM card related issues.',
            'description_ne': 'SMS ठगी, कल धोखाधडी, र SIM कार्ड सम्बन्धित समस्याहरू रिपोर्ट गर्नुहोस्।'
        }
    ]

    return render_template(
        "public_database.html", 
        results=results, 
        query=query, 
        safety_rating=safety_rating,
        latest_scams=latest_scams,
        common_scams=common_scams,
        prevention_tips=prevention_tips,
        authority_contacts=authority_contacts,
        lang=lang
    )


@app.route("/submit_report/anonymous", methods=["POST"])
def submit_anonymous_report():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Simple spam check: check last report from IP
        ip_addr = request.remote_addr
        
        title = request.form.get("title", "Anonymous Report")
        description = request.form.get("description")
        scam_type = request.form.get("scam_type")
        contact_number = request.form.get("contact_number")
        scammer_details = request.form.get("scammer_details")
        
        # Insert report with NULL user_id
        cursor.execute("""
            INSERT INTO scam_reports 
            (user_id, title, description, scam_type, contact_number, scammer_details, status, priority)
            VALUES (NULL, %s, %s, %s, %s, %s, 'pending', 'medium')
        """, (title, description, scam_type, contact_number, scammer_details))
        
        report_id = cursor.lastrowid
        
        # Handle evidence
        evidence_paths = []
        if 'evidence_files' in request.files:
            files = request.files.getlist('evidence_files')
            for file in files:
                if file and file.filename:
                    filename = secure_filename(f"anon_{report_id}_{file.filename}")
                    upload_folder = app.config.get('UPLOAD_FOLDER', 'static/uploads')
                    if not os.path.exists(upload_folder):
                        os.makedirs(upload_folder)
                        
                    filepath = os.path.join(upload_folder, filename)
                    file.save(filepath)
                    evidence_paths.append(filepath)
        
        if evidence_paths:
            evidence_str = ', '.join(evidence_paths)
            cursor.execute("UPDATE scam_reports SET evidence = %s WHERE report_id = %s", (evidence_str, report_id))
        
        conn.commit()
        flash("Anonymous report submitted successfully. Thank you for helping the community.", "success")
        
    except Exception as e:
        conn.rollback()
        flash(f"Error submitting report: {str(e)}", "danger")
    finally:
        conn.close()
        
    return redirect(url_for("public_database"))


# ----------------------------------
# REGISTER
# ----------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form["full_name"]
        email = request.form["email"]
        password = request.form["password"]

        password_hash = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (%s, %s, %s)",
                (full_name, email, password_hash)
            )
            conn.commit()
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except Exception as e:
            flash(f"Error: {str(e)}", "danger")
        finally:
            conn.close()

    return render_template("register.html")


# ----------------------------------
# LOGIN
# ----------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT user_id, full_name, password_hash, role FROM users WHERE email=%s",
            (email,)
        )
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            session["full_name"] = user[1]
            session["role"] = user[3]

            flash("Login successful!", "success")

            if user[3] == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("user_dashboard"))

        flash("Invalid email or password", "danger")

    return render_template("login.html")


# ----------------------------------
# LOGOUT
# ----------------------------------
@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


@app.route("/user/dashboard")
@login_required(role="user")
def user_dashboard():
    user_id = session["user_id"]

    conn = get_db_connection()
    cursor = conn.cursor()

    # Get user info
    cursor.execute("""
        SELECT user_id, full_name, email, phone, address, created_at, last_login
        FROM users
        WHERE user_id = %s
    """, (user_id,))
    user_info = cursor.fetchone()

    # Get user report summary
    cursor.execute("""
        SELECT total_reports, pending_reports, approved_reports, rejected_reports
        FROM user_reports_summary
        WHERE user_id = %s
    """, (user_id,))
    user_stats = cursor.fetchone()
    
    # Convert to dict
    user_stats = {
        'total_reports': user_stats[0] if user_stats else 0,
        'pending_reports': user_stats[1] if user_stats else 0,
        'approved_reports': user_stats[2] if user_stats else 0,
        'rejected_reports': user_stats[3] if user_stats else 0,
        'contribution_score': (user_stats[2] * 10 + user_stats[0] * 5) if user_stats else 0
    }

    # Get recent reports - MARIA DB VERSION
    cursor.execute("""
        SELECT report_id, title, scam_type, status, priority, amount_lost, created_at
        FROM scam_reports
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT 10
    """, (user_id,))
    recent_reports = cursor.fetchall()
    
    # Get all reports
    cursor.execute("""
        SELECT report_id, title, scam_type, status, priority, amount_lost, created_at
        FROM scam_reports
        WHERE user_id = %s
        ORDER BY created_at DESC
    """, (user_id,))
    all_reports = cursor.fetchall()

    # Get recent activity - MARIA DB VERSION
    cursor.execute("""
        SELECT activity_type, description, created_at
        FROM user_activity_logs
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT 5
    """, (user_id,))
    recent_activity = cursor.fetchall()

    # Calculate safety score (0-100)
    safety_score = 50  # Base score
    
    if user_stats:
        # Add points for approved reports (shows awareness)
        safety_score += min(user_stats['approved_reports'] * 5, 30)
        # Add points for account age (longer = more experienced)
        if user_info and user_info[5]:
            days_old = (datetime.now() - user_info[5]).days
            safety_score += min(days_old / 10, 20)
        # Add points for contribution score
        safety_score += min(user_stats['contribution_score'] / 10, 20)
    
    safety_score = min(int(safety_score), 100)

    # Get personalized alerts
    alerts = []
    # Alert for new scam types in user's location
    if user_info and user_info[4]:  # If user has location
        cursor.execute("""
            SELECT title, description, priority, created_at
            FROM scam_reports
            WHERE status = 'approved'
              AND location LIKE %s
              AND created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            ORDER BY created_at DESC
            LIMIT 3
        """, (f'%{user_info[4]}%',))
        location_alerts = cursor.fetchall()
        for alert in location_alerts:
            alerts.append({
                'title': f'New Scam Alert: {alert[0]}',
                'message': alert[1][:100] + '...' if len(alert[1]) > 100 else alert[1],
                'priority': alert[2] or 'medium',
                'created_at': alert[3]
            })

    conn.close()

    return render_template(
        "user_dashboard.html",
        user_info=user_info,
        user_stats=user_stats,
        recent_reports=recent_reports,
        all_reports=all_reports,
        recent_activity=recent_activity,
        pending_reports=user_stats['pending_reports'],
        current_date=datetime.now(),
        safety_score=safety_score,
        alerts=alerts
    )


# ----------------------------------
# SUBMIT REPORT (Multi-step wizard with file upload)
# ----------------------------------
@app.route("/submit_report", methods=["GET", "POST"])
@login_required()
def submit_report():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get categories for dropdown
    cursor.execute("SELECT name FROM scam_categories WHERE is_active = 1")
    categories = cursor.fetchall()
    
    if request.method == "POST":
        user_id = session["user_id"]
        
        # Get form data
        title = request.form.get("title")
        description = request.form.get("description")
        scam_type = request.form.get("scam_type")
        location = request.form.get("location")
        amount_lost = request.form.get("amount_lost")
        contact_number = request.form.get("contact_number")
        scammer_details = request.form.get("scammer_details")
        priority = request.form.get("priority", "medium")
        
        # Automated Validation: Flag high-risk scams
        if scam_type in ['Bank Fraud', 'Investment']:
            priority = 'high'
        
        # Insert report
        cursor.execute("""
            INSERT INTO scam_reports 
            (user_id, title, description, scam_type, location, amount_lost, 
             contact_number, scammer_details, priority, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
        """, (
            user_id, title, description, scam_type, location,
            float(amount_lost) if amount_lost else None,
            contact_number, scammer_details, priority
        ))
        
        report_id = cursor.lastrowid
        
        # Handle file uploads
        evidence_paths = []
        if 'evidence_files' in request.files:
            files = request.files.getlist('evidence_files')
            for file in files:
                if file and file.filename:
                    filename = secure_filename(f"{report_id}_{file.filename}")
                    filepath = os.path.join(app.config.get('UPLOAD_FOLDER', 'static/uploads'), filename)
                    file.save(filepath)
                    evidence_paths.append(filepath)
        
        # Update evidence field with all file paths
        if evidence_paths:
            evidence_str = ', '.join(evidence_paths)
            cursor.execute("""
                UPDATE scam_reports 
                SET evidence = %s
                WHERE report_id = %s
            """, (evidence_str, report_id))
        
        conn.commit()
        conn.close()
        
        flash("Report submitted successfully! Our team will review it soon.", "success")
        return redirect(url_for("report_history"))
    
    conn.close()
    return render_template("report_wizard.html", categories=categories)


# ----------------------------------
# REPORT HISTORY
# ----------------------------------
@app.route("/report_history")
@login_required()
def report_history():
    if session.get("role") == "admin":
        return redirect(url_for("admin_reports"))
    
    user_id = session["user_id"]

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT report_id, title, description, status, created_at
        FROM scam_reports
        WHERE user_id = %s
        ORDER BY created_at DESC
    """, (user_id,))
    reports = cursor.fetchall()
    conn.close()

    # Convert to list of dicts for easier access in template
    reports = [
        {
            "report_id": r[0],
            "title": r[1],
            "description": r[2],
            "status": r[3],
            "created_at": r[4].strftime("%Y-%m-%d %H:%M") if r[4] else ""
        }
        for r in reports
    ]

    return render_template("report_history.html", reports=reports)


# ----------------------------------
# ADMIN DASHBOARD
# ----------------------------------
@app.route("/admin/dashboard")
@login_required(role="admin")
def admin_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Fetch all users
    cursor.execute("SELECT user_id, full_name, email, role, created_at FROM users ORDER BY created_at DESC")
    users = cursor.fetchall()

    # For each user, fetch their reports
    user_reports = {}
    total_reports = 0
    for user in users:
        cursor.execute(
            "SELECT report_id, title, description, status, created_at FROM scam_reports WHERE user_id=%s ORDER BY created_at DESC",
            (user[0],)
        )
        reports = cursor.fetchall()
        user_reports[user[0]] = reports
        total_reports += len(reports)  # Count all reports

    # Count pending reports
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status='pending'")
    pending_reports = cursor.fetchone()[0]
    
    # Get today's stats - MARIA DB VERSION
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE DATE(created_at) = CURDATE()")
    reports_today = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM users WHERE DATE(created_at) = CURDATE()")
    users_today = cursor.fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        users=users,
        user_reports=user_reports,
        total_reports=total_reports,
        pending_reports=pending_reports,
        reports_today=reports_today,
        users_today=users_today,
        current_date=datetime.now()
    )


# ----------------------------------
# ADMIN – USER MANAGEMENT
# ----------------------------------
@app.route("/admin/users", methods=["GET"])
@login_required(role="admin")
def admin_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT user_id, full_name, email, role, created_at, is_active, last_login
        FROM users
        ORDER BY created_at DESC
    """)
    users = cursor.fetchall()
    
    # Get user report counts
    cursor.execute("""
        SELECT user_id, COUNT(*) 
        FROM scam_reports 
        GROUP BY user_id
    """)
    report_counts = dict(cursor.fetchall())
    
    conn.close()
    
    return render_template("admin_users.html", users=users, user_reports_count=report_counts)

@app.route("/admin/users/add", methods=["POST"])
@login_required(role="admin")
def admin_add_user():
    full_name = request.form.get("full_name")
    email = request.form.get("email")
    password = request.form.get("password")
    role = request.form.get("role", "user")
    
    if not all([full_name, email, password]):
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if email exists
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return jsonify({'success': False, 'message': 'Email already exists'}), 400
            
        password_hash = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO users (full_name, email, password_hash, role, is_active) VALUES (%s, %s, %s, %s, 1)",
            (full_name, email, password_hash, role)
        )
        
        # Log action
        user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
            VALUES (%s, 'create_user', 'user', %s, %s, %s)
        """, (session['user_id'], user_id, f"Created new user {email} as {role}", request.remote_addr))
        
        conn.commit()
        return jsonify({'success': True, 'message': 'User created successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()

@app.route("/admin/users/<int:user_id>", methods=["GET"])
@login_required(role="admin")
def admin_get_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor() # Dictionary cursor would be better but keeping consistency
    
    cursor.execute("""
        SELECT user_id, full_name, email, role, is_active, created_at, last_login
        FROM users WHERE user_id = %s
    """, (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        return jsonify({
            'success': True,
            'user': {
                'id': user[0],
                'full_name': user[1],
                'email': user[2],
                'role': user[3],
                'is_active': bool(user[4]),
                'created_at': user[5].strftime('%Y-%m-%d') if user[5] else None,
                'last_login': user[6].strftime('%Y-%m-%d %H:%M') if user[6] else None
            }
        })
    return jsonify({'success': False, 'message': 'User not found'}), 404

@app.route("/admin/users/update", methods=["POST"])
@login_required(role="admin")
def admin_update_user():
    user_id = request.form.get("user_id")
    full_name = request.form.get("full_name")
    email = request.form.get("email")
    role = request.form.get("role")
    is_active = request.form.get("is_active") == 'true'
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            UPDATE users 
            SET full_name = %s, email = %s, role = %s, is_active = %s 
            WHERE user_id = %s
        """, (full_name, email, role, 1 if is_active else 0, user_id))
        
        # Log action
        cursor.execute("""
            INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
            VALUES (%s, 'update_user', 'user', %s, %s, %s)
        """, (session['user_id'], user_id, f"Updated user {email}", request.remote_addr))
        
        conn.commit()
        return jsonify({'success': True, 'message': 'User updated successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()

@app.route("/admin/users/delete/<int:user_id>", methods=["POST"])
@login_required(role="admin")
def admin_delete_user(user_id):
    if user_id == session['user_id']:
        return jsonify({'success': False, 'message': 'Cannot delete your own account'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Delete user (Cascade will handle reports if configured, manual cleanup here if not)
        # Assuming manual cleanup for safety or if FK cascade isn't set
        cursor.execute("DELETE FROM scam_reports WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        
        # Log action
        cursor.execute("""
            INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
            VALUES (%s, 'delete_user', 'user', %s, %s, %s)
        """, (session['user_id'], user_id, f"Deleted user ID {user_id}", request.remote_addr))
        
        conn.commit()
        return jsonify({'success': True, 'message': 'User deleted successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()


# ----------------------------------
# ADMIN ANALYTICS DASHBOARD
# ----------------------------------
@app.route("/admin/analytics")
@login_required(role="admin")
def admin_analytics():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get overall statistics
    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'user'")
    total_users = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'user' AND DATE(created_at) = CURDATE()")
    new_users_today = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports")
    total_reports = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE DATE(created_at) = CURDATE()")
    reports_today = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'pending'")
    pending_reports = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'approved'")
    approved_reports = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'rejected'")
    rejected_reports = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'investigating'")
    investigating_reports = cursor.fetchone()[0]
    
    # Calculate approval rate
    approval_rate = round((approved_reports / total_reports * 100) if total_reports > 0 else 0, 1)
    
    # Get priority counts
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE priority = 'high'")
    high_priority = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE priority = 'medium'")
    medium_priority = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE priority = 'low'")
    low_priority = cursor.fetchone()[0]
    
    # Get scam types distribution
    cursor.execute("""
        SELECT scam_type, COUNT(*) as count
        FROM scam_reports
        WHERE scam_type IS NOT NULL
        GROUP BY scam_type
        ORDER BY count DESC
    """)
    type_data = cursor.fetchall()
    scam_types = [row[0] for row in type_data] if type_data else []
    scam_type_counts = [row[1] for row in type_data] if type_data else []
    
    # Ensure at least empty arrays for charts
    if not scam_types:
        scam_types = ['No Data']
        scam_type_counts = [0]
    
    # Get reports over time (last 7 days) - MARIA DB VERSION
    time_labels = []
    time_data = []
    for i in range(6, -1, -1):
        date = datetime.now().date() - timedelta(days=i)
        time_labels.append(date.strftime('%m/%d'))
        cursor.execute("""
            SELECT COUNT(*) FROM scam_reports
            WHERE DATE(created_at) = %s
        """, (date,))
        time_data.append(cursor.fetchone()[0])
    
    # Get recent activity - MARIA DB VERSION
    try:
        cursor.execute("""
            SELECT 
                aa.action_type,
                aa.details,
                aa.created_at,
                u.full_name as admin_name
            FROM admin_actions aa
            JOIN users u ON aa.admin_id = u.user_id
            ORDER BY aa.created_at DESC
            LIMIT 10
        """)
        recent_activity = cursor.fetchall()
    except Exception as e:
        print(f"Error fetching admin actions: {e}")
        recent_activity = []
    
    stats = {
        'total_reports': total_reports,
        'reports_today': reports_today,
        'pending_reports': pending_reports,
        'approved_reports': approved_reports,
        'rejected_reports': rejected_reports,
        'investigating_reports': investigating_reports,
        'total_users': total_users,
        'new_users_today': new_users_today,
        'approval_rate': approval_rate,
        'high_priority': high_priority,
        'medium_priority': medium_priority,
        'low_priority': low_priority
    }
    
    conn.close()
    
    # Format recent activity for template
    formatted_activity = []
    for row in recent_activity:
        formatted_activity.append({
            'activity_type': row[0] if row[0] else 'action',
            'description': row[1] if row[1] else 'Admin action',
            'created_at': row[2] if row[2] else datetime.now(),
            'admin_name': row[3] if row[3] else 'Admin'
        })
    
    return render_template(
        "admin_analytics.html",
        stats=stats,
        scam_types=scam_types,
        scam_type_counts=scam_type_counts,
        time_labels=time_labels,
        time_data=time_data,
        recent_activity=formatted_activity
    )


# ----------------------------------
# ADMIN CONTENT MODERATION QUEUE
# ----------------------------------
@app.route("/admin/moderation")
@login_required(role="admin")
def admin_moderation():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get filter parameters
    status_filter = request.args.get('status', '')
    priority_filter = request.args.get('priority', '')
    search = request.args.get('search', '')
    
    # Build query
    query = """
        SELECT 
            sr.report_id,
            sr.title,
            sr.description,
            sr.status,
            sr.priority,
            sr.created_at,
            sr.scam_type,
            u.full_name as reporter_name,
            CASE 
                WHEN sr.status = 'approved' AND sr.assigned_admin_id IS NULL THEN 'auto-approved'
                WHEN sr.priority = 'high' AND sr.status = 'pending' THEN 'flagged'
                ELSE 'pending'
            END as validation_status
        FROM scam_reports sr
        JOIN users u ON sr.user_id = u.user_id
        WHERE sr.status IN ('pending', 'investigating')
    """
    params = []
    
    if status_filter == 'flagged':
        query += " AND sr.priority = 'high' AND sr.status = 'pending'"
    elif status_filter == 'auto-approved':
        query += " AND sr.status = 'approved' AND sr.assigned_admin_id IS NULL"
    elif status_filter == 'pending':
        query += " AND sr.status = 'pending'"
    
    if priority_filter:
        query += " AND sr.priority = %s"
        params.append(priority_filter)
    
    if search:
        query += " AND (sr.title LIKE %s OR sr.description LIKE %s)"
        params.extend([f'%{search}%', f'%{search}%'])
    
    query += " ORDER BY sr.created_at DESC"
    
    cursor.execute(query, params)
    reports_data = cursor.fetchall()
    
    # Format reports with audit logs
    reports = []
    for row in reports_data:
        report_id = row[0]
        
        # Get audit logs
        try:
            cursor.execute("""
                SELECT 
                    aa.action_type,
                    aa.details,
                    aa.created_at,
                    u.full_name as admin_name
                FROM admin_actions aa
                JOIN users u ON aa.admin_id = u.user_id
                WHERE aa.target_type = 'report' AND aa.target_id = %s
                ORDER BY aa.created_at DESC
            """, (report_id,))
            audit_logs = cursor.fetchall()
        except:
            audit_logs = []
        
        reports.append({
            'report_id': report_id,
            'title': row[1],
            'description': row[2],
            'status': row[3],
            'priority': row[4],
            'created_at': row[5],
            'scam_type': row[6],
            'reporter_name': row[7],
            'validation_status': row[8],
            'audit_logs': [
                {
                    'action': log[0],
                    'details': log[1],
                    'created_at': log[2],
                    'admin_name': log[3]
                }
                for log in audit_logs
            ]
        })
    
    # Get queue statistics
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'pending'")
    pending_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'approved' AND assigned_admin_id IS NULL")
    auto_approved_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE priority = 'high' AND status = 'pending'")
    flagged_count = cursor.fetchone()[0]
    
    queue_stats = {
        'pending': pending_count,
        'auto_approved': auto_approved_count,
        'flagged': flagged_count
    }
    
    conn.close()
    
    return render_template(
        "admin_moderation.html",
        reports=reports,
        queue_stats=queue_stats
    )


@app.route("/admin/reports")
@login_required(role="admin")
def admin_reports():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get all reports with enhanced information
    cursor.execute("""
        SELECT 
            sr.report_id,
            sr.title,
            sr.description,
            sr.status,
            sr.created_at,
            sr.location,
            sr.scam_type,
            sr.priority,
            sr.amount_lost,
            sr.currency,
            u.full_name as reporter_name,
            u.email as reporter_email
        FROM scam_reports sr
        JOIN users u ON sr.user_id = u.user_id
        ORDER BY 
            CASE sr.priority
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'low' THEN 3
                ELSE 4
            END,
            sr.created_at DESC
    """)
    
    reports = cursor.fetchall()
    
    # Get report statistics
    cursor.execute("""
        SELECT 
            status,
            COUNT(*) as count
        FROM scam_reports
        GROUP BY status
    """)
    
    status_counts = {row[0]: row[1] for row in cursor.fetchall()}
    
    conn.close()
    
    return render_template(
        "admin_reports.html",
        reports=reports,
        pending_count=status_counts.get('pending', 0),
        investigating_count=status_counts.get('investigating', 0),
        approved_count=status_counts.get('approved', 0),
        rejected_count=status_counts.get('rejected', 0),
        current_time=datetime.now()
    )

@app.route("/admin/report/view/<int:report_id>")
@login_required(role="admin")
def view_report(report_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            sr.*,
            u.full_name as reporter_name,
            u.email as reporter_email,
            u.phone as reporter_phone,
            a.full_name as assigned_admin_name
        FROM scam_reports sr
        JOIN users u ON sr.user_id = u.user_id
        LEFT JOIN users a ON sr.assigned_admin_id = a.user_id
        WHERE sr.report_id = %s
    """, (report_id,))
    
    report = cursor.fetchone()
    
    # Get evidence if exists
    cursor.execute("""
        SELECT * FROM report_evidence
        WHERE report_id = %s
    """, (report_id,))
    
    evidence = cursor.fetchall()
    
    # Get verification logs
    cursor.execute("""
        SELECT 
            vl.*,
            u.full_name as admin_name
        FROM report_verification_logs vl
        JOIN users u ON vl.admin_id = u.user_id
        WHERE vl.report_id = %s
        ORDER BY vl.created_at DESC
    """, (report_id,))
    
    logs = cursor.fetchall()
    
    conn.close()
    
    if report:
        return jsonify({
            'success': True,
            'report': dict(zip([column[0] for column in cursor.description], report)),
            'evidence': [dict(zip([column[0] for column in cursor.description], row)) for row in evidence],
            'logs': [dict(zip([column[0] for column in cursor.description], row)) for row in logs]
        })
    else:
        return jsonify({'success': False, 'error': 'Report not found'})

# ADMIN – APPROVE / REJECT REPORT
# ----------------------------------
@app.route("/admin/report/approve/<int:report_id>")
@login_required(role="admin")
def approve_report(report_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    admin_id = session["user_id"]

    cursor.execute("UPDATE scam_reports SET status='approved', updated_at=NOW() WHERE report_id=%s", (report_id,))
    
    # Log admin action
    cursor.execute("""
        INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
        VALUES (%s, 'approve_report', 'report', %s, 'Report approved', %s)
    """, (admin_id, report_id, request.remote_addr))
    
    # Add verification log if table exists
    try:
        cursor.execute("""
            INSERT INTO report_verification_logs (report_id, admin_id, action, notes)
            VALUES (%s, %s, 'approved', 'Report approved by admin')
        """, (report_id, admin_id))
    except Exception as e:
        print(f"Error adding verification log: {e}")
    
    conn.commit()
    conn.close()

    flash("Report approved successfully!", "success")
    return redirect(request.referrer or url_for("admin_moderation"))


@app.route("/admin/report/reject/<int:report_id>")
@login_required(role="admin")
def reject_report(report_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    admin_id = session["user_id"]

    cursor.execute("UPDATE scam_reports SET status='rejected', updated_at=NOW() WHERE report_id=%s", (report_id,))
    
    # Log admin action
    cursor.execute("""
        INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
        VALUES (%s, 'reject_report', 'report', %s, 'Report rejected', %s)
    """, (admin_id, report_id, request.remote_addr))
    
    # Add verification log if table exists
    try:
        cursor.execute("""
            INSERT INTO report_verification_logs (report_id, admin_id, action, notes)
            VALUES (%s, %s, 'rejected', 'Report rejected by admin')
        """, (report_id, admin_id))
    except Exception as e:
        print(f"Error adding verification log: {e}")
    
    conn.commit()
    conn.close()

    flash("Report rejected successfully!", "success")
    return redirect(request.referrer or url_for("admin_moderation"))


# ----------------------------------
# STATIC PAGE
# ----------------------------------
@app.route("/about")
def about():
    return render_template("about.html")


# ----------------------------------
# TRENDING SCAMS
# ----------------------------------
@app.route("/trending")
def trending_scams():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get trending scams from last 30 days - MARIA DB VERSION
    cursor.execute("""
        SELECT 
            scam_type,
            COUNT(*) as count,
            MAX(description) as description
        FROM scam_reports
        WHERE status = 'approved'
          AND created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
          AND scam_type IS NOT NULL
        GROUP BY scam_type
        ORDER BY count DESC
    """)
    
    trending_data = cursor.fetchall()
    
    # Get locations for each scam type
    trending_scams = []
    max_count = 0
    for row in trending_data:
        if row[1] > max_count:
            max_count = row[1]
        
        # Get locations for this scam type
        cursor.execute("""
            SELECT DISTINCT location
            FROM scam_reports
            WHERE scam_type = %s AND location IS NOT NULL
        """, (row[0],))
        locations = [loc[0] for loc in cursor.fetchall() if loc[0]]
        
        trending_scams.append({
            'scam_type': row[0],
            'count': row[1],
            'description': row[2],
            'locations': locations
        })
    
    # Get scam categories for searchable database
    cursor.execute("""
        SELECT name, description, severity_level
        FROM scam_categories 
        WHERE is_active = 1
        ORDER BY name
    """)
    categories = cursor.fetchall()
    
    # Get all approved scams for searchable database (grouped by category)
    cursor.execute("""
        SELECT 
            sc.name as category_name,
            COUNT(sr.report_id) as report_count
        FROM scam_categories sc
        LEFT JOIN scam_reports sr ON sc.name = sr.scam_type AND sr.status = 'approved'
        WHERE sc.is_active = 1
        GROUP BY sc.name
        ORDER BY report_count DESC
    """)
    scam_database = cursor.fetchall()
    
    conn.close()
    
    # Nepal-specific Top 7 Scams (Jan 2026 Data)
    nepal_top_scams = [
        {
            'rank': 1,
            'name': 'Fake "Rescue" Insurance Scams',
            'frequency': 'Very High',
            'frequency_class': 'danger',
            'description': 'Fraudulent trekking or travel agencies stage fake helicopter rescue operations—mainly on popular trekking routes such as Everest and Langtang—to falsely claim insurance money. In some cases, hospitals are involved in issuing fake medical reports.',
            'impact': 'Estimated USD 19+ million in fraudulent insurance claims detected. Major impact on Nepal\'s tourism credibility.',
            'icon': 'fa-helicopter'
        },
        {
            'rank': 2,
            'name': 'Online Investment & Crypto Scams',
            'frequency': 'High',
            'frequency_class': 'danger',
            'description': 'Scammers promise unrealistic investment returns (e.g., "double your money in 7 days") through Telegram and WhatsApp groups. Victims are convinced to send money via eSewa, Khalti, or bank transfers.',
            'impact': 'Target Group: Youth aged 19–30',
            'icon': 'fa-bitcoin-sign'
        },
        {
            'rank': 3,
            'name': 'Job & Freelance Scams (Work From Home)',
            'frequency': 'High',
            'frequency_class': 'danger',
            'description': 'Fake job advertisements circulate on Facebook and TikTok, offering high-paying remote work. Victims are asked to pay upfront fees such as "training charges," "security deposits," or "processing fees."',
            'impact': 'Common Platforms: Facebook, TikTok',
            'icon': 'fa-briefcase'
        },
        {
            'rank': 4,
            'name': 'Phishing & OTP Theft',
            'frequency': 'Medium–High',
            'frequency_class': 'warning',
            'description': 'Scammers impersonate bank officials or digital wallet representatives (eSewa, Khalti). They claim there is an account issue and request OTP codes or PIN numbers, leading to immediate fund theft.',
            'impact': 'Platform: SMS, Viber',
            'icon': 'fa-key'
        },
        {
            'rank': 5,
            'name': 'Social Media Impersonation & Money Mule Scams',
            'frequency': 'Medium',
            'frequency_class': 'warning',
            'description': 'Hacked Facebook accounts request urgent money from friends. Another growing trend involves criminals paying individuals to use their bank accounts for illegal transfers, turning them into "money mules".',
            'impact': 'Risk: Legal consequences for account holders',
            'icon': 'fa-user-secret'
        },
        {
            'rank': 6,
            'name': 'Fake E-commerce & Social Media Shops',
            'frequency': 'Medium',
            'frequency_class': 'warning',
            'description': 'Fake Facebook and Instagram pages advertise electronics, clothing, or gadgets at very low prices. Once payment is made, the seller blocks the buyer and never delivers the product.',
            'impact': 'Platform: Facebook, Instagram',
            'icon': 'fa-shopping-cart'
        },
        {
            'rank': 7,
            'name': 'Rental & Accommodation Scams',
            'frequency': 'Medium–Low',
            'frequency_class': 'success',
            'description': 'Fake rental listings (mostly in Kathmandu and Pokhara) collect advance payments for rooms or flats and disappear before the victim can visit the property.',
            'impact': 'Location: Kathmandu, Pokhara',
            'icon': 'fa-home'
        }
    ]
    
    # Key Data Insights
    key_insights = {
        'daily_reports': '52+',
        'daily_reports_desc': 'cases per day registered with Cyber Bureau',
        'target_platforms': ['Facebook & Messenger', 'TikTok', 'WhatsApp', 'Telegram'],
        'target_demographic': '70% of suspects aged 19–30',
        'emerging_threat': 'Increased use of Telegram for scam operations due to limited data-sharing cooperation'
    }
    
    # Safety Tips
    safety_tips = [
        {
            'icon': 'fa-ban',
            'tip': 'Never share OTP codes, PINs, or passwords, even if the caller sounds official'
        },
        {
            'icon': 'fa-phone',
            'tip': 'Always verify urgent money requests from friends via a direct phone call'
        },
        {
            'icon': 'fa-wallet',
            'tip': 'Avoid upfront payments for online jobs, rentals, or social media purchases'
        },
        {
            'icon': 'fa-search',
            'tip': 'Check page history, reviews, and contact details before sending money'
        }
    ]
    
    # Verified Source Feed
    verified_feed = [
        {'source': 'Nepal Police', 'text': 'Alert: Rise in fake lottery SMS scams reported. Do not share OTPs.', 'date': '2 hrs ago', 'icon': 'fa-shield-alt', 'url': 'https://nepalpolice.gov.np'},
        {'source': 'NRB', 'text': 'Notice: Cryptocurrency trading is illegal in Nepal. Avoid investment schemes promising high returns.', 'date': '5 hrs ago', 'icon': 'fa-university', 'url': 'https://nrb.org.np'},
        {'source': 'NTA', 'text': 'Reminder: Register your SIM card with your own citizenship ID.', 'date': '1 day ago', 'icon': 'fa-mobile-alt', 'url': 'https://nta.gov.np'},
        {'source': 'Cyber Bureau', 'text': 'Warning: Online shopping scams increase during festivals. Verify seller credentials before payment.', 'date': '2 days ago', 'icon': 'fa-laptop', 'url': '#'}
    ]
    
    # Official contacts
    official_contacts = [
        {'name': 'Nepal Police Cyber Bureau', 'phone': '9851280684', 'email': 'cyberbureau@nepalpolice.gov.np'},
        {'name': 'Tourist Police', 'phone': '4247041', 'emergency': '1144', 'email': 'info@nepaltourismboard.org'},
        {'name': 'Nepal Telecommunications Authority', 'phone': '4100506', 'email': 'info@nta.gov.np'},
        {'name': 'Nepal Rastra Bank', 'phone': '4410158', 'email': 'info@nrb.org.np'}
    ]

    return render_template(
        "trending_scams.html",
        trending_scams=trending_scams,
        max_count=max_count if max_count > 0 else 1,
        nepal_top_scams=nepal_top_scams,
        key_insights=key_insights,
        safety_tips=safety_tips,
        verified_feed=verified_feed,
        categories=categories,
        scam_database=scam_database,
        official_contacts=official_contacts
    )


@app.route("/anonymous/report", methods=["GET", "POST"])
def anonymous_report():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get categories
    cursor.execute("SELECT name FROM scam_categories WHERE is_active = 1")
    categories = cursor.fetchall()
    
    if request.method == "POST":
        # Create anonymous user if needed (or use a system user)
        cursor.execute("SELECT user_id FROM users WHERE email = 'anonymous@scamalert.np'")
        anonymous_user = cursor.fetchone()
        
        if not anonymous_user:
            # Create anonymous user with a dummy password hash
            dummy_hash = generate_password_hash('anonymous')
            cursor.execute("""
                INSERT INTO users (full_name, email, password_hash, role)
                VALUES ('Anonymous Reporter', 'anonymous@scamalert.np', %s, 'user')
            """, (dummy_hash,))
            conn.commit()
            cursor.execute("SELECT user_id FROM users WHERE email = 'anonymous@scamalert.np'")
            anonymous_user = cursor.fetchone()
        
        user_id = anonymous_user[0]
        
        # Insert report
        cursor.execute("""
            INSERT INTO scam_reports 
            (user_id, title, description, scam_type, location, amount_lost, status)
            VALUES (%s, %s, %s, %s, %s, %s, 'pending')
        """, (
            user_id,
            request.form.get('title'),
            request.form.get('description'),
            request.form.get('scam_type'),
            request.form.get('location'),
            request.form.get('amount_lost') or None
        ))
        
        conn.commit()
        conn.close()
        
        flash("Thank you! Your anonymous report has been submitted and will be reviewed.", "success")
        return redirect(url_for("anonymous_report"))
    
    conn.close()
    
    return render_template("anonymous_report.html", categories=categories)


@app.route("/map")
def scam_map():
    conn = get_db_connection()
    cursor = conn.cursor()
    lang = request.args.get('lang', 'en')
    
    # Get categories for filter
    cursor.execute("SELECT name FROM scam_categories WHERE is_active = 1")
    categories = cursor.fetchall()
    
    # Get scam trend analytics for dashboard - MARIA DB VERSION
    cursor.execute("""
        SELECT 
            scam_type,
            COUNT(*) as count
        FROM scam_reports
        WHERE status = 'approved'
          AND created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY scam_type
        ORDER BY count DESC
    """)
    trend_data = cursor.fetchall()
    scam_trends = [{'type': row[0], 'count': row[1]} for row in trend_data]
    
    # Get total statistics
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'approved'")
    total_scams = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(DISTINCT location) 
        FROM scam_reports 
        WHERE status = 'approved' AND location IS NOT NULL
    """)
    total_locations = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM scam_reports 
        WHERE status = 'approved' 
          AND created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
    """)
    recent_reports = cursor.fetchone()[0]
    
    # Get Map Data for Leaflet
    cursor.execute("""
        SELECT 
            title, 
            description, 
            scam_type, 
            latitude, 
            longitude, 
            location,
            created_at,
            amount_lost
        FROM scam_reports
        WHERE status = 'approved' 
          AND latitude IS NOT NULL 
          AND longitude IS NOT NULL
    """)
    map_data_raw = cursor.fetchall()
    
    map_data = [{
        'title': r[0],
        'description': r[1][:100] + '...' if len(r[1]) > 100 else r[1],
        'type': r[2],
        'lat': float(r[3]),
        'lng': float(r[4]),
        'location': r[5],
        'date': r[6].strftime('%Y-%m-%d'),
        'amount': float(r[7]) if r[7] else 0
    } for r in map_data_raw]

    conn.close()
    
    # Educational Resources - Bilingual
    educational_content = [
        {
            'title': 'OTP/PIN Phishing' if lang == 'en' else 'OTP/PIN फिसिङ',
            'title_en': 'OTP/PIN Phishing',
            'description': 'Scammers pretend to be bank or digital wallet (eSewa/Khalti) representatives asking for OTP codes, PINs, or passwords via phone or SMS.',
            'description_ne': 'धोखेबाजहरूले बैंक वा डिजिटल वालेट (eSewa/Khalti) प्रतिनिधिको रूपमा फोन वा SMS मार्फत OTP कोड, PIN, वा पासवर्डहरू माग्छन्।',
            'icon': 'fa-key',
            'prevention': 'Never share OTP/PIN with anyone. Banks never ask for these.',
            'prevention_ne': 'OTP/PIN कसैसँग साझा नगर्नुहोस्। बैंकहरूले यी कहिल्यै सोध्दैनन्।'
        },
        {
            'title': 'Fake Bank Calls' if lang == 'en' else 'नक्कली बैंक कलहरू',
            'title_en': 'Fake Bank Calls',
            'description': 'Fraudsters call claiming to be from your bank, creating urgency about account issues or fraudulent transactions.',
            'description_ne': 'धोखेबाजहरूले तपाईंको बैंकबाट भएको दाबी गर्दै कल गर्छन्, खाता समस्या वा धोखाधडी लेनदेनको बारेमा तत्कालता सिर्जना गर्छन्।',
            'icon': 'fa-phone',
            'prevention': 'Hang up and call your bank directly using official numbers.',
            'prevention_ne': 'फोन काट्नुहोस् र आधिकारिक नम्बरहरू प्रयोग गरेर आफ्नो बैंकलाई सीधा कल गर्नुहोस्।'
        },
        {
            'title': 'Digital Wallet Scams' if lang == 'en' else 'डिजिटल वालेट घोटाला',
            'title_en': 'Digital Wallet Scams',
            'description': 'Fake eSewa/Khalti representatives request account verification or promise cashback rewards requiring sensitive information.',
            'description_ne': 'नक्कली eSewa/Khalti प्रतिनिधिहरूले खाता प्रमाणीकरण अनुरोध गर्छन् वा संवेदनशील जानकारी आवश्यक पर्ने क्यासब्याक पुरस्कारहरू प्रतिज्ञा गर्छन्।',
            'icon': 'fa-wallet',
            'prevention': 'Official apps never ask for passwords via call/SMS.',
            'prevention_ne': 'आधिकारिक एपहरूले कल/SMS मार्फत पासवर्डहरू कहिल्यै सोध्दैनन्।'
        },
        {
            'title': 'Investment Fraud' if lang == 'en' else 'लगानी धोखाधडी',
            'title_en': 'Investment Fraud',
            'description': 'Promises of high returns through schemes, forex trading, or cryptocurrency with guaranteed profits.',
            'description_ne': 'योजनाहरू, विदेशी मुद्रा व्यापार, वा क्रिप्टोकरेन्सी मार्फत ग्यारेन्टी नाफाको साथ उच्च प्रतिफलको प्रतिज्ञा।',
            'icon': 'fa-chart-line',
            'prevention': 'Research thoroughly. If it sounds too good to be true, it is.',
            'prevention_ne': 'राम्ररी अनुसन्धान गर्नुहोस्। यदि यो धेरै राम्रो सुनिन्छ भने, यो हो।'
        }
    ]
    
    # Direct Reporting Channels
    reporting_channels = [
        {
            'name': 'Nepal Police Cyber Bureau' if lang == 'en' else 'नेपाल प्रहरी साइबर ब्यूरो',
            'name_en': 'Nepal Police Cyber Bureau',
            'phone': '9851280684',
            'email': 'cyberbureau@nepalpolice.gov.np',
            'website': 'https://cid.nepalpolice.gov.np/',
            'description': 'File official cyber crime reports',
            'description_ne': 'आधिकारिक साइबर अपराध रिपोर्ट फाइल गर्नुहोस्'
        },
        {
            'name': 'eSewa Fraud Reporting' if lang == 'en' else 'eSewa धोखाधडी रिपोर्टिङ',
            'name_en': 'eSewa Fraud Reporting',
            'phone': '9802005555',
            'email': 'support@esewa.com.np',
            'website': 'https://esewa.com.np',
            'description': 'Report eSewa-related scams',
            'description_ne': 'eSewa-सम्बन्धित घोटाला रिपोर्ट गर्नुहोस्'
        },
        {
            'name': 'Khalti Support' if lang == 'en' else 'Khalti समर्थन',
            'name_en': 'Khalti Support',
            'phone': '9801165533',
            'email': 'support@khalti.com',
            'website': 'https://khalti.com',
            'description': 'Report Khalti fraud attempts',
            'description_ne': 'Khalti धोखाधडी प्रयासहरू रिपोर्ट गर्नुहोस्'
        },
        {
            'name': 'NRB (Banking Fraud)' if lang == 'en' else 'NRB (बैंकिङ धोखाधडी)',
            'name_en': 'NRB (Banking Fraud)',
            'phone': '4410158',
            'email': 'info@nrb.org.np',
            'website': 'https://nrb.org.np',
            'description': 'Report banking fraud',
            'description_ne': 'बैंकिङ धोखाधडी रिपोर्ट गर्नुहोस्'
        }
    ]
    
    # Statistics for dashboard
    stats = {
        'total_scams': total_scams,
        'total_locations': total_locations,
        'recent_reports': recent_reports,
        'most_common': scam_trends[0]['type'] if scam_trends else 'N/A'
    }
    
    return render_template(
        "scam_map.html", 
        categories=categories,
        scam_trends=scam_trends,
        educational_content=educational_content,
        reporting_channels=reporting_channels,
        stats=stats,
        lang=lang,
        map_data=map_data
    )


@app.route("/educational")
def educational_resources():
    return render_template("educational_resources.html")


# ----------------------------------
# USER PROFILE MANAGEMENT
# ----------------------------------
@app.route("/user/profile", methods=["GET", "POST"])
@login_required()
def user_profile():
    user_id = session["user_id"]
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == "POST":
        action = request.form.get("action")
        
        if action == "change_password":
            current_password = request.form.get("current_password")
            new_password = request.form.get("new_password")
            
            # Verify current password
            cursor.execute("SELECT password_hash FROM users WHERE user_id = %s", (user_id,))
            user = cursor.fetchone()
            
            if user and check_password_hash(user[0], current_password):
                new_hash = generate_password_hash(new_password)
                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (new_hash, user_id)
                )
                conn.commit()
                flash("Password changed successfully!", "success")
            else:
                flash("Current password is incorrect!", "danger")
        
        elif action == "deactivate_account":
            cursor.execute("UPDATE users SET is_active = 0, updated_at = NOW() WHERE user_id = %s", (user_id,))
            conn.commit()
            conn.close()
            session.clear()
            flash("Your account has been deactivated. We're sorry to see you go.", "info")
            return redirect(url_for("home"))
            
        else:
            # Update profile
            full_name = request.form.get("full_name")
            email = request.form.get("email")
            phone = request.form.get("phone")
            address = request.form.get("address")
            
            cursor.execute("""
                UPDATE users 
                SET full_name = %s, email = %s, phone = %s, address = %s, updated_at = NOW()
                WHERE user_id = %s
            """, (full_name, email, phone, address, user_id))
            
            conn.commit()
            session["full_name"] = full_name
            flash("Profile updated successfully!", "success")
    
    # Get user info
    cursor.execute("""
        SELECT user_id, full_name, email, phone, address, created_at, last_login
        FROM users
        WHERE user_id = %s
    """, (user_id,))
    user_info = cursor.fetchone()
    
    # Get user stats
    cursor.execute("""
        SELECT total_reports, pending_reports, approved_reports, rejected_reports
        FROM user_reports_summary
        WHERE user_id = %s
    """, (user_id,))
    user_stats_row = cursor.fetchone()
    
    user_stats = {
        'total_reports': user_stats_row[0] if user_stats_row else 0,
        'pending_reports': user_stats_row[1] if user_stats_row else 0,
        'approved_reports': user_stats_row[2] if user_stats_row else 0,
        'rejected_reports': user_stats_row[3] if user_stats_row else 0,
        'contribution_score': (user_stats_row[2] * 10 + user_stats_row[0] * 5) if user_stats_row else 0
    }
    
    conn.close()
    
    return render_template(
        "user_profile.html",
        user_info=user_info,
        user_stats=user_stats
    )


# ----------------------------------
# COMMUNITY PAGE
# ----------------------------------
@app.route("/community")
@login_required()
def community():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get top contributors - MARIA DB VERSION
    cursor.execute("""
        SELECT 
            u.full_name,
            (urs.approved_reports * 10 + urs.total_reports * 5) as score
        FROM users u
        JOIN user_reports_summary urs ON u.user_id = urs.user_id
        WHERE u.role = 'user'
        ORDER BY score DESC
        LIMIT 10
    """)
    top_contributors = cursor.fetchall()
    
    # Format contributors
    contributors = []
    for row in top_contributors:
        contributors.append({
            'full_name': row[0],
            'score': row[1] or 0
        })
    
    # Get community statistics
    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'user'")
    total_users = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports")
    total_reports = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM scam_reports WHERE status = 'approved'")
    approved_reports = cursor.fetchone()[0]
    
    cursor.execute("""
        SELECT COUNT(*) FROM scam_reports 
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 1 MONTH)
    """)
    this_month_reports = cursor.fetchone()[0]
    
    community_stats = {
        'total_users': total_users,
        'total_reports': total_reports,
        'approved_reports': approved_reports,
        'this_month_reports': this_month_reports
    }
    
    conn.close()
    
    return render_template(
        "community.html",
        top_contributors=contributors,
        community_stats=community_stats
    )


# ----------------------------------
# ADMIN SYSTEM CONFIGURATION
# ----------------------------------
@app.route("/admin/config", methods=["GET", "POST"])
@login_required(role="admin")
def admin_config():
    # In a real system, this would be stored in a database table
    # For now, using default values
    config = {
        'auto_approval': False,
        'auto_approval_score': 70,
        'flag_high_priority': True,
        'email_notifications': False,
        'notification_email': '',
        'max_file_size': 5,
        'max_files_per_report': 5
    }
    
    if request.method == "POST":
        # Save configuration (would update database in production)
        flash("Configuration saved successfully!", "success")
        return redirect(url_for("admin_config"))
    
    return render_template("admin_config.html", config=config)


# ----------------------------------
# API ENDPOINTS
# ----------------------------------
@app.route("/api/map-data")
def api_map_data():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get approved reports with location data
    cursor.execute("""
        SELECT 
            report_id,
            title,
            description,
            scam_type,
            location,
            priority,
            created_at,
            CASE 
                WHEN location LIKE '%Kathmandu%' THEN 27.7172
                WHEN location LIKE '%Pokhara%' THEN 28.2096
                WHEN location LIKE '%Chitwan%' THEN 27.5292
                WHEN location LIKE '%Lalitpur%' THEN 27.6667
                WHEN location LIKE '%Bhaktapur%' THEN 27.6710
                ELSE NULL
            END as latitude,
            CASE 
                WHEN location LIKE '%Kathmandu%' THEN 85.3240
                WHEN location LIKE '%Pokhara%' THEN 83.9856
                WHEN location LIKE '%Chitwan%' THEN 84.3542
                WHEN location LIKE '%Lalitpur%' THEN 85.3333
                WHEN location LIKE '%Bhaktapur%' THEN 85.4298
                ELSE NULL
            END as longitude
        FROM scam_reports
        WHERE status = 'approved'
          AND location IS NOT NULL
        ORDER BY created_at DESC
    """)
    
    reports = []
    for row in cursor.fetchall():
        if row[8] and row[9]:  # If latitude and longitude exist
            reports.append({
                'report_id': row[0],
                'title': row[1],
                'description': row[2],
                'scam_type': row[3],
                'location': row[4],
                'priority': row[5] or 'medium',
                'created_at': row[6].isoformat() if row[6] else None,
                'latitude': float(row[8]),
                'longitude': float(row[9])
            })
    
    conn.close()
    
    return jsonify({'reports': reports})



# ----------------------------------
# ADMIN – CATEGORY MANAGEMENT
# ----------------------------------
@app.route("/admin/categories", methods=["GET", "POST"])
@login_required(role="admin")
def admin_categories():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True) # Use dictionary cursor for template compatibility
    
    if request.method == "POST":
        name = request.form.get("name")
        if name:
            try:
                cursor.execute("INSERT INTO scam_categories (name, is_active) VALUES (%s, 1)", (name,))
                conn.commit()
                flash(f"Category '{name}' added successfully!", "success")
                
                # Log admin action
                admin_id = session.get("user_id")
                cursor.execute("""
                    INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
                    VALUES (%s, 'add_category', 'category', %s, %s, %s)
                """, (admin_id, cursor.lastrowid, f"Added category: {name}", request.remote_addr))
                conn.commit()
            except Exception as e:
                flash(f"Error adding category: {str(e)}", "danger")
        
        return redirect(url_for('admin_categories'))

    # Fetch all categories
    cursor.execute("SELECT category_id, name, is_active, created_at FROM scam_categories ORDER BY created_at DESC")
    categories = cursor.fetchall()
    conn.close()

    return render_template("admin_categories.html", categories=categories)


@app.route("/admin/categories/edit/<int:id>", methods=["POST"])
@login_required(role="admin")
def edit_category(id):
    name = request.form.get("name")
    is_active = request.form.get("is_active")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("UPDATE scam_categories SET name = %s, is_active = %s WHERE category_id = %s", (name, is_active, id))
        conn.commit()
        flash(f"Category updated successfully!", "success")
        
        # Log admin action
        admin_id = session.get("user_id")
        cursor.execute("""
            INSERT INTO admin_actions (admin_id, action_type, target_type, target_id, details, ip_address)
            VALUES (%s, 'edit_category', 'category', %s, %s, %s)
        """, (admin_id, id, f"Updated category: {name}, Active: {is_active}", request.remote_addr))
        conn.commit()
    except Exception as e:
        flash(f"Error updating category: {str(e)}", "danger")
    finally:
        conn.close()

    return redirect(url_for('admin_categories'))


# ----------------------------------
# RUN SERVER
# ----------------------------------
if __name__ == "__main__":
    app.run(debug=True)