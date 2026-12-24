# Automated-answer-sheet-evaluation
AI-powered handwritten answer sheet evaluation using OCR and NLP.
# Automated Evaluation of Handwritten Student Answer Sheets

An AI-powered web application that assists teachers in evaluating handwritten student examination papers using Optical Character Recognition (OCR) and Natural Language Processing (NLP).

## Project Overview

This project was developed to reduce the time and manual effort involved in evaluating handwritten examination answer sheets. It converts handwritten answers into digital text, compares them with a teacher-provided answer key using semantic similarity, and automatically calculates marks.

The application was built using Python and Streamlit, integrating Google Cloud Vision OCR and Sentence-BERT for handwritten text recognition and semantic answer comparison.

## Key Features

- **User Authentication:** Login system for accessing the evaluation portal.
- **PDF Processing:** Converts uploaded examination PDFs into images using PyMuPDF.
- **Handwriting Recognition:** Extracts handwritten text using Google Cloud Vision API.
- **Answer Extraction:** Uses regular expressions to identify question numbers and separate individual answers.
- **Semantic Answer Evaluation:** Uses Sentence-BERT (`all-MiniLM-L6-v2`) and cosine similarity to compare student answers with the answer key.
- **Automatic Mark Calculation:** Calculates marks based on semantic similarity and a predefined marking scheme.
- **Evaluation Reports:** Displays question-wise similarity scores, awarded marks, total marks, and percentage.
- **SQLite Database:** Stores student details and evaluation records.
- **Admin Dashboard:** Provides evaluation history, filtering by subject and result status, and record management.

## System Architecture

```text
Student / Teacher
       |
       v
 Streamlit Web Application
       |
       v
 Student Details and Login
       |
       v
 Upload Answer Sheet (PDF)
       |
       v
 PDF Processing (PyMuPDF)
       |
       v
 Google Cloud Vision OCR
       |
       v
 Text Extraction and Preprocessing
       |
       v
 Question-wise Answer Segmentation
       |
       +----------------------+
       |                      |
       v                      v
 Student Answers         Teacher Answer Key
       |                      |
       +----------+-----------+
                  |
                  v
       Sentence-BERT Embeddings
                  |
                  v
         Cosine Similarity
                  |
                  v
         Automatic Marking
                  |
                  v
          Evaluation Report
                  |
                  v
           SQLite Database
                  |
                  v
          Admin Dashboard
```

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Streamlit | Web application interface |
| PyMuPDF | PDF processing and image conversion |
| Google Cloud Vision API | Handwritten text recognition |
| Sentence-BERT | Semantic similarity analysis |
| all-MiniLM-L6-v2 | Text embedding model |
| Cosine Similarity | Answer comparison |
| Regular Expressions | Question-wise answer extraction |
| python-docx | Reading answer keys |
| SQLite | Evaluation record storage |
| Pandas | Result processing and tabular display |

## Evaluation Methodology

The system evaluates ten questions using the following marking scheme:

- Questions 1–5: 2 marks each.
- Questions 6–10: 8 marks each.
- Total: 50 marks.

For each question, the system generates Sentence-BERT embeddings for the student's answer and the teacher's answer key, then calculates cosine similarity.

The implemented scoring logic is:

- Similarity of 50% or higher: Full marks.
- Similarity below 50%: Marks are calculated proportionally using the similarity percentage.

The final marks are aggregated to calculate the student's total score and percentage.

## Project Structure

```text
automated-answer-sheet-evaluation/
│
├── app.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/crisWjoshua/automated-answer-sheet-evaluation.git
```

### 2. Navigate to the project directory

```bash
cd automated-answer-sheet-evaluation
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Google Cloud Vision

Create a Google Cloud service account with the required Vision API permissions and download its JSON credentials file.

Configure the credentials securely through Streamlit Secrets. Never commit the service-account JSON file to GitHub.

### 6. Configure application login credentials

Add the authorized user credentials through Streamlit Secrets rather than hardcoding passwords in the application.

### 7. Run the application

```bash
streamlit run app.py
```

The application will open in your browser.

## Security

- Google Cloud service-account credentials must be stored securely.
- Login credentials must be configured using Streamlit Secrets.
- Database files and private student documents should not be committed to the public repository.
- Never expose API keys, passwords, or personal student information.

## Limitations

- OCR accuracy depends on handwriting quality, document clarity, and image quality.
- Incorrectly recognized question numbers can affect answer segmentation.
- Semantic similarity is an estimate of meaning, not a complete substitute for human evaluation.
- The scoring threshold and marking rules should be validated against teacher-graded sample answers before real examination use.

## Future Enhancements

- Improve handwriting recognition and answer segmentation.
- Introduce more advanced semantic evaluation and context-aware grading.
- Add teacher review and manual mark correction.
- Implement role-based authentication for teachers and administrators.
- Add downloadable evaluation reports.
- Deploy the application using a cloud hosting platform.

## Author

**Criswin Joshua**

B.Tech – Artificial Intelligence and Data Science

GitHub: [crisWjoshua](https://github.com/crisWjoshua)

---

*Developed to explore practical applications of Artificial Intelligence, Computer Vision, and Natural Language Processing in education.*
