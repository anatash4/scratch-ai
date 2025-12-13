
import gradio as gr
import csv
import os
import random
import string
import json
from utils.teacher_login import check_teacher_login


try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# ====== מורים התחלתיים (אפשר להחליף דרך קובץ CSV באדמין) ======
INITIAL_TEACHERS = {
    "teacher1": {"password": "1234", "display_name": "רותם"},
    "teacher2": {"password": "abcd", "display_name": "מורה נוסף"},
}

# ====== אדמינים (קבועים בקוד) ======
ADMINS = {
    "admin1": {"password": "admin123", "display_name": "מנהל מערכת"},
}

# ====== קטגוריות המחוון ======
CATEGORY_LABELS = [
    "Computational Thinking & Logic (תכנות / חשיבה חישובית)",
    "Creativity (יצירתיות)",
    "Storytelling (סטוריטלינג)",
    "Social Impact (השפעה חברתית)",
]

# ====== תתי-קריטריונים בכל קטגוריה ======
SUB_ASPECTS = {
    "Computational Thinking & Logic (תכנות / חשיבה חישובית)": [
        "שימוש בלולאות",
        "שימוש בתנאים",
        "שימוש במשתנים",
        "מבנה קוד מסודר",
    ],
    "Creativity (יצירתיות)": [
        "עיצוב דמויות",
        "עיצוב רקעים",
        "רעיון מקורי",
    ],
    "Storytelling (סטוריטלינג)": [
        "עלילה ברורה",
        "קצב נכון",
        "דיאלוגים/טקסטים",
    ],
    "Social Impact (השפעה חברתית)": [
        "מסר ערכי/חינוכי",
        "מודעות חברתית",
        "עידוד אמפתיה",
    ],
}


def create_empty_submissions():
    return []


def create_empty_classes():
    return []


# --- יצירת קוד כיתה אקראי ---
def generate_class_code(existing_codes, length: int = 6) -> str:
    chars = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choice(chars) for _ in range(length))
        if code not in existing_codes:
            return code


# --- חישוב ציון אוטומטי מתוך רובריקה ותתי סעיפים שסומנו ---
def compute_grade_from_sub_scores(rubric: dict, sub_scores: dict) -> float:
    """
    rubric: {
      "categories": {cat -> weight%},
      "subcategories": {cat -> {sub_label -> weight%}}
    }
    sub_scores: {cat -> {sub_label -> bool}}
    מחזיר ציון בין 0 ל-100.
    """
    categories = rubric.get("categories", {}) or {}
    subcats = rubric.get("subcategories", {}) or {}
    total = 0.0

    for cat, cat_weight in categories.items():
        try:
            cat_w = float(cat_weight)
        except Exception:
            cat_w = 0.0

        subs = subcats.get(cat, {})
        if not subs:
            continue

        achieved = 0.0
        for sub_label, sub_w in subs.items():
            try:
                w = float(sub_w)
            except Exception:
                w = 0.0
            ok = (
                isinstance(sub_scores, dict)
                and sub_scores.get(cat, {})
                and sub_scores.get(cat, {}).get(sub_label, False)
            )
            if ok:
                achieved += w

        cat_contrib = (achieved / 100.0) * cat_w
        total += cat_contrib

    return round(total, 1)


# --- הגשת עבודה ע"י תלמיד/ה ---
def submit_project(
    student_name: str,
    scratch_url: str,
    class_code: str,
    submissions: list,
    teachers: dict,
    classes: list,
):
    student_name = (student_name or "").strip()
    assignment_name = "פרויקט Scratch"
    student_id = ""  # כרגע לא בשימוש
    scratch_url = (scratch_url or "").strip()
    class_code = (class_code or "").strip().upper()

    if not scratch_url or "scratch.mit.edu" not in scratch_url:
        return (
            "❌ ודאי שהזנת קישור תקין ל-Scratch (שכולל scratch.mit.edu).",
            submissions,
            [],
        )

    if not class_code:
        return "❌ חובה להזין קוד כיתה (Class Code).", submissions, []

    if not student_name:
        return "❌ חובה להזין שם תלמיד/ה.", submissions, []

    # למצוא את הכיתה לפי הקוד
    target_class = None
    for c in classes:
        if c.get("class_code", "").upper() == class_code:
            target_class = c
            break

    if target_class is None:
        return (
            "❌ קוד הכיתה לא נמצא במערכת. ודא/י שקיבלת מהמורה את הקוד הנכון.",
            submissions,
            [],
        )

    teacher_username = target_class.get("teacher_username")
    teacher_info = teachers.get(teacher_username, {})
    teacher_display = teacher_info.get("display_name", teacher_username or "מורה לא ידוע")

    # בדיקה אם השם כבר קיים באותה כיתה
    existing_for_student = [
        s for s in submissions
        if s.get("class_code", "").upper() == class_code
        and (s.get("student_name") or "").strip() == student_name
    ]

    if existing_for_student:
        msg = (
            f"⚠️ השם '{student_name}' כבר רשום במערכת עבור כיתה עם קוד {class_code}.\n"
            "אם זו/זה את – אין צורך להירשם שוב. אם זה תלמיד אחר, בחר/י שם אחר (להוסיף ספרה/אות)."
        )
        table_rows = [
            [
                s.get("class_name", ""),
                s.get("assignment_name", ""),
                s.get("scratch_url", ""),
                s.get("feedback", ""),
            ]
            for s in existing_for_student
        ]
        return msg, submissions, table_rows

    # שם חדש – מוסיפים הגשה
    submission = {
        "teacher_username": teacher_username,
        "teacher_display_name": teacher_display,
        "class_code": class_code,
        "class_name": target_class.get("class_name", ""),
        "student_name": student_name or "ללא שם",
        "student_id": student_id,
        "assignment_name": assignment_name or "משימה ללא שם",
        "scratch_url": scratch_url,
        "grade": None,
        "auto_grade": None,
        "grade_source": None,      # rubric_ai / teacher_override
        "feedback": None,
        "ai_comment": None,
        "feedback_source": None,   # ai / teacher_override
        "sub_scores": None,
        "grade_weights": None,
    }
    new_submissions = submissions + [submission]

    # כל ההגשות של אותו תלמיד בכיתה
    new_existing_for_student = [
        s for s in new_submissions
        if s.get("class_code", "").upper() == class_code
        and (s.get("student_name") or "").strip() == student_name
    ]
    table_rows = [
        [
            s.get("class_name", ""),
            s.get("assignment_name", ""),
            s.get("scratch_url", ""),
            s.get("feedback", ""),
        ]
        for s in new_existing_for_student
    ]

    msg = (
        f"✅ התלמיד/ה '{student_name}' נוסף/ה בהצלחה למערכת עבור כיתה {class_code}.\n"
        "למטה ניתן לראות את ההגשות וההערכות שלך."
    )
    return msg, new_submissions, table_rows


