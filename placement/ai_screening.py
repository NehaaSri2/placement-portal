import pdfplumber
import google.generativeai as genai
from django.conf import settings


def extract_text_from_pdf(pdf_path):
    """Extract text from PDF resume"""
    try:
        text = ""
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text.strip()
    except Exception as e:
        return f"Error extracting PDF: {str(e)}"


def screen_resume_with_ai(resume_text, job_title,
                           job_description, required_cgpa,
                           company_name):
    """Send resume to Gemini API for screening"""
    try:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-2.5-flash')

        prompt = f"""You are an expert HR recruiter and resume screener.

Analyze the following resume against the job requirements and provide a detailed evaluation.

JOB DETAILS:
- Company: {company_name}
- Position: {job_title}
- Required Minimum CGPA: {required_cgpa}
- Job Description: {job_description if job_description else 'Software/IT role requiring technical skills'}

RESUME CONTENT:
{resume_text}

Please evaluate this resume and respond in EXACTLY this format with no extra text:

SCORE: [number between 0-100]

MATCHED_SKILLS: [comma separated list of skills found in resume that match the job]

MISSING_SKILLS: [comma separated list of important skills missing from resume]

STRENGTHS: [2-3 key strengths of this candidate]

IMPROVEMENTS: [2-3 specific improvements the candidate should make]

SUMMARY: [2-3 sentence overall assessment of the candidate fit for this role]

RECOMMENDATION: [STRONG_YES / YES / MAYBE / NO]

Be specific, fair, and constructive in your evaluation.
Do not use markdown formatting like ** or *.
Respond only in the exact format above."""

        response = model.generate_content(prompt)
        return parse_ai_response(response.text)

    except Exception as e:
        return {
            'score': 0,
            'matched_skills': 'Error occurred',
            'missing_skills': 'Error occurred',
            'strengths': 'Error occurred',
            'improvements': 'Error occurred',
            'summary': f'Error: {str(e)}',
            'recommendation': 'ERROR',
            'raw_response': str(e)
        }


def parse_ai_response(response_text):
    """Parse Gemini response into structured data"""
    result = {
        'score': 50,
        'matched_skills': '',
        'missing_skills': '',
        'strengths': '',
        'improvements': '',
        'summary': '',
        'recommendation': 'MAYBE',
        'raw_response': response_text
    }

    try:
        lines = response_text.strip().split('\n')

        for line in lines:
            line = line.strip()

            if line.startswith('SCORE:'):
                try:
                    score_str = line.replace(
                        'SCORE:', ''
                    ).strip()
                    # Extract only numbers
                    score_num = ''.join(
                        c for c in score_str
                        if c.isdigit() or c == '.'
                    )
                    if score_num:
                        score = float(score_num)
                        result['score'] = min(
                            100, max(0, score)
                        )
                except Exception:
                    result['score'] = 50

            elif line.startswith('MATCHED_SKILLS:'):
                result['matched_skills'] = line.replace(
                    'MATCHED_SKILLS:', ''
                ).strip()

            elif line.startswith('MISSING_SKILLS:'):
                result['missing_skills'] = line.replace(
                    'MISSING_SKILLS:', ''
                ).strip()

            elif line.startswith('STRENGTHS:'):
                result['strengths'] = line.replace(
                    'STRENGTHS:', ''
                ).strip()

            elif line.startswith('IMPROVEMENTS:'):
                result['improvements'] = line.replace(
                    'IMPROVEMENTS:', ''
                ).strip()

            elif line.startswith('SUMMARY:'):
                result['summary'] = line.replace(
                    'SUMMARY:', ''
                ).strip()

            elif line.startswith('RECOMMENDATION:'):
                result['recommendation'] = line.replace(
                    'RECOMMENDATION:', ''
                ).strip()

    except Exception as e:
        result['summary'] = f'Parse error: {str(e)}'

    return result