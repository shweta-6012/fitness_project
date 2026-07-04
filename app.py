from flask import Flask, render_template, request, redirect, session, url_for, jsonify
import psycopg2
from dotenv import load_dotenv
import os
from bmi import calculate_bmi
from ai_module import generate_plan
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from flask import send_file
import io

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY") or "fallback_secret_123"
   # DEBUG
# ---------------- DATABASE CONNECTION ----------------
def get_db_connection():
    try:
        conn = psycopg2.connect(
            dbname="gym_db",
            user="postgres",
            password="Ron##235",
            host="localhost",
            port="5432"
        )
        return conn
    except Exception as e:
        
        return None


# ---------------- ROUTES ----------------

# Landing Page
@app.route('/')
def index():
    return render_template('index.html')


# Auth Page
@app.route('/auth')
def auth():
    return render_template('auth.html')


# ---------------- SIGNUP ----------------
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    

    if request.method == 'POST':
        print("FORM DATA:", request.form)

        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')

        if not name or not email or not password:
            return " Missing fields"

        try:
            conn = get_db_connection()
            if not conn:
                return " DB connection failed"

            cur = conn.cursor()

            cur.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, password)
            )

            conn.commit()
            cur.close()
            conn.close()


            return redirect(url_for('auth'))

        except Exception as e:
            print(" SIGNUP ERROR:", e)
            return f"Signup Error: {e}"

    return "Signup Page (POST only)"


@app.route('/login', methods=['POST'])
def login():
    
    email = request.form.get('email').strip()
    password = request.form.get('password').strip()

    conn = get_db_connection()
    cur = conn.cursor()

    # Get user by email only
    cur.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cur.fetchone()

    cur.close()
    conn.close()

    

    if user:
        db_password = user[3]   # password column
        

        if db_password == password:
            session['user'] = email
            
            return redirect(url_for('dashboard'))
        else:
            
            return "Wrong password"
    else:
        
        return "User not found"


# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/auth')

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT name, email FROM users WHERE email=%s", (session['user'],))
    user = cur.fetchone()

    

    cur.close()
    conn.close()

    if user:
        name = user[0]
        email = user[1]
    else:
        name = "User"
        email = session['user']

    

    return render_template('dashboard.html', name=name, email=email)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))

@app.route('/generate', methods=['POST'])
def generate():
    if 'user' not in session:
        return jsonify({"error": "Unauthorized"})

    try:
        data = request.get_json()

        height = float(data['height'])
        weight = float(data['weight'])
        age = int(data['age'])
        goal = data['goal']
        intensity = data['intensity']

        #  BMI
        bmi = calculate_bmi(height, weight)

        #  AI PLAN
        plan = generate_plan(height, weight, age, goal, intensity)

        #  SAVE TO DB
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO history (email, height, weight, age, goal, intensity, bmi, plan)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            session['user'],
            height,
            weight,
            age,
            goal,
            intensity,
            bmi,
            plan
        ))

        conn.commit()
        cur.close()
        conn.close()

        return jsonify({
            "bmi": bmi,
            "plan": plan
        })

    except Exception as e:
       
        return jsonify({"error": str(e)})

@app.route('/download-pdf')
def download_pdf():
    if 'user' not in session:
        return "Unauthorized"

    conn = get_db_connection()
    cur = conn.cursor()

    # get latest plan
    cur.execute("""
        SELECT bmi, plan 
        FROM history 
        WHERE email=%s 
        ORDER BY created_at DESC 
        LIMIT 1
    """, (session['user'],))

    record = cur.fetchone()

    cur.close()
    conn.close()

    if not record:
        return "No data found"

    bmi, plan = record

    # create PDF in memory
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)

    styles = getSampleStyleSheet()

    content = []

    content.append(Paragraph("SmartRep AI Fitness Plan", styles['Title']))
    content.append(Spacer(1, 20))

    content.append(Paragraph(f"<b>BMI:</b> {bmi}", styles['Normal']))
    content.append(Spacer(1, 15))

    # convert plan text into paragraphs
    for line in plan.split("\n"):
        content.append(Paragraph(line, styles['Normal']))
        content.append(Spacer(1, 10))

    doc.build(content)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="fitness_plan.pdf",
        mimetype='application/pdf'
    )

@app.route('/about')
def about():
    return render_template('about.html')


# ---------------- RUN ----------------
if __name__ == '__main__':
       # DEBUG
    app.run(debug=True) 

    