from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
from graph import RecruitmentGraph
from prompts import ROLES_DATABASE
from state import CandidateStatus
import os

app = Flask(__name__)
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Global graph
graph = RecruitmentGraph()


# ============ HELPERS ============

def extract_resume_text(file) -> str:
    """Extract plain text from an uploaded PDF or TXT file"""
    filename = file.filename.lower()
    if filename.endswith('.pdf'):
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(file)
            text = " ".join(
                page.extract_text() or "" for page in reader.pages
            )
            return text.strip() or "Could not extract PDF text"
        except Exception as e:
            return f"PDF error: {e}"
    else:
        return file.read().decode('utf-8', errors='ignore')


def parse_candidate_message(message: str):
    """Parse candidate info from chat message"""
    lines = message.split('\n')
    data = {}
    resume_text = ""
    resume_started = False

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith('name:'):
            data['name'] = line.split(':', 1)[1].strip()
        elif line.lower().startswith('email:'):
            data['email'] = line.split(':', 1)[1].strip()
        elif line.lower().startswith('role:'):
            data['role'] = line.split(':', 1)[1].strip()
        elif line.lower().startswith('resume:'):
            resume_started = True
            resume_text = line.split(':', 1)[1].strip() + " "
        elif resume_started:
            resume_text += line + " "

    if not all([data.get('name'), data.get('email'), data.get('role'), resume_text.strip()]):
        return None

    data['resume'] = resume_text.strip()
    return data


# ============ STATIC FILES ============

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)


# ============ SUBMIT (FILE UPLOAD) ============

@app.route('/api/submit', methods=['POST'])
def submit_candidate():
    """File-upload endpoint — receives multipart/form-data"""
    try:
        name        = request.form.get('name', '').strip()
        email       = request.form.get('email', '').strip()
        role_key    = request.form.get('role', '').strip()
        resume_file = request.files.get('resume')

        if not all([name, email, role_key]):
            return jsonify({'error': 'Name, email and role are required'}), 400
        if not resume_file:
            return jsonify({'error': 'Resume file is required'}), 400

        # Resolve human-readable title + JD from database
        role_info  = ROLES_DATABASE.get(role_key, {})
        role_title = role_info.get('title', role_key.replace('_', ' ').title())
        custom_jd  = role_info.get('jd')

        # Extract text from uploaded file
        resume_text = extract_resume_text(resume_file)

        # Create candidate and run the full 7-agent pipeline
        candidate    = graph.create_candidate(name, email, role_title)
        candidate_id = candidate.candidate_id
        graph.run_full_pipeline(candidate_id, resume_text, custom_jd)

        processed = graph.process_candidate(candidate_id)
        return jsonify(processed.to_dict())

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============ CHAT API (text-only fallback) ============

@app.route('/api/chat', methods=['POST'])
def chat():
    """Chat endpoint for plain-text candidate submission"""
    try:
        data    = request.json
        message = data.get('message', '').strip()

        if not message:
            return jsonify({'type': 'error', 'message': '❌ Please enter candidate information'}), 400

        parsed = parse_candidate_message(message)

        if not parsed:
            return jsonify({
                'type': 'error',
                'message': (
                    '❌ Invalid format. Please use:\n'
                    'Name: John\nEmail: john@example.com\n'
                    'Role: Software Engineer\nResume: [resume text]'
                )
            }), 400

        candidate    = graph.create_candidate(parsed['name'], parsed['email'], parsed['role'])
        candidate_id = candidate.candidate_id

        try:
            graph.run_full_pipeline(candidate_id, parsed['resume'])
            processed = graph.process_candidate(candidate_id)

            response_msg = (
                f"✅ **Candidate Processed!**\n\n"
                f"**Name:** {processed.name}\n"
                f"**Email:** {processed.email}\n"
                f"**Role:** {processed.role}\n\n"
                f"**📊 Results:**\n"
                f"- Score: {processed.score}/100\n"
                f"- Decision: {processed.decision.upper()}\n"
                f"- Status: {processed.status.value.replace('_', ' ').upper()}\n"
                f"- Matched Skills: {', '.join(processed.matched_skills[:5]) or 'None'}\n"
                f"- Missing Skills: {', '.join(processed.missing_skills[:5]) or 'None'}\n\n"
                f"**Reasoning:** {processed.reasoning}"
            )

            if processed.bias_indicators:
                response_msg += f"\n\n⚠️ **Bias Indicators:** {', '.join(processed.bias_indicators)}"

            if processed.email_sent:
                response_msg += f"\n📧 **Email Status:** {processed.email_status}"

            return jsonify({
                'type': 'candidate_processed',
                'message': response_msg,
                'candidate_id': candidate_id
            })

        except Exception as e:
            return jsonify({'type': 'error', 'message': f'❌ Processing error: {str(e)}'}), 500

    except Exception as e:
        return jsonify({'type': 'error', 'message': f'❌ Server error: {str(e)}'}), 500


# ============ ROLES ============

@app.route('/api/roles', methods=['GET'])
def get_roles():
    """Return all available roles"""
    roles = [
        {"key": k, "name": v["title"]}
        for k, v in ROLES_DATABASE.items()
    ]
    return jsonify(roles)


# ============ CANDIDATE APIs ============

@app.route('/api/candidate/<candidate_id>/status', methods=['GET'])
def get_candidate_status(candidate_id):
    """Lightweight status check"""
    candidate = graph.process_candidate(candidate_id)
    if not candidate:
        return jsonify({'error': 'Candidate not found'}), 404

    return jsonify({
        'candidate_id': candidate_id,
        'name':     candidate.name,
        'status':   candidate.status.value,
        'score':    candidate.score,
        'decision': candidate.decision
    })


@app.route('/api/candidate/<candidate_id>/details', methods=['GET'])
def get_candidate_details(candidate_id):
    """Full candidate details"""
    candidate = graph.process_candidate(candidate_id)
    if not candidate:
        return jsonify({'error': 'Candidate not found'}), 404

    return jsonify(candidate.to_dict())


@app.route('/api/candidates', methods=['GET'])
def get_all_candidates():
    """All candidates"""
    candidates = graph.get_all_candidates()
    return jsonify([c.to_dict() for c in candidates])


@app.route('/api/candidates/filter', methods=['GET'])
def filter_candidates():
    """Filter candidates by status"""
    status = request.args.get('status', 'all')

    if status == 'all':
        candidates = graph.get_all_candidates()
    else:
        candidates = graph.get_candidates_by_status(status)

    return jsonify([c.to_dict() for c in candidates])


# ============ HITL ============

@app.route('/api/candidate/<candidate_id>/hitl', methods=['POST'])
def submit_hitl_decision(candidate_id):
    """Human-in-the-loop decision — approve or reject"""
    try:
        data     = request.json
        decision = data.get('decision')
        notes    = data.get('notes', '')

        if not decision:
            return jsonify({'error': 'Decision is required'}), 400

        candidate = graph.hitl_decision(candidate_id, decision, notes)

        action = 'Approved' if decision.lower() == 'approve' else 'Rejected'
        email_status = 'sent' if candidate.email_sent else 'failed'

        return jsonify({
            'message':     f"✅ {action}! Notification email {email_status}.",
            'status':      candidate.status.value,
            'hr_decision': candidate.hr_decision,
            'email_sent':  candidate.email_sent
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============ RUN ============

if __name__ == '__main__':
    app.run(debug=True, port=5000)