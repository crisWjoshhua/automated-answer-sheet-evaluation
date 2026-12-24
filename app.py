
import io
import re
import sqlite3
from datetime import datetime

import fitz
import pandas as pd
import streamlit as st
import docx

from PIL import Image
from google.cloud import vision
from google.oauth2 import service_account
from sentence_transformers import SentenceTransformer, util


# =====================================================
# 1. APPLICATION CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Answer Sheet Evaluation",
    page_icon="📝",
    layout="wide"
)

DB_NAME = "evaluations.db"


# =====================================================
# 2. SECURE CREDENTIAL CONFIGURATION
# =====================================================

def load_users():
    try:
        return dict(st.secrets["users"])
    except Exception:
        return {}


VALID_USERS = load_users()


def verify_user(email, password):
    return VALID_USERS.get(email) == password


# =====================================================
# 3. GOOGLE CLOUD VISION CLIENT
# =====================================================

@st.cache_resource
def get_vision_client():

    credentials_info = dict(
        st.secrets["gcp_service_account"]
    )

    credentials = service_account.Credentials.from_service_account_info(
        credentials_info
    )

    return vision.ImageAnnotatorClient(
        credentials=credentials
    )


# =====================================================
# 4. LOAD SENTENCE-BERT MODEL
# =====================================================

@st.cache_resource
def load_model():
    return SentenceTransformer("all-MiniLM-L6-v2")


model = load_model()


# =====================================================
# 5. DATABASE SETUP
# =====================================================

def get_connection():
    return sqlite3.connect(
        DB_NAME,
        check_same_thread=False
    )


def initialize_database():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            rollno TEXT,
            subject TEXT,
            total_marks REAL,
            percentage REAL,
            status TEXT,
            evaluated_on TEXT
        )
    """)

    conn.commit()
    conn.close()


initialize_database()


# =====================================================
# 6. PDF TO IMAGE CONVERSION
# =====================================================

def pdf_to_images(uploaded_pdf):

    pdf_bytes = uploaded_pdf.read()

    images = []

    with fitz.open(
        stream=pdf_bytes,
        filetype="pdf"
    ) as document:

        for page in document:

            pixmap = page.get_pixmap(dpi=300)

            image = Image.open(
                io.BytesIO(pixmap.tobytes("png"))
            ).convert("RGB")

            images.append(image)

    return images


# =====================================================
# 7. HANDWRITTEN TEXT EXTRACTION USING GOOGLE OCR
# =====================================================

def extract_text_from_image(image):

    client = get_vision_client()

    buffer = io.BytesIO()

    image.save(buffer, format="PNG")

    image_content = vision.Image(
        content=buffer.getvalue()
    )

    response = client.document_text_detection(
        image=image_content
    )

    if response.error.message:
        raise RuntimeError(response.error.message)

    if response.full_text_annotation:
        return response.full_text_annotation.text

    return ""


# =====================================================
# 8. EXTRACT QUESTION-WISE ANSWERS
# =====================================================

def extract_answers(text):

    lines = text.splitlines()

    cleaned_lines = [
        line.strip()
        for line in lines
        if line.strip()
    ]

    text = " ".join(cleaned_lines)

    # Correct common OCR mistakes in question numbering.
    text = re.sub(r"\b6(\d)[\.:)]", r"\1)", text)
    text = re.sub(r"\b8(\d)[\.:)]", r"\1)", text)

    parts = re.split(
        r"(?:^|\s)(?:Q|q)?(\d{1,2})[\.:)]",
        text
    )

    answers = {}

    for i in range(1, len(parts), 2):

        try:

            question_number = int(parts[i])

            answer_text = parts[i + 1].strip()

            if not 1 <= question_number <= 10:
                continue

            if question_number in answers:

                answers[question_number] += " " + answer_text

            else:

                answers[question_number] = answer_text

        except (ValueError, IndexError):
            continue

    return answers


# =====================================================
# 9. LOAD ANSWER KEY FROM DOCX
# =====================================================

def load_answer_key(uploaded_docx):

    document = docx.Document(uploaded_docx)

    answers = {}

    current_question = None

    buffer = ""

    for paragraph in document.paragraphs:

        line = paragraph.text.strip()

        if not line:
            continue

        match = re.match(
            r"(?i)(?:Q\s*|)?(\d{1,2})[\.:)]?\s*(.*)",
            line
        )

        if match:

            if current_question is not None:

                answers[current_question] = buffer.strip()

            current_question = int(match.group(1))

            buffer = match.group(2)

        elif current_question is not None:

            buffer += " " + line

    if current_question is not None:

        answers[current_question] = buffer.strip()

    return answers


# =====================================================
# 10. SEMANTIC SIMILARITY USING SENTENCE-BERT
# =====================================================

def calculate_similarity(student_answer, correct_answer):

    if not student_answer or not correct_answer:
        return 0.0

    embedding1 = model.encode(
        student_answer,
        convert_to_tensor=True
    )

    embedding2 = model.encode(
        correct_answer,
        convert_to_tensor=True
    )

    similarity = util.cos_sim(
        embedding1,
        embedding2
    ).item()

    return round(similarity * 100, 2)


# =====================================================
# 11. ANSWER EVALUATION AND MARK CALCULATION
# =====================================================

def evaluate(student_answers, answer_key):

    report = []

    total_marks = 0

    for question_number in range(1, 11):

        max_marks = 2 if question_number <= 5 else 8

        student_answer = student_answers.get(question_number)

        correct_answer = answer_key.get(question_number)

        if not correct_answer:

            similarity = 0

            marks = 0

        elif student_answer:

            similarity = calculate_similarity(
                student_answer,
                correct_answer
            )

            if similarity >= 50:

                marks = max_marks

            else:

                marks = round(
                    (similarity / 100) * max_marks,
                    2
                )

        else:

            similarity = 0

            marks = 0

        total_marks += marks

        report.append({

            "Question": f"Q{question_number}",

            "Student Answer": student_answer or "[Not Found]",

            "Correct Answer": correct_answer or "[Not Found]",

            "Similarity (%)": similarity,

            "Marks": f"{marks}/{max_marks}"

        })

    return report, round(total_marks, 2)


# =====================================================
# 12. SAVE OR UPDATE EVALUATION RESULTS
# =====================================================

def save_result(data, total, percentage, status):

    conn = get_connection()

    cursor = conn.cursor()

    evaluated_on = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor.execute("""
        SELECT id
        FROM results
        WHERE name = ? AND rollno = ? AND subject = ?
    """, (
        data["name"],
        data["rollno"],
        data["subject"]
    ))

    existing = cursor.fetchone()

    if existing:

        cursor.execute("""
            UPDATE results
            SET total_marks = ?,
                percentage = ?,
                status = ?,
                evaluated_on = ?
            WHERE id = ?
        """, (
            total,
            percentage,
            status,
            evaluated_on,
            existing[0]
        ))

    else:

        cursor.execute("""
            INSERT INTO results
            (
                name,
                rollno,
                subject,
                total_marks,
                percentage,
                status,
                evaluated_on
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            data["name"],
            data["rollno"],
            data["subject"],
            total,
            percentage,
            status,
            evaluated_on
        ))

    conn.commit()

    conn.close()