def build_submissions_table(submissions: list):
    if not submissions:
        return []
    columns = [
        "class_code",
        "class_name",
        "student_name",
        "student_id",
        "assignment_name",
        "scratch_url",
        "grade",
        "feedback",
    ]
    table = [[s.get(col, "") for col in columns] for s in submissions]
    return table


def build_student_choices_for_teacher(submissions: list, teacher_username: str):
    if not submissions or not teacher_username:
        return [], None
    choices = []
    for i, s in enumerate(submissions):
        if s.get("teacher_username") != teacher_username:
            continue
        label = f"{i} - {s.get('student_name','ללא שם')} - {s.get('assignment_name','משימה ללא שם')} (כיתה: {s.get('class_code','?')})"
        choices.append(label)
    if not choices:
        return [], None
    return choices, choices[0]


# --- התחברות מורה ---
# --- התחברות מורה ---
def login_teacher(username, password, current_state, teachers):
    """
    התחברות מורה:
    - במקום להשתמש ב-INITIAL_TEACHERS / teachers_state
      אנחנו בודקים מול Supabase דרך check_teacher_login.
    - אם ההתחברות מצליחה, נשמור ב-teacher_state גם את ה-id וגם את השם המלא.
    """
    if not username or not password:
        return (
            "❌ יש להזין שם משתמש וסיסמה.",
            current_state,
            gr.update(visible=True),
            gr.update(visible=False),
            "",
        )

    # קריאה לפונקציה מהשרת (Supabase)
    teacher = check_teacher_login(username, password)

    if teacher is None:
        # לא נמצא מורה / סיסמה שגויה
        return (
            "❌ שם משתמש או סיסמה שגויים.",
            current_state,
            gr.update(visible=True),
            gr.update(visible=False),
            "",
        )

    # צפוי לקבל משהו כמו: {'id': 1, 'full_name': 'רותם ...', 'password': '...'}
    display_name = teacher.get("full_name", username)

    # שים לב:
    # - username: ישמש אותנו בתור מזהה לוגי במערכת (כאן השתמשתי בשם המלא)
    # - teacher_id: מזהה מה-DB, למקרה שתרצה להשתמש בו בעתיד
    new_state = {
        "logged_in": True,
        "username": display_name,   # זה מה שנשתמש בו בכיתות/הגשות
        "teacher_id": teacher.get("id"),
        "display_name": display_name,
    }

    welcome = f"### שלום, {display_name}!"

    return (
        f"✅ שלום {display_name}! התחברת בהצלחה.",
        new_state,
        gr.update(visible=False),   # מסתיר את מסך ההתחברות
        gr.update(visible=True),    # מציג את מסך המורה
        welcome,
    )



# --- התחברות אדמין ---
def login_admin(username, password, current_state):
    admin = ADMINS.get(username)
    if not admin or admin["password"] != password:
        return "❌ שם משתמש או סיסמה לא נכונים.", current_state, gr.update(visible=True), gr.update(visible=False)
    new_state = {"logged_in": True, "username": username}
    return f"✅ שלום {admin['display_name']}! התחברת כאדמין.", new_state, gr.update(visible=False), gr.update(visible=True)


# --- שמירת הערה/ציון ידניים (שימוש פנימי אם תרצה) ---
def save_student_feedback_only(
    selected_student_label,
    teacher_feedback_text,
    manual_grade,
    submissions,
    teacher_state,
):
    if not teacher_state or not teacher_state.get("logged_in"):
        return (
            "❌ יש להתחבר כמורה לפני שמירת הערה/ציון.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=[], value=None),
        )
    teacher_username = teacher_state.get("username")

    if not submissions:
        return (
            "❌ אין הגשות עדיין.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=[], value=None),
        )

    if not selected_student_label:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        return (
            "❌ בחר/י תלמיד/ה מהרשימה.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=choices, value=value),
        )

    try:
        idx_str = selected_student_label.split(" - ")[0]
        idx = int(idx_str)
    except Exception:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        return (
            "❌ לא הצלחתי להבין את הבחירה. נסי לרענן את רשימת התלמידים.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=choices, value=value),
        )

    if idx < 0 or idx >= len(submissions):
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        return (
            "❌ אינדקס תלמיד/ה לא חוקי.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=choices, value=value),
        )

    old = submissions[idx]
    if old.get("teacher_username") != teacher_username:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        return (
            "❌ אי אפשר לעדכן הערה/ציון לתלמיד שאינו משויך אלייך.",
            submissions,
            build_submissions_table(submissions),
            gr.update(choices=choices, value=value),
        )

    new_grade = old.get("grade")
    new_grade_source = old.get("grade_source")
    override_grade = None
    if manual_grade is not None:
        try:
            override_grade = float(manual_grade)
        except Exception:
            override_grade = None

    if override_grade is not None:
        if new_grade is None or abs(override_grade - float(new_grade)) > 1e-6:
            new_grade = override_grade
            new_grade_source = "teacher_override"

    feedback_text = (teacher_feedback_text or "").strip()
    new_feedback = feedback_text if feedback_text else old.get("feedback")
    feedback_source = old.get("feedback_source")
    if feedback_text:
        feedback_source = "teacher_override"

    new_submissions = submissions.copy()
    new_submissions[idx] = {
        **old,
        "grade": new_grade,
        "grade_source": new_grade_source,
        "feedback": new_feedback,
        "feedback_source": feedback_source,
    }

    teacher_subs = [s for s in new_submissions if s.get("teacher_username") == teacher_username]
    table = build_submissions_table(teacher_subs)
    choices, value = build_student_choices_for_teacher(new_submissions, teacher_username)

    return (
        "✅ השינויים נשמרו (ציון/הערכה) לתלמיד/ה הנבחר/ת!",
        new_submissions,
        table,
        gr.update(choices=choices, value=value),
    )


