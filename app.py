from dotenv import load_dotenv
load_dotenv()

import os, logging, tempfile, traceback
from flask import Flask, render_template, request, flash, redirect, url_for, session, send_file
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix
from utils.document_processor import extract_text_from_file
from utils.ai_processor import simplify_legal_text, summarize_document, answer_question
from utils.signature_processor import add_signature_to_pdf

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev_secret_key")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.config['UPLOAD_FOLDER'] = tempfile.gettempdir()
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

ALLOWED_EXTENSIONS = {'txt', 'pdf'}
VALID_POSITIONS = {'bottom-right', 'bottom-left', 'bottom-center',
                   'top-right', 'top-left', 'top-center'}

def allowed_file(f):
    return '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        action = request.form.get('action', '').strip()

        if action == 'sign':
            return sign_pdf()

        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(url_for('index'))

        file = request.files['file']
        if not file or file.filename == '':
            flash('No file selected', 'error')
            return redirect(url_for('index'))

        if not allowed_file(file.filename):
            flash('Upload PDF or TXT only.', 'error')
            return redirect(url_for('index'))

        question = request.form.get('question', '').strip()
        if action == 'question' and not question:
            flash('Please enter a question', 'error')
            return redirect(url_for('index'))

        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        document_text = extract_text_from_file(filepath)
        if not document_text.strip():
            flash('Could not extract text from the document.', 'error')
            if os.path.exists(filepath): os.remove(filepath)
            return redirect(url_for('index'))

        session['document_text'] = document_text
        session['filename'] = filename

        result = None
        if action == 'simplify':
            result = simplify_legal_text(document_text)
        elif action == 'summarize':
            result = summarize_document(document_text)
        elif action == 'question':
            result = answer_question(document_text, question)

        if os.path.exists(filepath): os.remove(filepath)

        return render_template('results.html', result=result, action=action,
                               filename=filename, question=question if action == 'question' else None)

    except Exception as e:
        logger.error(traceback.format_exc())
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('index'))


def sign_pdf():
    try:
        file           = request.files.get('file')
        signer_name    = (request.form.get('signer_name', '') or '').strip() or 'Signed User'
        signature_data = (request.form.get('signature_data', '') or '').strip()
        position       = request.form.get('sign_position', 'bottom-right').strip()

        if position not in VALID_POSITIONS:
            position = 'bottom-right'

        try:
            sign_page = int(request.form.get('sign_page', '1'))
        except (ValueError, TypeError):
            sign_page = 1

        if not file or file.filename == '':
            flash('Please upload a PDF file to sign.', 'error')
            return redirect(url_for('index'))

        if not allowed_file(file.filename):
            flash('Only PDF files can be signed.', 'error')
            return redirect(url_for('index'))

        filename    = secure_filename(file.filename)
        input_path  = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        output_path = os.path.join(app.config['UPLOAD_FOLDER'], f"signed_{filename}")

        file.save(input_path)

        result = add_signature_to_pdf(
            input_pdf_path  = input_path,
            output_pdf_path = output_path,
            signer_name     = signer_name,
            signature_data  = signature_data if signature_data else None,
            page_number     = sign_page,
            position        = position,
        )

        if os.path.exists(input_path):
            os.remove(input_path)

        if not result or not result.get('success'):
            err = result.get('error', 'Unknown error') if result else 'Processor returned nothing'
            flash(f'Signing failed: {err}', 'error')
            return redirect(url_for('index'))

        logger.info(f"Signed PDF ready: signed_{filename} | SIG-ID: {result.get('sig_id')}")

        return send_file(output_path, as_attachment=True,
                         download_name=f"signed_{filename}",
                         mimetype='application/pdf')

    except Exception as e:
        logger.error(traceback.format_exc())
        flash(f'Signing error: {str(e)}', 'error')
        return redirect(url_for('index'))


@app.route('/ask_question', methods=['POST'])
def ask_question():
    try:
        question      = request.form.get('question', '').strip()
        document_text = session.get('document_text')
        filename      = session.get('filename')

        if not question:
            flash('Please enter a question', 'error')
            return redirect(url_for('index'))

        if not document_text:
            flash('No document loaded. Please upload first.', 'error')
            return redirect(url_for('index'))

        result = answer_question(document_text, question)
        return render_template('results.html', result=result, action='question',
                               filename=filename, question=question)

    except Exception as e:
        logger.error(traceback.format_exc())
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('index'))


@app.errorhandler(413)
def too_large(e):
    flash('File too large. Max 16MB.', 'error')
    return redirect(url_for('index'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)