# =====================================================
# 13. AUTHENTICATION
# =====================================================

if "authenticated" not in st.session_state:

    st.session_state.authenticated = False


if not st.session_state.authenticated:

    st.title("🔐 Login to Access Evaluation Portal")

    if not VALID_USERS:

        st.error(
            "Login credentials are not configured. "
            "Please configure the users section in Streamlit Secrets."
        )

    email = st.text_input("Email")

    password = st.text_input(
        "Password",
        type="password"
    )

    if st.button("Login"):

        if verify_user(email, password):

            st.success("Login Successful!")

            st.session_state.authenticated = True

            st.rerun()

        else:

            st.error("Invalid credentials")


# =====================================================
# 14. MAIN APPLICATION
# =====================================================

elif st.session_state.authenticated:

    st.title("📝 Handwritten Answer Sheet Evaluation")

    if "step" not in st.session_state:

        st.session_state.step = "dashboard"

    if "student_data" not in st.session_state:

        st.session_state.student_data = {}

    if "evaluation_result" not in st.session_state:

        st.session_state.evaluation_result = {}


    # -------------------------------------------------
    # DASHBOARD
    # -------------------------------------------------

    if st.session_state.step == "dashboard":

        st.header("📊 Welcome to the Evaluation Portal")

        if st.button("Start Evaluation ➔"):

            st.session_state.step = "student_details"

            st.rerun()

        if st.button("Logout"):

            st.session_state.authenticated = False

            st.rerun()


    # -------------------------------------------------
    # STUDENT DETAILS
    # -------------------------------------------------

    elif st.session_state.step == "student_details":

        st.header("👩‍🏫 Enter Student Details")

        with st.form("details_form"):

            col1, col2, col3 = st.columns(3)

            name = col1.text_input("Student Name")

            roll = col2.text_input("Roll Number")

            subject = col3.text_input("Subject")

            submitted = st.form_submit_button("Next ➔")

        if submitted:

            if name and roll and subject:

                st.session_state.student_data = {

                    "name": name,

                    "rollno": roll,

                    "subject": subject

                }

                st.session_state.step = "upload_page"

                st.rerun()

            else:

                st.warning("Please fill in all fields.")

        if st.button("⬅️ Back to Dashboard"):

            st.session_state.step = "dashboard"

            st.rerun()


    # -------------------------------------------------
    # UPLOAD AND EVALUATE
    # -------------------------------------------------

    elif st.session_state.step == "upload_page":

        st.header("📤 Upload Documents")

        answer_key_file = st.file_uploader(
            "📘 Upload Answer Key (.docx)",
            type=["docx"]
        )

        answer_sheet_file = st.file_uploader(
            "📄 Upload Answer Sheet (.pdf)",
            type=["pdf"]
        )

        if st.button("Evaluate 🧠"):

            if answer_key_file and answer_sheet_file:

                try:

                    with st.spinner("🔍 Evaluating..."):

                        images = pdf_to_images(
                            answer_sheet_file
                        )

                        ocr_text = "\n".join(
                            extract_text_from_image(image)
                            for image in images
                        )

                        if not ocr_text.strip():

                            raise ValueError(
                                "No handwritten text detected in the PDF."
                            )

                        student_answers = extract_answers(
                            ocr_text
                        )

                        answer_key = load_answer_key(
                            answer_key_file
                        )

                        missing_questions = [
                            q for q in range(1, 11)
                            if not answer_key.get(q)
                        ]

                        if missing_questions:

                            raise ValueError(
                                "Answer key is missing questions: "
                                + ", ".join(map(str, missing_questions))
                            )

                        report, total = evaluate(
                            student_answers,
                            answer_key
                        )

                        percentage = round(
                            (total / 50) * 100,
                            2
                        )

                        status = (
                            "Pass"
                            if percentage >= 40
                            else "Fail"
                        )

                        save_result(
                            st.session_state.student_data,
                            total,
                            percentage,
                            status
                        )

                        st.session_state.evaluation_result = {

                            "total": total,

                            "percentage": percentage,

                            "status": status,

                            "report": report,

                            "ocr": ocr_text

                        }

                        st.session_state.step = "result_page"

                        st.rerun()

                except Exception as error:

                    st.error(
                        f"Evaluation failed: {error}"
                    )

            else:

                st.warning("Upload both files.")

        if st.button("⬅️ Back to Student Details"):

            st.session_state.step = "student_details"

            st.rerun()


    # -------------------------------------------------
    # EVALUATION RESULTS
    # -------------------------------------------------

    elif st.session_state.step == "result_page":

        result = st.session_state.evaluation_result

        st.header("📈 Evaluation Results")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Marks",
            f"{result['total']}/50"
        )

        col2.metric(
            "Percentage",
            f"{result['percentage']}%"
        )

        col3.metric(
            "Status",
            result["status"]
        )

        st.subheader("📋 Detailed Report")

        st.dataframe(
            pd.DataFrame(result["report"]),
            use_container_width=True,
            height=400
        )

        with st.expander("📟 Show Extracted OCR Text"):

            st.code(result["ocr"])

        col1, col2 = st.columns(2)

        if col1.button("🏠 Back to Dashboard"):

            st.session_state.step = "dashboard"

            st.rerun()

        if col2.button("🔐 Go to Admin Dashboard"):

            st.session_state.step = "admin_dashboard"

            st.rerun()


    # -------------------------------------------------
    # ADMIN DASHBOARD
    # -------------------------------------------------

    elif st.session_state.step == "admin_dashboard":

        st.header("📃 Admin Dashboard")

        conn = get_connection()

        df = pd.read_sql_query(
            "SELECT * FROM results ORDER BY evaluated_on DESC",
            conn
        )

        conn.close()

        if df.empty:

            st.info("No evaluations yet.")

        else:

            status_filter = st.selectbox(
                "Filter by Status",
                options=["All", "Pass", "Fail"]
            )

            subject_filter = st.selectbox(
                "Filter by Subject",
                options=["All"] + sorted(
                    df["subject"].dropna().unique().tolist()
                )
            )

            filtered_df = df.copy()

            if status_filter != "All":

                filtered_df = filtered_df[
                    filtered_df["status"] == status_filter
                ]

            if subject_filter != "All":

                filtered_df = filtered_df[
                    filtered_df["subject"] == subject_filter
                ]

            filtered_df["Percentage"] = (
                filtered_df["percentage"].apply(
                    lambda value: f"{value}%"
                )
            )

            filtered_df["Total Marks"] = (
                filtered_df["total_marks"].apply(
                    lambda value: f"{value}/50"
                )
            )

            filtered_df = filtered_df.rename(
                columns={
                    "name": "Name",
                    "rollno": "Roll No",
                    "subject": "Subject",
                    "status": "Status",
                    "evaluated_on": "Evaluated On"
                }
            )

            st.dataframe(
                filtered_df[
                    [
                        "id",
                        "Name",
                        "Roll No",
                        "Subject",
                        "Total Marks",
                        "Percentage",
                        "Status",
                        "Evaluated On"
                    ]
                ],
                use_container_width=True
            )

            selected_ids = st.multiselect(
                "Select rows to delete:",
                filtered_df["id"].tolist()
            )

            if st.button("Delete Selected"):

                if selected_ids:

                    conn = get_connection()

                    placeholders = ",".join(
                        "?" for _ in selected_ids
                    )

                    conn.execute(
                        f"DELETE FROM results WHERE id IN ({placeholders})",
                        selected_ids
                    )

                    conn.commit()

                    conn.close()

                    st.success("Records deleted.")

                    st.rerun()

                else:

                    st.warning("Select at least one record.")

        if st.button("⬅️ Back to Dashboard"):

            st.session_state.step = "dashboard"

            st.rerun()