# --- שמירת רובריקה לכיתה נבחרת ---
def save_class_rubric(selected_class_label, *args):
    """
    args = [cat_weights..., classes, teacher_state]
    """
    n_cat = len(CATEGORY_LABELS)
    if len(args) < n_cat + 2:
        return "❌ שגיאה פנימית בקריאת הנתונים.", gr.State()

    cat_values_raw = args[:n_cat]
    classes = args[n_cat]
    teacher_state = args[n_cat + 1]

    if not teacher_state or not teacher_state.get("logged_in"):
        return "❌ יש להתחבר כמורה לפני שמירת הרובריקה.", classes

    teacher_username = teacher_state.get("username")

    if not selected_class_label:
        return "❌ בחר/י כיתה מהרשימה לפני שמירת הרובריקה.", classes

    try:
        class_code = selected_class_label.split(" - ")[0].strip()
    except Exception:
        return "❌ לא הצלחתי להבין את בחירת הכיתה.", classes

    try:
        cat_values = [int(v) for v in cat_values_raw]
    except Exception:
        return "❌ כל ערכי האחוזים בקטגוריות צריכים להיות מספרים שלמים.", classes

    total_cat = sum(cat_values)
    if total_cat != 100:
        return f"❌ סכום האחוזים בקטגוריות הוא {total_cat}%, והוא צריך להיות בדיוק 100%.", classes

    # בניית הרובריקה (קטגוריות + תתי קטגוריות מחולקים שווה בשווה)
    category_weights = {cat: val for cat, val in zip(CATEGORY_LABELS, cat_values)}
    subcategory_weights = {}
    for cat in CATEGORY_LABELS:
        subs = SUB_ASPECTS[cat]
        if not subs:
            continue
        n_sub = len(subs)
        base = 100 // n_sub
        remainder = 100 - base * n_sub
        weights = {}
        for i, sub_label in enumerate(subs):
            w = base + (1 if i < remainder else 0)
            weights[sub_label] = w
        subcategory_weights[cat] = weights

    new_classes = []
    updated = False
    for c in classes:
        if (
            c.get("class_code") == class_code
            and c.get("teacher_username") == teacher_username
        ):
            new_c = {
                **c,
                "rubric": {
                    "categories": category_weights,
                    "subcategories": subcategory_weights,
                },
            }
            new_classes.append(new_c)
            updated = True
        else:
            new_classes.append(c)

    if not updated:
        return "❌ לא נמצאה כיתה מתאימה לעדכון הרובריקה.", classes

    return "✅ הרובריקה נשמרה לכיתה הנבחרת!", new_classes


# --- טעינת רובריקה קיימת ---
def load_rubric_for_class(selected_class_label, classes, teacher_state):
    n_cat = len(CATEGORY_LABELS)
    default_cat = [25] * n_cat

    if not teacher_state or not teacher_state.get("logged_in"):
        return default_cat

    if not selected_class_label:
        return default_cat

    teacher_username = teacher_state.get("username")

    try:
        class_code = selected_class_label.split(" - ")[0].strip()
    except Exception:
        return default_cat

    target_class = None
    for c in classes:
        if (
            c.get("class_code") == class_code
            and c.get("teacher_username") == teacher_username
        ):
            target_class = c
            break

    if not target_class:
        return default_cat

    rubric = target_class.get("rubric")
    if not rubric:
        return default_cat

    cat_weights = rubric.get("categories", {})

    out_cat = []
    for cat in CATEGORY_LABELS:
        out_cat.append(int(cat_weights.get(cat, 25)))

    return out_cat


# --- סטטיסטיקה לאדמין: ממוצע ציונים לכל מורה/כיתה ---
def build_teacher_class_grade_table(submissions, teachers):
    groups = {}
    for s in submissions:
        t_user = s.get("teacher_username")
        if not t_user:
            continue
        class_code = s.get("class_code") or ""
        class_name = s.get("class_name") or ""
        key = (t_user, class_code, class_name)
        rec = groups.setdefault(key, {"count": 0, "grades": []})
        rec["count"] += 1
        g = s.get("grade")
        try:
            if g is not None:
                rec["grades"].append(float(g))
        except Exception:
            pass

    rows = []
    for (t_user, class_code, class_name), rec in groups.items():
        count = rec["count"]
        if rec["grades"]:
            avg = sum(rec["grades"]) / len(rec["grades"])
            avg_str = f"{avg:.1f}"
        else:
            avg_str = "—"
        rows.append(
            [
                t_user,
                class_code,
                class_name,
                avg_str,
                count,
            ]
        )
    return rows


