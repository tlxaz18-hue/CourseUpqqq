import os
import json
import urllib.request
import urllib.error
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
from database import init_db, get_db

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "courseup-local-development-key-change-before-deploy")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)
app.config["ANTHROPIC_API_KEY"] = os.environ.get("ANTHROPIC_API_KEY", "")
app.config["ANTHROPIC_MODEL"] = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")

init_db()

# Career profiles use a consistent 0-100 skill scale. The matching score is
# a transparent weighted comparison, not a claim of psychometric diagnosis.
CAREER_PROFILES = [
    {"key":"software_developer","name":"Software Developer","description":"พัฒนาเว็บไซต์ แอปพลิเคชัน และซอฟต์แวร์","skills":{"programming":95,"data":55,"design":45,"security":55,"communication":65},"interests":["technology","problem_solving","building"]},
    {"key":"data_analyst","name":"Data Analyst","description":"วิเคราะห์ข้อมูล สร้างรายงาน และสรุปข้อมูลเพื่อการตัดสินใจ","skills":{"programming":65,"data":95,"design":45,"security":35,"communication":80},"interests":["data","problem_solving","business"]},
    {"key":"ux_ui_designer","name":"UX/UI Designer","description":"ออกแบบประสบการณ์ผู้ใช้และส่วนติดต่อของผลิตภัณฑ์ดิจิทัล","skills":{"programming":35,"data":45,"design":95,"security":25,"communication":80},"interests":["design","creativity","people"]},
    {"key":"cybersecurity","name":"Cybersecurity Specialist","description":"ดูแลความปลอดภัยระบบ เครือข่าย และข้อมูล","skills":{"programming":65,"data":45,"design":20,"security":95,"communication":60},"interests":["technology","security","problem_solving"]},
    {"key":"ai_engineer","name":"AI / Machine Learning Engineer","description":"พัฒนาโมเดล AI และระบบเรียนรู้ของเครื่อง","skills":{"programming":90,"data":90,"design":30,"security":40,"communication":55},"interests":["technology","data","problem_solving","research"]},
]
SKILL_LABELS = {"programming":"การเขียนโปรแกรม","data":"การวิเคราะห์ข้อมูล","design":"การออกแบบ","security":"ความปลอดภัยไซเบอร์","communication":"การสื่อสาร"}
CAREER_ROADMAPS = {
    "software_developer": [("เดือนที่ 1","ทบทวนพื้นฐานการเขียนโปรแกรมและตรรกะ","ทำแบบฝึกหัดเขียนโปรแกรมขนาดเล็ก"),("เดือนที่ 2","เรียนรู้การพัฒนาเว็บและฐานข้อมูล","สร้างเว็บแอป CRUD ขนาดเล็ก"),("เดือนที่ 3","ฝึกใช้ Git และการทดสอบโปรแกรม","เผยแพร่ผลงานตัวอย่าง 1 ชิ้น"),("เดือนที่ 4","สร้าง Portfolio และเตรียมสมัครงาน","รวบรวมโค้ดและอธิบายผลงาน")],
    "data_analyst": [("เดือนที่ 1","ฝึก Excel และพื้นฐานสถิติ","สรุปข้อมูลจากชุดข้อมูลตัวอย่าง"),("เดือนที่ 2","เรียนรู้ SQL และการจัดการข้อมูล","เขียนคำสั่ง query เพื่อวิเคราะห์ข้อมูล"),("เดือนที่ 3","เรียนรู้เครื่องมือ Data Visualization","สร้าง Dashboard จากข้อมูลจริง"),("เดือนที่ 4","ทำโครงงานวิเคราะห์ข้อมูล","นำเสนอข้อค้นพบและข้อเสนอแนะ")],
    "ux_ui_designer": [("เดือนที่ 1","เรียนรู้หลัก UX และการออกแบบที่ยึดผู้ใช้","วิเคราะห์ปัญหาจากแอปที่ใช้อยู่"),("เดือนที่ 2","ฝึกทำ Wireframe และ Prototype","ออกแบบหน้าจอของแอปตัวอย่าง"),("เดือนที่ 3","ทดลองใช้งานและปรับปรุงแบบ","เก็บความคิดเห็นผู้ใช้ 3–5 คน"),("เดือนที่ 4","จัดทำ Portfolio งานออกแบบ","นำเสนอเหตุผลและกระบวนการออกแบบ")],
    "cybersecurity": [("เดือนที่ 1","เรียนรู้พื้นฐานเครือข่ายและระบบปฏิบัติการ","ทำความเข้าใจ TCP/IP และ Linux เบื้องต้น"),("เดือนที่ 2","ศึกษาหลักการรักษาความปลอดภัย","ฝึกในห้องทดลองที่ได้รับอนุญาต"),("เดือนที่ 3","เรียนรู้การตรวจสอบ log และความเสี่ยง","จัดทำรายงานการประเมินความเสี่ยงตัวอย่าง"),("เดือนที่ 4","ทบทวนแนวปฏิบัติและทำ Portfolio","สรุปผลการทดลองใน Lab ที่ปลอดภัย")],
    "ai_engineer": [("เดือนที่ 1","ทบทวน Python และคณิตศาสตร์พื้นฐาน","ทำแบบฝึกหัดจัดการข้อมูล"),("เดือนที่ 2","เรียนรู้สถิติและ Machine Learning เบื้องต้น","ทดลองสร้างโมเดลพื้นฐาน"),("เดือนที่ 3","ฝึกประเมินโมเดลและจัดการข้อมูล","เปรียบเทียบผลโมเดลด้วยชุดทดสอบ"),("เดือนที่ 4","ทำโครงงาน AI ขนาดเล็ก","จัดทำเอกสารและอธิบายข้อจำกัด")],
}
INTEREST_LABELS = {"technology":"เทคโนโลยี","data":"ข้อมูลและสถิติ","design":"การออกแบบ","creativity":"ความคิดสร้างสรรค์","problem_solving":"การแก้ปัญหา","security":"ความปลอดภัย","business":"ธุรกิจ","people":"การทำงานกับผู้คน","building":"การสร้างผลิตภัณฑ์","research":"การวิจัย"}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("กรุณาเข้าสู่ระบบก่อน", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id") or session.get("role") != "admin":
            flash("หน้านี้สำหรับผู้ดูแลระบบเท่านั้น", "danger")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {"current_user": session.get("username"), "current_role": session.get("role")}

@app.route("/")
def home():
    db = get_db()
    courses = db.execute("SELECT * FROM courses ORDER BY id DESC LIMIT 6").fetchall()
    count = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
    category_count = db.execute("SELECT COUNT(DISTINCT category) FROM courses WHERE category != ''").fetchone()[0]
    return render_template("index.html", courses=courses, course_count=count, category_count=category_count)

@app.route("/courses")
def courses():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    db = get_db()
    sql = "SELECT * FROM courses WHERE 1=1"
    params = []
    if q:
        sql += " AND (title LIKE ? OR description LIKE ? OR category LIKE ? OR audience LIKE ? OR syllabus LIKE ?)"
        params += [f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%"]
    if category:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY title"
    rows = db.execute(sql, params).fetchall()
    categories = db.execute("SELECT DISTINCT category FROM courses WHERE category != '' ORDER BY category").fetchall()
    return render_template("courses.html", courses=rows, categories=categories, q=q, selected_category=category)

@app.route("/courses/<int:course_id>")
def course_detail(course_id):
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id=?", (course_id,)).fetchone()
    if not course:
        flash("ไม่พบหลักสูตรที่ต้องการ", "warning")
        return redirect(url_for("courses"))
    saved = False
    if session.get("user_id"):
        saved = db.execute("SELECT 1 FROM favorites WHERE user_id=? AND course_id=?",
                           (session["user_id"], course_id)).fetchone() is not None
    return render_template("course_detail.html", course=course, saved=saved)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 8:
            flash("กรอกข้อมูลให้ครบ และรหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร", "danger")
            return render_template("register.html")
        db = get_db()
        try:
            db.execute("INSERT INTO users(username,email,password_hash,role) VALUES(?,?,?,'user')",
                       (username, email, generate_password_hash(password)))
            db.commit()
            flash("สมัครสมาชิกสำเร็จ กรุณาเข้าสู่ระบบ", "success")
            return redirect(url_for("login"))
        except Exception:
            flash("ชื่อผู้ใช้หรืออีเมลนี้ถูกใช้แล้ว", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["id"], username=user["username"], role=user["role"])
            return redirect(url_for("admin_dashboard" if user["role"] == "admin" else "profile"))
        flash("อีเมลหรือรหัสผ่านไม่ถูกต้อง", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("ออกจากระบบแล้ว", "success")
    return redirect(url_for("home"))

@app.route("/profile")
@login_required
def profile():
    db = get_db()
    user = db.execute("SELECT id,username,email,created_at FROM users WHERE id=?",
                      (session["user_id"],)).fetchone()
    return render_template("profile.html", user=user)

@app.route("/favorites")
@login_required
def favorites():
    db = get_db()
    rows = db.execute("""SELECT c.* FROM courses c JOIN favorites f ON c.id=f.course_id
                         WHERE f.user_id=? ORDER BY f.created_at DESC""",
                      (session["user_id"],)).fetchall()
    return render_template("favorites.html", courses=rows)

@app.post("/favorites/toggle/<int:course_id>")
@login_required
def toggle_favorite(course_id):
    db = get_db()
    exists = db.execute("SELECT 1 FROM favorites WHERE user_id=? AND course_id=?",
                        (session["user_id"], course_id)).fetchone()
    if exists:
        db.execute("DELETE FROM favorites WHERE user_id=? AND course_id=?", (session["user_id"], course_id))
    else:
        db.execute("INSERT OR IGNORE INTO favorites(user_id,course_id) VALUES(?,?)",
                   (session["user_id"], course_id))
    db.commit()
    return redirect(request.referrer or url_for("courses"))

@app.route("/chat")
@login_required
def chat_page():
    return render_template("chat.html", chatbot_connected=bool(app.config["ANTHROPIC_API_KEY"]))


def find_relevant_courses(db, question, limit=10):
    """Retrieve course records from the site's own catalog for grounded answers."""
    words = [w.strip(" ?!.,:;()[]{}\"'ๆ") for w in question.split()]
    words = [w for w in words if len(w) >= 2][:8]
    fields = ("title", "category", "description", "objectives", "audience", "prerequisites", "requirements", "syllabus")
    if not words:
        rows = db.execute("SELECT * FROM courses ORDER BY title LIMIT ?", (limit,)).fetchall()
    else:
        clauses, params = [], []
        for word in words:
            clauses.append("(" + " OR ".join(f"{field} LIKE ?" for field in fields) + ")")
            params.extend([f"%{word}%"] * len(fields))
        sql = "SELECT * FROM courses WHERE " + " OR ".join(clauses) + " ORDER BY title LIMIT ?"
        params.append(limit)
        rows = db.execute(sql, params).fetchall()
        if not rows:
            rows = db.execute("SELECT * FROM courses ORDER BY title LIMIT ?", (min(limit, 5),)).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/chat")
@login_required
def chat_proxy():
    api_key = app.config.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return jsonify({"ok": False, "message": "ยังไม่ได้ตั้งค่า ANTHROPIC_API_KEY กรุณาเพิ่ม API Key ในไฟล์ .env แล้วเริ่มเซิร์ฟเวอร์ใหม่"}), 503

    payload = request.get_json(silent=True) or {}
    messages = payload.get("messages", [])
    if not isinstance(messages, list) or not messages:
        return jsonify({"ok": False, "message": "กรุณาพิมพ์คำถามก่อนส่ง"}), 400

    # Keep only the latest turns and accept plain text from the client.
    safe_messages = []
    for item in messages[-12:]:
        if not isinstance(item, dict) or item.get("role") not in ("user", "assistant"):
            continue
        content = item.get("content", "")
        if isinstance(content, str) and content.strip():
            safe_messages.append({"role": item["role"], "content": content.strip()[:4000]})
    if not safe_messages or safe_messages[-1]["role"] != "user":
        return jsonify({"ok": False, "message": "รูปแบบประวัติการสนทนาไม่ถูกต้อง"}), 400

    question = safe_messages[-1]["content"]
    db = get_db()
    courses = find_relevant_courses(db, question)
    course_context = "\n\n".join(
        "หลักสูตร: {title}\nหมวดหมู่: {category}\nรายละเอียด: {description}\nวัตถุประสงค์: {objectives}\nเหมาะสำหรับ: {audience}\nพื้นฐาน: {prerequisites}\nข้อกำหนด: {requirements}\nหัวข้ออบรม: {syllabus}\nระยะเวลา: {duration}\nราคา: {price}".format(**{k: (c.get(k) or "-") for k in ("title", "category", "description", "objectives", "audience", "prerequisites", "requirements", "syllabus", "duration", "price")})
        for c in courses
    ) or "ไม่พบข้อมูลหลักสูตรที่ตรงกับคำถามในฐานข้อมูล"

    system_prompt = (
        "คุณคือ CourseUp Assistant ผู้ช่วยแนะนำหลักสูตรอบรมของเว็บไซต์ CourseUp ตอบภาษาไทยสุภาพ กระชับ และเป็นมิตร "
        "ใช้ข้อมูลหลักสูตรจากฐานข้อมูลที่แนบมาเป็นแหล่งข้อมูลหลัก ห้ามแต่งชื่อหลักสูตร ราคา ระยะเวลา หรือรายละเอียดที่ไม่มีในข้อมูล "
        "ถ้าข้อมูลไม่พอให้บอกตรง ๆ และแนะนำให้ผู้ใช้เปิดหน้ารายละเอียดหลักสูตรหรือสอบถามผู้จัดอบรม "
        "หากถามเรื่องทั่วไปสามารถตอบได้ แต่ควรเชื่อมโยงกลับมาที่การเรียนรู้เมื่อเหมาะสม "
        "ข้อมูลหลักสูตรที่ค้นพบจาก CourseUp:\n" + course_context
    )
    body = json.dumps({
        "model": app.config["ANTHROPIC_MODEL"],
        "max_tokens": 1200,
        "system": system_prompt,
        "messages": safe_messages,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
        answer = "\n".join(block.get("text", "") for block in result.get("content", []) if block.get("type") == "text").strip()
        if not answer:
            raise ValueError("Claude returned an empty response")
        return jsonify({"ok": True, "reply": answer})
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            detail = ""
        app.logger.warning("Anthropic API returned HTTP %s: %s", exc.code, detail)
        if exc.code == 401:
            message = "API Key ไม่ถูกต้อง กรุณาตรวจสอบ ANTHROPIC_API_KEY"
        elif exc.code == 429:
            message = "มีคำขอจำนวนมากหรือเครดิต API ไม่เพียงพอ กรุณาลองใหม่ภายหลัง"
        elif exc.code == 400:
            message = "Claude ปฏิเสธรูปแบบคำขอ กรุณาตรวจสอบชื่อโมเดลและการตั้งค่า API"
        else:
            message = "เชื่อมต่อ Claude ไม่สำเร็จ (HTTP {})".format(exc.code)
        return jsonify({"ok": False, "message": message}), 502
    except (urllib.error.URLError, TimeoutError):
        return jsonify({"ok": False, "message": "ติดต่อ Claude ไม่สำเร็จ กรุณาตรวจสอบอินเทอร์เน็ตแล้วลองใหม่"}), 502
    except Exception:
        app.logger.exception("Unexpected chatbot error")
        return jsonify({"ok": False, "message": "เกิดข้อผิดพลาดภายในระบบแชทบอท"}), 500


def generate_career_summary(skills, interests, ranked, goal):
    """Ask Claude for a short interpretation; the score itself stays reproducible."""
    api_key = app.config.get("ANTHROPIC_API_KEY", "").strip()
    top = ranked[0]
    fallback = (f"จากคะแนนทักษะและความสนใจ ระบบจัดอันดับ {top['name']} เป็นอาชีพที่มีความสอดคล้องสูงสุด "
                f"คุณควรพัฒนาทักษะ {', '.join(x['label'] for x in top['gaps'] if x['gap'] > 0) or 'ทักษะเฉพาะทาง'} "
                "เพิ่มเติม ทั้งนี้ผลลัพธ์เป็นแนวทางเบื้องต้น ควรทดลองเรียนและสำรวจลักษณะงานจริงประกอบการตัดสินใจ")
    if not api_key:
        return fallback
    prompt = {
        "goal": goal,
        "skills_percent": {SKILL_LABELS[k]: v for k, v in skills.items()},
        "interests": [INTEREST_LABELS.get(x, x) for x in interests],
        "ranked_careers": [{"name":x["name"],"match_score":x["score"],"skill_gaps":x["gaps"]} for x in ranked[:3]],
    }
    body = json.dumps({"model": app.config["ANTHROPIC_MODEL"], "max_tokens": 450,
        "system": "คุณเป็นผู้ช่วยแนะแนวอาชีพของ CourseUp ตอบภาษาไทย 1 ย่อหน้าอย่างระมัดระวัง อธิบายแนวโน้มจากข้อมูลที่ให้เท่านั้น ห้ามอ้างว่าเป็นการวินิจฉัยหรือรับประกันความสำเร็จ ห้ามเปลี่ยนคะแนนหรือจัดอันดับอาชีพ และระบุว่าคะแนนเป็นการจับคู่เบื้องต้น",
        "messages": [{"role":"user","content":"ช่วยอธิบายผลประเมินนี้อย่างเข้าใจง่าย: " + json.dumps(prompt,ensure_ascii=False)}]}).encode("utf-8")
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body,
        headers={"content-type":"application/json","x-api-key":api_key,"anthropic-version":"2023-06-01"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        answer = "\n".join(x.get("text","") for x in result.get("content",[]) if x.get("type")=="text").strip()
        return answer[:1800] if answer else fallback
    except Exception:
        app.logger.exception("Career summary AI unavailable; using deterministic explanation")
        return fallback


@app.route("/career", methods=["GET", "POST"])
@login_required
def career_navigator():
    if request.method == "POST":
        goal = request.form.get("goal", "").strip()[:160]
        skills = {}
        for key in SKILL_LABELS:
            try:
                skills[key] = max(1, min(5, int(request.form.get("skill_" + key, "3")))) * 20
            except (TypeError, ValueError):
                skills[key] = 60
        interests = [x for x in request.form.getlist("interests") if x in INTEREST_LABELS]
        if len(interests) < 1:
            flash("กรุณาเลือกความสนใจอย่างน้อย 1 ด้าน", "warning")
            return render_template("career.html", skill_labels=SKILL_LABELS, interest_labels=INTEREST_LABELS, form_goal=goal)
        ranked = []
        for profile in CAREER_PROFILES:
            skill_score = sum(100 - abs(skills[k] - profile["skills"][k]) for k in SKILL_LABELS) / len(SKILL_LABELS)
            matched = len(set(interests) & set(profile["interests"]))
            interest_score = matched / max(1, len(set(interests) | set(profile["interests"]))) * 100
            score = round(skill_score * 0.7 + interest_score * 0.3)
            gaps = [{"key":k,"label":SKILL_LABELS[k],"current":skills[k],"target":profile["skills"][k],"gap":max(0,profile["skills"][k]-skills[k])} for k in SKILL_LABELS]
            gaps.sort(key=lambda x:x["gap"], reverse=True)
            ranked.append({"key":profile["key"],"name":profile["name"],"description":profile["description"],"score":score,"gaps":gaps[:3]})
        ranked.sort(key=lambda x:x["score"], reverse=True)
        ai_summary = generate_career_summary(skills, interests, ranked, goal)
        db = get_db()
        cur = db.execute("""INSERT INTO career_assessments(user_id,goal,skills_json,interests_json,results_json,ai_summary)
                            VALUES(?,?,?,?,?,?)""",
                         (session["user_id"], goal, json.dumps(skills,ensure_ascii=False),
                          json.dumps(interests,ensure_ascii=False), json.dumps(ranked,ensure_ascii=False), ai_summary))
        db.commit()
        return redirect(url_for("career_result", assessment_id=cur.lastrowid))
    return render_template("career.html", skill_labels=SKILL_LABELS, interest_labels=INTEREST_LABELS, form_goal="")

@app.route("/career/result/<int:assessment_id>")
@login_required
def career_result(assessment_id):
    db = get_db()
    row = db.execute("SELECT * FROM career_assessments WHERE id=? AND user_id=?",
                     (assessment_id, session["user_id"])).fetchone()
    if not row:
        abort(404)
    skills = json.loads(row["skills_json"])
    interests = json.loads(row["interests_json"])
    results = json.loads(row["results_json"])
    top = results[0]
    # Retrieve actual catalog items using profile-related terms; show only records in DB.
    terms = {
        "software_developer":["Python","โปรแกรม","Web","JavaScript"],
        "data_analyst":["Data","ข้อมูล","Excel","Power BI","SQL"],
        "ux_ui_designer":["UX","UI","Design","ออกแบบ"],
        "cybersecurity":["Cybersecurity","Security","ความปลอดภัย","Network"],
        "ai_engineer":["AI","Machine Learning","Python","Data"],
    }.get(top["key"], [])
    clauses, params = [], []
    for term in terms:
        clauses.append("(title LIKE ? OR category LIKE ? OR description LIKE ? OR syllabus LIKE ?)")
        params.extend([f"%{term}%"]*4)
    courses = db.execute("SELECT * FROM courses WHERE " + " OR ".join(clauses) + " ORDER BY title LIMIT 6", params).fetchall() if clauses else []
    return render_template("career_result.html", assessment=row, skills=skills, skill_labels=SKILL_LABELS,
                           interests=[INTEREST_LABELS.get(x,x) for x in interests], results=results,
                           top=top, courses=courses, ai_summary=row["ai_summary"],
                           roadmap=CAREER_ROADMAPS.get(top["key"], []))

@app.route("/career/history")
@login_required
def career_history():
    db = get_db()
    rows = db.execute("SELECT id,goal,created_at FROM career_assessments WHERE user_id=? ORDER BY id DESC",
                      (session["user_id"],)).fetchall()
    return render_template("career_history.html", assessments=rows)

@app.route("/learning-progress")
@login_required
def learning_progress():
    db = get_db()
    rows = db.execute("""SELECT lp.*, c.title, c.category, c.duration FROM learning_progress lp
                         JOIN courses c ON c.id=lp.course_id WHERE lp.user_id=?
                         ORDER BY CASE lp.status WHEN 'in_progress' THEN 0 WHEN 'planned' THEN 1 ELSE 2 END, lp.updated_at DESC""",
                      (session["user_id"],)).fetchall()
    total = len(rows)
    completed = sum(1 for r in rows if r["status"] == "completed")
    overall = round(sum(r["progress"] for r in rows)/total) if total else 0
    return render_template("learning_progress.html", items=rows, total=total, completed=completed, overall=overall)

@app.post("/learning-progress/add/<int:course_id>")
@login_required
def add_learning_progress(course_id):
    db = get_db()
    exists = db.execute("SELECT id FROM courses WHERE id=?", (course_id,)).fetchone()
    if not exists:
        abort(404)
    db.execute("""INSERT OR IGNORE INTO learning_progress(user_id,course_id,status,progress)
                  VALUES(?,?,'planned',0)""", (session["user_id"],course_id))
    db.commit()
    flash("เพิ่มหลักสูตรในแผนการเรียนแล้ว", "success")
    return redirect(request.referrer or url_for("learning_progress"))

@app.post("/learning-progress/update/<int:item_id>")
@login_required
def update_learning_progress(item_id):
    status = request.form.get("status", "planned")
    if status not in ("planned","in_progress","completed"):
        abort(400)
    try:
        progress = max(0,min(100,int(request.form.get("progress","0"))))
    except ValueError:
        progress = 0
    if status == "completed":
        progress = 100
    if status == "planned":
        progress = min(progress, 99)
    db = get_db()
    item = db.execute("SELECT id FROM learning_progress WHERE id=? AND user_id=?",
                      (item_id,session["user_id"])).fetchone()
    if not item:
        abort(404)
    db.execute("""UPDATE learning_progress SET status=?,progress=?,
                  started_at=CASE WHEN ?='in_progress' AND started_at IS NULL THEN CURRENT_TIMESTAMP ELSE started_at END,
                  completed_at=CASE WHEN ?='completed' THEN CURRENT_TIMESTAMP WHEN ?!='completed' THEN NULL ELSE completed_at END,
                  updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?""",
               (status,progress,status,status,status,item_id,session["user_id"]))
    db.commit()
    flash("อัปเดตความก้าวหน้าแล้ว","success")
    return redirect(url_for("learning_progress"))

@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0],
        "courses": db.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
        "favorites": db.execute("SELECT COUNT(*) FROM favorites").fetchone()[0],
        "assessments": db.execute("SELECT COUNT(*) FROM career_assessments").fetchone()[0],
        "learning_items": db.execute("SELECT COUNT(*) FROM learning_progress").fetchone()[0],
    }
    return render_template("admin/dashboard.html", stats=stats, chatbot_connected=bool(app.config.get("ANTHROPIC_API_KEY")))

@app.route("/admin/courses", methods=["GET", "POST"])
@admin_required
def admin_courses():
    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        duration = request.form.get("duration", "").strip()
        price = request.form.get("price", "").strip()
        if title:
            db.execute("INSERT INTO courses(title,category,description,duration,price) VALUES(?,?,?,?,?)",
                       (title, category, description, duration, price))
            db.commit()
            flash("เพิ่มหลักสูตรแล้ว", "success")
        return redirect(url_for("admin_courses"))
    rows = db.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
    return render_template("admin/courses.html", courses=rows)

@app.post("/admin/courses/delete/<int:course_id>")
@admin_required
def delete_course(course_id):
    db = get_db()
    db.execute("DELETE FROM favorites WHERE course_id=?", (course_id,))
    db.execute("DELETE FROM courses WHERE id=?", (course_id,))
    db.commit()
    flash("ลบหลักสูตรแล้ว", "success")
    return redirect(url_for("admin_courses"))

@app.route("/admin/users")
@admin_required
def admin_users():
    db = get_db()
    users = db.execute("SELECT id,username,email,role,created_at FROM users ORDER BY id DESC").fetchall()
    return render_template("admin/users.html", users=users)

@app.route("/admin/reports")
@admin_required
def admin_reports():
    db = get_db()
    popular = db.execute("""SELECT c.title, COUNT(f.id) AS total FROM courses c
                            LEFT JOIN favorites f ON c.id=f.course_id
                            GROUP BY c.id ORDER BY total DESC LIMIT 8""").fetchall()
    assessment_rows = db.execute("SELECT results_json FROM career_assessments").fetchall()
    career_counts = {}
    for item in assessment_rows:
        try:
            ranked = json.loads(item["results_json"])
            if ranked:
                name = ranked[0].get("name", "ไม่ระบุ")
                career_counts[name] = career_counts.get(name, 0) + 1
        except (TypeError, ValueError, AttributeError):
            continue
    top_careers = sorted(career_counts.items(), key=lambda x: x[1], reverse=True)[:8]
    return render_template("admin/reports.html", popular=popular, top_careers=top_careers,
                           assessment_count=len(assessment_rows))

@app.route("/health")
def health():
    return jsonify({"status": "ok", "website": "courseup", "chatbot": "connected" if app.config.get("ANTHROPIC_API_KEY") else "api-key-missing"})

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
