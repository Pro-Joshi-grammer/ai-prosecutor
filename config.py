import os
from dotenv import load_dotenv

load_dotenv()

# =============================
# LLM SETTINGS
# =============================

# True → use local LLM (Ollama)
# False → use cloud API
USE_LOCAL = os.getenv('USE_LOCAL', os.getenv('USE_LOCAL_LLM', 'true')).lower() == 'true'

# Local model (Ollama)
LOCAL_MODEL = os.getenv('LOCAL_MODEL', 'llama3.2:3b')

# Cloud API Keys
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# =============================
# ELASTICSEARCH - Multi-Environment Support
# =============================

# Option 1: Elastic Cloud (Production)
ES_CLOUD_ID = os.getenv('ES_CLOUD_ID')  # e.g., 'my-deployment:ZXVyb3BlLXdlc3Qx...'
ES_API_KEY = os.getenv('ES_API_KEY')    # API key for Elastic Cloud

# Option 2: Self-hosted/Local (Development)
ES_URL = os.getenv('ES_URL', 'http://localhost:9200')

# Option 3: Elasticsearch Service on AWS/Azure/GCP
ES_HOST = os.getenv('ES_HOST')
ES_USERNAME = os.getenv('ES_USERNAME')
ES_PASSWORD = os.getenv('ES_PASSWORD')

# Index configuration
INDEX_NAME = os.getenv('ES_INDEX_NAME', 'legal_kb')

def get_elasticsearch_config():
    """
    Returns appropriate Elasticsearch configuration based on environment
    """
    config = {
        'index_name': INDEX_NAME
    }
    
    # Priority 1: Elastic Cloud
    if ES_CLOUD_ID and ES_API_KEY:
        config['cloud_id'] = ES_CLOUD_ID
        config['api_key'] = ES_API_KEY
        config['connection_type'] = 'cloud'
    
    # Priority 2: Hosted with auth
    elif ES_HOST and ES_USERNAME and ES_PASSWORD:
        config['hosts'] = [ES_HOST]
        config['basic_auth'] = (ES_USERNAME, ES_PASSWORD)
        config['connection_type'] = 'hosted'
    
    # Priority 3: Local/Self-hosted
    else:
        config['hosts'] = [ES_URL]
        config['connection_type'] = 'local'
    
    return config

# =============================
# API SERVER SETTINGS
# =============================

API_PORT = int(os.getenv('PORT', 5000))
API_HOST = os.getenv('API_HOST', '0.0.0.0')
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'

# CORS settings
CORS_ORIGINS = os.getenv('CORS_ORIGINS', '*').split(',')

# =============================
# FRONTEND SETTINGS
# =============================

FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000')
API_BASE_URL = os.getenv('API_BASE_URL', 'http://localhost:5000')

# =============================
# FILE UPLOAD SETTINGS
# =============================

MAX_FILE_SIZE = int(os.getenv('MAX_FILE_SIZE', 16 * 1024 * 1024))  # 16MB
UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt'}

# =============================
# CACHE SETTINGS
# =============================

CACHE_ENABLED = os.getenv('CACHE_ENABLED', 'true').lower() == 'true'
CACHE_TTL = int(os.getenv('CACHE_TTL', 3600))  # 1 hour

# =============================
# LOGGING
# =============================

LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_FORMAT = os.getenv('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