# --- סטטיסטיקה: כמה תלמידים הגישו מכל כיתה ---
def build_teacher_change_table(submissions, teachers):
    groups = {}
    for s in submissions:
        t_user = s.get("teacher_username")
        if not t_user:
            continue
        class_code = s.get("class_code") or ""
        class_name = s.get("class_name") or ""
        key = (t_user, class_code, class_name)
        rec = groups.setdefault(key, set())
        student_key = (s.get("student_id") or "").strip() or (s.get("student_name") or "").strip()
        if student_key:
            rec.add(student_key)

    rows = []
    for (t_user, class_code, class_name), students in groups.items():
        rows.append(
            [
                t_user,
                class_code,
                class_name,
                len(students),
            ]
        )
    return rows


def admin_stats(submissions, admin_state, teachers):
    if not admin_state or not admin_state.get("logged_in"):
        return [], []
    table1 = build_teacher_class_grade_table(submissions, teachers)
    table2 = build_teacher_change_table(submissions, teachers)
    return table1, table2


# --- העלאת קובץ מורים ע"י אדמין ---
def load_teachers(file_path, admin_state, current_teachers):
    if not admin_state or not admin_state.get("logged_in"):
        return "❌ יש להתחבר כאדמין כדי לטעון מורים.", current_teachers

    if file_path is None:
        return "❌ יש לבחור קובץ CSV קודם.", current_teachers

    try:
        if isinstance(file_path, list):
            file_path = file_path[0]

        if not os.path.exists(file_path):
            return "❌ הקובץ לא נמצא במערכת.", current_teachers

        new_teachers = {}
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                username = (row.get("username") or "").strip()
                password = (row.get("password") or "").strip()
                display_name = (row.get("display_name") or "").strip() or username
                if username and password:
                    new_teachers[username] = {
                        "password": password,
                        "display_name": display_name,
                    }

        if not new_teachers:
            return "❌ הקובץ לא הכיל מורים תקינים.", current_teachers

    except Exception as e:
        return f"❌ שגיאה בקריאת הקובץ: {e}", current_teachers

    return "✅ רשימת המורים עודכנה בהצלחה!", new_teachers


# --- יצירת כיתה ע"י מורה (מונע שם כפול למורה) ---
def create_class(class_name, classes, teacher_state):
    class_name = (class_name or "").strip()

    if not teacher_state or not teacher_state.get("logged_in"):
        return "❌ יש להתחבר כמורה כדי ליצור כיתה.", classes

    if not class_name:
        return "❌ יש להזין שם כיתה.", classes

    teacher_username = teacher_state["username"]

    for c in classes:
        if (
            c.get("teacher_username") == teacher_username
            and c.get("class_name") == class_name
        ):
            return "❌ כיתה בשם זה כבר קיימת אצלך. בחר/י שם אחר.", classes

    existing_codes = {c.get("class_code") for c in classes}
    new_code = generate_class_code(existing_codes)

    new_class = {
        "class_code": new_code,
        "class_name": class_name,
        "teacher_username": teacher_username,
        "rubric": None,
    }
    new_classes = classes + [new_class]

    msg = f"✅ כיתה נוצרה בהצלחה! שם: {class_name}, קוד כיתה: {new_code}"
    return msg, new_classes


def update_classes_for_teacher(classes, teacher_state):
    if not teacher_state or not teacher_state.get("logged_in"):
        return [], gr.update(choices=[], value=None)
    teacher_username = teacher_state["username"]
    rows = []
    choices = []
    for c in classes:
        if c.get("teacher_username") == teacher_username:
            rows.append([c["class_code"], c["class_name"]])
            choices.append(f"{c['class_code']} - {c['class_name']}")
    # NO default value -> לא תהיה שגיאת Value not in list of choices
    return rows, gr.update(choices=choices, value=None)


