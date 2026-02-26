"""
Legal Case Argument Generator - Backend API Server
Compatible with Elastic Cloud and cloud deployment
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import json
from datetime import datetime
import uuid

from router import route_query, route_case_analysis
from services.argument_engine import generate_case_arguments, format_case_output
from config import ES_URL, ES_CLOUD_ID, ES_API_KEY, INDEX_NAME

app = Flask(__name__)
CORS(app)  # Enable CORS for all domains

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    """Serve the frontend"""
    return send_from_directory('frontend', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    """Serve static files"""
    return send_from_directory('frontend', path)

# Health check endpoint
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check for load balancers"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0',
        'elasticsearch': 'connected' if check_es_connection() else 'disconnected'
    })

def check_es_connection():
    """Check Elasticsearch connection"""
    try:
        from elasticsearch import Elasticsearch
        if ES_CLOUD_ID:
            es = Elasticsearch(
                cloud_id=ES_CLOUD_ID,
                api_key=ES_API_KEY,
                request_timeout=10
            )
        else:
            es = Elasticsearch(ES_URL, request_timeout=10)
        return es.ping()
    except:
        return False

# Analyze case endpoint
@app.route('/api/analyze', methods=['POST'])
def analyze_case():
    """
    Analyze a legal case and generate arguments for both sides
    
    Request Body:
    {
        "facts": "Case description",
        "files": ["uploaded_file1.pdf", "uploaded_file2.pdf"] (optional)
    }
    
    Response:
    {
        "case_id": "uuid",
        "timestamp": "iso_timestamp",
        "petitioner": {...},
        "respondent": {...},
        "judicial_evaluation": {...},
        "summary": {...}
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'facts' not in data:
            return jsonify({
                'error': 'Missing required field: facts',
                'message': 'Please provide case facts/description'
            }), 400
        
        facts = data.get('facts', '').strip()
        if not facts:
            return jsonify({
                'error': 'Empty facts',
                'message': 'Case facts cannot be empty'
            }), 400
        
        # Generate case analysis
        result = generate_case_arguments(facts, verbose=False)
        
        # Add metadata
        response = {
            'case_id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'facts': facts,
            'files_processed': data.get('files', []),
            **result
        }
        
        return jsonify(response), 200
        
    except Exception as e:
        app.logger.error(f'Analysis error: {str(e)}')
        return jsonify({
            'error': 'Analysis failed',
            'message': str(e)
        }), 500

# Quick analysis endpoint (for simpler queries)
@app.route('/api/quick-analyze', methods=['POST'])
def quick_analyze():
    """
    Quick analysis without full multi-agent pipeline
    """
    try:
        data = request.get_json()
        facts = data.get('facts', '').strip()
        
        if not facts:
            return jsonify({'error': 'Empty facts'}), 400
        
        # Use router for simpler routing
        result = route_query(facts)
        
        if isinstance(result, dict):
            return jsonify(result), 200
        else:
            return jsonify({
                'response': result,
                'type': 'text'
            }), 200
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# File upload endpoint
@app.route('/api/upload', methods=['POST'])
def upload_file():
    """
    Upload and process case files
    
    Supports: PDF, DOC, DOCX, TXT
    """
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'Empty filename'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({
                'error': 'Invalid file type',
                'allowed': list(ALLOWED_EXTENSIONS)
            }), 400
        
        # Secure filename and save
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)
        
        # Extract text based on file type
        extracted_text = extract_text_from_file(filepath, filename)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'stored_as': unique_filename,
            'extractedText': extracted_text[:2000] if extracted_text else None,  # Limit preview
            'fileSize': os.path.getsize(filepath),
            'uploadedAt': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        app.logger.error(f'Upload error: {str(e)}')
        return jsonify({'error': str(e)}), 500

def extract_text_from_file(filepath, original_filename):
    """Extract text content from uploaded files"""
    ext = original_filename.rsplit('.', 1)[1].lower()
    
    try:
        if ext == 'pdf':
            import pdfplumber
            with pdfplumber.open(filepath) as pdf:
                text = ''
                for page in pdf.pages[:5]:  # First 5 pages only
                    text += page.extract_text() or ''
                return text
        
        elif ext in ['doc', 'docx']:
            try:
                import docx
                doc = docx.Document(filepath)
                return '\n'.join([para.text for para in doc.paragraphs])
            except ImportError:
                return "DOCX extraction requires python-docx package"
        
        elif ext == 'txt':
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        
        return None
        
    except Exception as e:
        app.logger.error(f'Text extraction error: {str(e)}')
        return None

# Search legal documents endpoint
@app.route('/api/search', methods=['POST'])
def search_documents():
    """
    Search legal knowledge base
    
    Request Body:
    {
        "query": "search query",
        "filters": {
            "domain": "criminal",
            "law_name": "IPC"
        },
        "limit": 10
    }
    """
    try:
        data = request.get_json()
        query = data.get('query', '').strip()
        
        if not query:
            return jsonify({'error': 'Empty query'}), 400
        
        from search.hybrid_search import hybrid_search
        
        results = hybrid_search(query)
        
        # Format results
        formatted_results = []
        for hit in results:
            source = hit['_source']
            formatted_results.append({
                'id': hit['_id'],
                'score': hit['_score'],
                'law_name': source.get('law_name'),
                'domain': source.get('domain'),
                'page': source.get('page'),
                'citations': source.get('citations', []),
                'text_preview': source.get('text', '')[:500] + '...' if len(source.get('text', '')) > 500 else source.get('text', '')
            })
        
        return jsonify({
            'query': query,
            'total_results': len(formatted_results),
            'results': formatted_results
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Get case history endpoint
@app.route('/api/history', methods=['GET'])
def get_history():
    """Get user's case history (from session or database)"""
    # This is a placeholder - in production, use database
    return jsonify({
        'history': [],
        'message': 'History feature requires database integration'
    })

# Export case endpoint
@app.route('/api/export/<case_id>', methods=['GET'])
def export_case(case_id):
    """
    Export case analysis in various formats
    """
    format_type = request.args.get('format', 'json')
    
    # In production, fetch from database
    return jsonify({
        'error': 'Case not found',
        'message': 'Export feature requires database integration'
    }), 404

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(413)
def too_large(error):
    return jsonify({'error': 'File too large', 'max_size': '16MB'}), 413

if __name__ == '__main__':
    # Get port from environment variable (for cloud deployment)
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    
    print(f"🚀 Starting Legal Case API Server on port {port}")
    print(f"📚 Elasticsearch: {'Cloud' if ES_CLOUD_ID else 'Local'}")
    print(f"🌐 CORS: Enabled for all origins")
    
    app.run(host='0.0.0.0', port=port, debug=debug)