# --- קריאה ל-LLM ליצירת הערכה מילולית בלבד ---
def call_llm_for_comment(submission, rubric, sub_scores, teacher_notes: str) -> str:
    teacher_notes = (teacher_notes or "").strip() or "אין הערות נוספות מהמורה."
    categories = rubric.get("categories", {}) or {}
    subcats = rubric.get("subcategories", {}) or {}

    rubric_lines = []
    for cat in CATEGORY_LABELS:
        cat_w = categories.get(cat, 0)
        rubric_lines.append(f"- {cat}: {cat_w}%")
        subs = SUB_ASPECTS[cat]
        sub_w_dict = subcats.get(cat, {})
        for sub_label in subs:
            w = sub_w_dict.get(sub_label, 0)
            rubric_lines.append(f"  • {sub_label}: {w}%")

    summary_lines = []
    if isinstance(sub_scores, dict) and sub_scores:
        summary_lines.append("הערכת ביצוע לפי תתי סעיפים:")
        for cat in CATEGORY_LABELS:
            summary_lines.append(f"- {cat}:")
            for sub_label in SUB_ASPECTS[cat]:
                val = sub_scores.get(cat, {}).get(sub_label, False)
                status = "✅ בוצע היטב" if val else "❌ לא בוצע / חלקי"
                summary_lines.append(f"  • {sub_label}: {status}")
    else:
        summary_lines.append("לא סומנו תתי סעיפים. אפשר לתת הערכה כללית לפי המחוון.")

    prompt = f"""
אתה מורה למדעי המחשב בחטיבה/תיכון.
כתוב הערכה מילולית מנומסת, תומכת וקונקרטית בעברית לתלמיד/ה על פרויקט Scratch.

פרטי התלמיד/ה:
- שם: {submission.get('student_name','ללא שם')}
- שם המשימה: {submission.get('assignment_name','פרויקט Scratch')}
- קישור לפרויקט: {submission.get('scratch_url','לא קיים קישור')}
- כיתה (Class Code): {submission.get('class_code','לא ידוע')}

מחוון הציון (קטגוריות ותתי סעיפים עם משקל באחוזים):
{os.linesep.join(rubric_lines)}

סיכום ביצוע לפי המחוון:
{os.linesep.join(summary_lines)}

הערות מהמורה (לא חובה, רק אם סופקו):
{teacher_notes}

הנחיות:
- כתוב פסקה אחת או שתיים לכל היותר.
- כתוב בעברית פשוטה וברורה.
- הדגש חוזקות.
- תן 1–2 הצעות לשיפור.
"""

    # אם אין LLM זמין – נחזיר פרומפט להעתקה
    if OpenAI is None or not os.getenv("OPENAI_API_KEY"):
        return (
            "לא הוגדר מפתח OpenAI במערכת או שאין ספריית openai.\n"
            "ניתן להעתיק את הפרומפט הבא לצ'אטGPT / מודל אחר:\n\n"
            + prompt.strip()
        )

    try:
        client = OpenAI()
        completion = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            messages=[
                {
                    "role": "system",
                    "content": "אתה מורה מנוסה שמנסח הערכות מילוליות בעברית פשוטה ומחזקת.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        text = completion.choices[0].message.content.strip()
        return text
    except Exception as e:
        return (
            f"(שגיאה בעת ניסיון לקרוא ל-LLM: {e})\n\n"
            "ניתן להעתיק את הפרומפט הבא לחיצוני:\n\n"
            + prompt.strip()
        )


# --- LLM שמסמן אוטומטית אילו תתי סעיפים התקיימו ---
def auto_infer_sub_scores(submission, rubric, teacher_notes: str):
    """
    מחזיר sub_scores: {cat -> {sub_label -> bool}}
    משתמש ב-LLM כדי להחליט אילו תתי סעיפים התקיימו, לפי תיאור הפרויקט/קישור.
    אם אין LLM – זורק RuntimeError כדי שנוכל להציג הודעה מתאימה.
    """
    if OpenAI is None or not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("no_llm")

    desc_lines = []
    desc_lines.append(f"שם התלמיד/ה: {submission.get('student_name','ללא שם')}")
    desc_lines.append(f"שם המשימה: {submission.get('assignment_name','פרויקט Scratch')}")
    desc_lines.append(f"קישור לפרויקט: {submission.get('scratch_url','לא קיים קישור')}")
    if teacher_notes:
        desc_lines.append(f"הערות מהמורה (רקע): {teacher_notes}")

    rubric_lines = []
    for cat in CATEGORY_LABELS:
        rubric_lines.append(f"קטגוריה: {cat}")
        subs = SUB_ASPECTS[cat]
        for sub_label in subs:
            rubric_lines.append(f"  - תת סעיף: {sub_label}")

    system_msg = (
        "You are an assistant that evaluates Scratch projects based on a rubric. "
        "You MUST respond with valid JSON ONLY, no additional text, in UTF-8. "
        "The JSON format must be:\n"
        "{\n"
        '  \"Computational Thinking & Logic (תכנות / חשיבה חישובית)\": {\n'
        '     \"שימוש בלולאות\": true/false,\n'
        "     ...\n"
        "  },\n"
        "  ...\n"
        "}\n"
        "Use your best judgment based on the project description and rubric."
    )

    user_msg = f"""
הנה פרטי הפרויקט והמחוון. עליך להחליט לכל תת סעיף אם הוא מתקיים (true) או לא (false).

פרטי הפרויקט:
{os.linesep.join(desc_lines)}

מחוון (קטגוריות ותתי סעיפים):
{os.linesep.join(rubric_lines)}

החזר אך ורק JSON מבנה כמו בדוגמה שנתתי למעלה, ללא טקסט נוסף.
"""

    client = OpenAI()
    completion = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
    )
    raw = completion.choices[0].message.content.strip()

    try:
        parsed = json.loads(raw)
    except Exception:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            snippet = raw[start : end + 1]
            parsed = json.loads(snippet)
        else:
            raise RuntimeError("invalid_json")

    sub_scores = {}
    for cat in CATEGORY_LABELS:
        cat_dict = parsed.get(cat, {})
        sub_scores[cat] = {}
        for sub_label in SUB_ASPECTS[cat]:
            val = cat_dict.get(sub_label, False)
            sub_scores[cat][sub_label] = bool(val)

    return sub_scores


# --- טעינת פרטי תלמיד לטופס הערכה עבור המורה ---
def load_student_details_for_teacher(selected_student_label, submissions, teacher_state):
    if not teacher_state or not teacher_state.get("logged_in"):
        return "", None
    teacher_username = teacher_state.get("username")
    if not selected_student_label:
        return "", None
    try:
        idx_str = selected_student_label.split(" - ")[0]
        idx = int(idx_str)
    except Exception:
        return "", None
    if idx < 0 or idx >= len(submissions):
        return "", None
    s = submissions[idx]
    if s.get("teacher_username") != teacher_username:
        return "", None
    comment = s.get("feedback") or s.get("ai_comment") or ""
    grade = s.get("grade")
    return comment or "", grade


# --- חישוב אוטומטי + שמירה בלחיצה אחת ---
def auto_grade_and_save_for_student(
    selected_student_label,
    current_comment_text,
    manual_grade,
    submissions,
    classes,
    teacher_state,
):
    if not teacher_state or not teacher_state.get("logged_in"):
        return (
            "❌ יש להתחבר כמורה לפני עדכון ציון/הערכה.",
            submissions,
            build_submissions_table([]),
            gr.update(choices=[], value=None),
            current_comment_text,
            manual_grade,
        )

    teacher_username = teacher_state.get("username")

    if not submissions:
        return (
            "❌ אין הגשות עדיין.",
            submissions,
            build_submissions_table([]),
            gr.update(choices=[], value=None),
            current_comment_text,
            manual_grade,
        )

    if not selected_student_label:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
        return (
            "❌ בחר/י תלמיד/ה מהרשימה.",
            submissions,
            build_submissions_table(teacher_subs),
            gr.update(choices=choices, value=value),
            current_comment_text,
            manual_grade,
        )

    try:
        idx_str = selected_student_label.split(" - ")[0]
        idx = int(idx_str)
    except Exception:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
        return (
            "❌ לא הצלחתי להבין את בחירת התלמיד/ה.",
            submissions,
            build_submissions_table(teacher_subs),
            gr.update(choices=choices, value=value),
            current_comment_text,
            manual_grade,
        )

    if idx < 0 or idx >= len(submissions):
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
        return (
            "❌ אינדקס תלמיד/ה לא חוקי.",
            submissions,
            build_submissions_table(teacher_subs),
            gr.update(choices=choices, value=value),
            current_comment_text,
            manual_grade,
        )

    submission = submissions[idx]
    if submission.get("teacher_username") != teacher_username:
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
        return (
            "❌ אי אפשר לעדכן תלמיד שאינו משויך אלייך.",
            submissions,
            build_submissions_table(teacher_subs),
            gr.update(choices=choices, value=value),
            current_comment_text,
            manual_grade,
        )

    # למצוא את הכיתה והרובריקה שלה
    class_code = submission.get("class_code")
    target_class = None
    for c in classes:
        if (
            c.get("class_code") == class_code
            and c.get("teacher_username") == teacher_username
        ):
            target_class = c
            break

    if not target_class or not target_class.get("rubric"):
        teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
        choices, value = build_student_choices_for_teacher(submissions, teacher_username)
        return (
            "❌ אין רובריקה מוגדרת לכיתה של התלמיד/ה. יש להגדיר ולשמור רובריקה קודם.",
            submissions,
            build_submissions_table(teacher_subs),
            gr.update(choices=choices, value=value),
            current_comment_text,
            manual_grade,
        )

    rubric = target_class["rubric"]
    teacher_notes = ""

    # אם עדיין אין חישוב אוטומטי – נפעיל LLM וסימון תתי סעיפים
    if submission.get("sub_scores") and submission.get("auto_grade") is not None:
        sub_scores = submission["sub_scores"]
        base_auto_grade = submission.get("auto_grade") or submission.get("grade") or 0.0
        base_ai_comment = submission.get("ai_comment") or submission.get("feedback") or ""
    else:
        try:
            sub_scores = auto_infer_sub_scores(submission, rubric, teacher_notes)
        except RuntimeError as e:
            reason = "אין LLM זמין במערכת." if str(e) == "no_llm" else "שגיאה בפענוח תשובת ה-LLM."
            teacher_subs = [s for s in submissions if s.get("teacher_username") == teacher_username]
            choices, value = build_student_choices_for_teacher(submissions, teacher_username)
            return (
                f"❌ לא ניתן היה לחשב תתי סעיפים אוטומטית: {reason}",
                submissions,
                build_submissions_table(teacher_subs),
                gr.update(choices=choices, value=value),
                current_comment_text,
                manual_grade,
            )

        base_auto_grade = compute_grade_from_sub_scores(rubric, sub_scores)
        base_ai_comment = call_llm_for_comment(submission, rubric, sub_scores, teacher_notes)

    # קביעת טקסט סופי (אם המורה כתב משהו, זו העדיפות)
    edited_comment = (current_comment_text or "").strip()
    if edited_comment:
        final_comment = edited_comment
        feedback_source = "teacher_override"
    else:
        final_comment = base_ai_comment
        feedback_source = "ai"

    # קביעת ציון סופי (אם הוזן ציון ידני – זו העדיפות)
    override_grade = None
    if manual_grade is not None:
        try:
            override_grade = float(manual_grade)
        except Exception:
            override_grade = None

    if override_grade is not None:
        final_grade = override_grade
        if abs(override_grade - float(base_auto_grade)) > 1e-6:
            grade_source = "teacher_override"
        else:
            grade_source = "rubric_ai"
    else:
        final_grade = base_auto_grade
        grade_source = "rubric_ai"

    new_submissions = submissions.copy()
    new_submissions[idx] = {
        **submission,
        "sub_scores": sub_scores,
        "auto_grade": base_auto_grade,
        "grade": final_grade,
        "grade_source": grade_source,
        "ai_comment": base_ai_comment,
        "feedback": final_comment,
        "feedback_source": feedback_source,
    }

    teacher_subs = [s for s in new_submissions if s.get("teacher_username") == teacher_username]
    table = build_submissions_table(teacher_subs)
    choices, value = build_student_choices_for_teacher(new_submissions, teacher_username)

    msg = "✅ הציון וההערכה עודכנו בהצלחה (כולל חישוב אוטומטי ברקע במידת הצורך)."

    # השארת הבחירה על התלמיד הנוכחי אם עדיין ברשימה
    new_value = selected_student_label if selected_student_label in choices else value

    return (
        msg,
        new_submissions,
        table,
        gr.update(choices=choices, value=new_value),
        final_comment,
        final_grade,
    )


# --- יצירת הממשק הראשי ---
def create_demo():
    rtl_css = """
    .rtl-root * {
        direction: rtl !important;
        text-align: right !important;
        font-family: "Alef", "Rubik", "Assistant", sans-serif;
    }
    """

    with gr.Blocks(title="מערכת הערכת פרויקטי Scratch", css=rtl_css) as demo:
        submissions_state = gr.State(create_empty_submissions())
        classes_state = gr.State(create_empty_classes())
        teacher_state = gr.State({"logged_in": False, "username": None})
        admin_state = gr.State({"logged_in": False, "username": None})
        teachers_state = gr.State(INITIAL_TEACHERS.copy())

        with gr.Column(elem_classes="rtl-root"):
            gr.Markdown(
                "## 🎓 CodeImpact AI - מערכת הערכת פרויקטי Scratch\n"
                "בחר/י מי את/ה כדי להמשיך:"
            )

            # --- מסך בחירת תפקיד ---
            with gr.Group(visible=True) as role_select_view:
                gr.Markdown("### מי את/ה?")
                with gr.Row():
                    student_role_btn = gr.Button("👩‍🎓 תלמיד/ה")
                    teacher_role_btn = gr.Button("👨‍🏫 מורה")
                    admin_role_btn = gr.Button("🛠️ מנהל")

            # --- מסך תלמיד ---
            with gr.Group(visible=False) as student_view:
                gr.Markdown("### הגשת פרויקט Scratch")

                student_name = gr.Textbox(label="שם מלא של התלמיד/ה")
                class_code_input = gr.Textbox(label="Class Code / קוד כיתה שקיבלת מהמורה")
                scratch_url = gr.Textbox(
                    label="קישור לפרויקט Scratch",
                    placeholder="לדוגמה: https://scratch.mit.edu/projects/123456789",
                )

                submit_btn = gr.Button("📤 הגש/י פרויקט")
                submit_msg = gr.Markdown()

                view_table = gr.Dataframe(
                    headers=["שם כיתה", "שם משימה", "קישור ל-Scratch", "הערה מהמורה"],
                    interactive=False,
                    label="ההגשות שלך וההערכות מהמורה (עבור שם התלמיד/ה וקוד הכיתה שהוזנו)",
                )

                def on_submit(student_name, scratch_url, class_code, submissions, teachers, classes):
                    msg, new_submissions, rows = submit_project(
                        student_name,
                        scratch_url,
                        class_code,
                        submissions,
                        teachers,
                        classes,
                    )
                    return msg, new_submissions, rows

                submit_btn.click(
                    fn=on_submit,
                    inputs=[
                        student_name,
                        scratch_url,
                        class_code_input,
                        submissions_state,
                        teachers_state,
                        classes_state,
                    ],
                    outputs=[submit_msg, submissions_state, view_table],
                )

            # --- מסך התחברות מורה ---
            with gr.Group(visible=False) as teacher_login_view:
                gr.Markdown("### התחברות מורה")

                teacher_username_input = gr.Textbox(label="שם משתמש מורה")
                teacher_password_input = gr.Textbox(label="סיסמה", type="password")
                login_btn = gr.Button("🔐 התחברות")
                login_msg = gr.Markdown()

            # --- מסך מורה ---
            with gr.Group(visible=False) as teacher_view:
                welcome_teacher_md = gr.Markdown("")

                gr.Markdown("### ניהול כיתות, רובריקה והערכת פרויקטים")

                # ===== 1. ניהול כיתות =====
                gr.Markdown("#### הכיתות שלי (Class Codes)")
                class_name_input = gr.Textbox(label="שם כיתה חדש (למשל ט9/1)")
                create_class_btn = gr.Button("➕ צור כיתה חדשה")
                create_class_msg = gr.Markdown()
                classes_table = gr.Dataframe(
                    headers=["קוד כיתה", "שם כיתה"],
                    interactive=False,
                    label="רשימת כיתות של המורה (Class Codes לתלמידים)",
                )
                rubric_class_dropdown = gr.Dropdown(
                    label="בחר/י כיתה להגדרת רובריקה",
                    choices=[],
                    interactive=True,
                )

                create_class_btn.click(
                    fn=create_class,
                    inputs=[class_name_input, classes_state, teacher_state],
                    outputs=[create_class_msg, classes_state],
                )

                classes_state.change(
                    fn=update_classes_for_teacher,
                    inputs=[classes_state, teacher_state],
                    outputs=[classes_table, rubric_class_dropdown],
                )

                # ===== 2. רובריקה לפי כיתה =====
                gr.Markdown("#### הגדרת רובריקה (Rubric) לפי כיתה וקטגוריות")

                cat_weight_sliders = []
                for cat in CATEGORY_LABELS:
                    subs_text = " | ".join(SUB_ASPECTS[cat])
                    label = f"משקל קטגוריה: {cat} (מבוסס על: {subs_text})"
                    cat_weight_sliders.append(
                        gr.Slider(
                            minimum=0,
                            maximum=100,
                            step=1,
                            label=label,
                            value=25,
                        )
                    )

                rubric_class_dropdown.change(
                    fn=load_rubric_for_class,
                    inputs=[rubric_class_dropdown, classes_state, teacher_state],
                    outputs=cat_weight_sliders,
                )

                save_rubric_btn = gr.Button("💾 שמירת רובריקה לכיתה הנבחרת")
                save_rubric_msg = gr.Markdown()

                save_rubric_btn.click(
                    fn=save_class_rubric,
                    inputs=[rubric_class_dropdown]
                    + cat_weight_sliders
                    + [classes_state, teacher_state],
                    outputs=[save_rubric_msg, classes_state],
                )

                # ===== 3. הגשות תלמידים – מתחת לרובריקה =====
                gr.Markdown("#### הגשות תלמידים (משויכים למורה המחובר)")

                submissions_table = gr.Dataframe(
                    headers=[
                        "קוד כיתה",
                        "שם כיתה",
                        "שם תלמיד/ה",
                        "תעודת זהות/מזהה",
                        "שם משימה",
                        "קישור ל-Scratch",
                        "ציון",
                        "הערה",
                    ],
                    interactive=False,
                    label="רשימת הגשות (בזיכרון בלבד, לדמו)",
                )

                student_dropdown = gr.Dropdown(
                    label="בחר/י תלמיד/ה לצפייה בציון ובהערכה",
                    choices=[],
                    interactive=True,
                )

                def update_teacher_views(submissions, teacher_state):
                    if not teacher_state or not teacher_state.get("logged_in"):
                        return [], gr.update(choices=[], value=None)
                    teacher_username = teacher_state["username"]
                    teacher_subs = [
                        s for s in submissions if s.get("teacher_username") == teacher_username
                    ]
                    table = build_submissions_table(teacher_subs)
                    choices, value = build_student_choices_for_teacher(
                        submissions, teacher_username
                    )
                    return table, gr.update(choices=choices, value=value)

                submissions_state.change(
                    fn=update_teacher_views,
                    inputs=[submissions_state, teacher_state],
                    outputs=[submissions_table, student_dropdown],
                )

                # ===== 4. צפייה והעדכון של ציון והערכה מילולית =====
                gr.Markdown(
                    "#### צפייה והעדכון של ציון סופי והערכה מילולית (כולל חישוב אוטומטי ברקע)"
                )

                prompt_output = gr.Textbox(
                    label="הערכה מילולית (אפשר להשאיר ריק כדי שה-AI ינסח, או לערוך/לכתוב בעצמך)",
                    lines=8,
                )
                manual_grade_input = gr.Number(
                    label="ציון סופי (אם רוצים לשנות את הציון האוטומטי)",
                    precision=1,
                )

                # כאשר משנים תלמיד נבחר – נטען את הפרטים הקיימים (אם יש)
                student_dropdown.change(
                    fn=load_student_details_for_teacher,
                    inputs=[student_dropdown, submissions_state, teacher_state],
                    outputs=[prompt_output, manual_grade_input],
                )

                save_feedback_btn = gr.Button("💬 שמירת ציון והערכה (עם חישוב אוטומטי ברקע)")
                save_feedback_msg = gr.Markdown()

                save_feedback_btn.click(
                    fn=auto_grade_and_save_for_student,
                    inputs=[
                        student_dropdown,
                        prompt_output,
                        manual_grade_input,
                        submissions_state,
                        classes_state,
                        teacher_state,
                    ],
                    outputs=[
                        save_feedback_msg,
                        submissions_state,
                        submissions_table,
                        student_dropdown,
                        prompt_output,
                        manual_grade_input,
                    ],
                )

            # --- מסך התחברות אדמין ---
            with gr.Group(visible=False) as admin_login_view:
                gr.Markdown("### התחברות אדמין")

                admin_username_input = gr.Textbox(label="שם משתמש אדמין")
                admin_password_input = gr.Textbox(label="סיסמה", type="password")
                admin_login_btn = gr.Button("🔐 התחברות אדמין")
                admin_login_msg = gr.Markdown()

            # --- מסך אדמין ---
            with gr.Group(visible=False) as admin_view:
                gr.Markdown("### לוח בקרה לאדמין")

                # טבלה 1 – ממוצע ציונים לכל כיתה לפי מורה
                teacher_class_table = gr.Dataframe(
                    headers=[
                        "שם משתמש מורה",
                        "קוד כיתה",
                        "שם כיתה",
                        "ממוצע ציון",
                        "מספר הגשות",
                    ],
                    interactive=False,
                    label="ממוצעי ציונים לפי מורה וכיתה",
                )

                # טבלה 2 – כמה תלמידים הגישו מכל כיתה
                teacher_change_table = gr.Dataframe(
                    headers=[
                        "שם משתמש מורה",
                        "קוד כיתה",
                        "שם כיתה",
                        "מספר תלמידים שהגישו",
                    ],
                    interactive=False,
                    label="כמות תלמידים שהגישו בכל כיתה",
                )

                gr.Markdown("#### ניהול מורים - טעינת רשימת מורים מקובץ CSV")
                gr.Markdown("פורמט נדרש: עמודות בשם **username,password,display_name**")

                teachers_file = gr.File(
                    label="קובץ רשימת מורים (CSV)",
                    file_types=[".csv"],
                    type="filepath",
                )

                upload_msg = gr.Markdown()
                upload_btn = gr.Button("⬆️ טען רשימת מורים")

                upload_btn.click(
                    fn=load_teachers,
                    inputs=[teachers_file, admin_state, teachers_state],
                    outputs=[upload_msg, teachers_state],
                )

                # עדכון אוטומטי של טבלאות האדמין לפי שינויים
                submissions_state.change(
                    fn=admin_stats,
                    inputs=[submissions_state, admin_state, teachers_state],
                    outputs=[teacher_class_table, teacher_change_table],
                )
                admin_state.change(
                    fn=admin_stats,
                    inputs=[submissions_state, admin_state, teachers_state],
                    outputs=[teacher_class_table, teacher_change_table],
                )
                teachers_state.change(
                    fn=admin_stats,
                    inputs=[submissions_state, admin_state, teachers_state],
                    outputs=[teacher_class_table, teacher_change_table],
                )

            # --- לוגיקת מעבר בין המסכים לפי תפקיד ---
            def select_student():
                return (
                    gr.update(visible=False),
                    gr.update(visible=True),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                )

            def select_teacher():
                return (
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=True),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                )

            def select_admin():
                return (
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=True),
                    gr.update(visible=False),
                )

            student_role_btn.click(
                fn=select_student,
                inputs=[],
                outputs=[
                    role_select_view,
                    student_view,
                    teacher_login_view,
                    teacher_view,
                    admin_login_view,
                    admin_view,
                ],
            )

            teacher_role_btn.click(
                fn=select_teacher,
                inputs=[],
                outputs=[
                    role_select_view,
                    student_view,
                    teacher_login_view,
                    teacher_view,
                    admin_login_view,
                    admin_view,
                ],
            )

            admin_role_btn.click(
                fn=select_admin,
                inputs=[],
                outputs=[
                    role_select_view,
                    student_view,
                    teacher_login_view,
                    teacher_view,
                    admin_login_view,
                    admin_view,
                ],
            )

            # התחברות מורה
            login_btn.click(
                fn=login_teacher,
                inputs=[teacher_username_input, teacher_password_input, teacher_state, teachers_state],
                outputs=[login_msg, teacher_state, teacher_login_view, teacher_view, welcome_teacher_md],
            )

            # התחברות אדמין
            admin_login_btn.click(
                fn=login_admin,
                inputs=[admin_username_input, admin_password_input, admin_state],
                outputs=[admin_login_msg, admin_state, admin_login_view, admin_view],
            )

        return demo


if __name__ == "__main__":
    demo = create_demo()
    demo.launch()
