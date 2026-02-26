# 🖥️ Local Development & Testing Guide

This guide covers running the entire system locally before deploying to Elastic Cloud.

---

## 📋 Prerequisites

1. **Python 3.9+**
2. **Docker** (for Elasticsearch)
3. **Ollama** (for local LLM) OR **Groq API Key** (for cloud LLM)
4. **Git**

---

## 🚀 Quick Start (5 minutes)

### Step 1: Clone and Setup

```bash
# Navigate to project
cd //wsl.localhost/Ubuntu/home/aiuser/LCAG

# Create virtual environment
python -m venv virenv

# Activate (Linux/Mac)
source virenv/bin/activate

# Activate (Windows)
virenv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Start Elasticsearch (Docker)

```bash
# Run Elasticsearch in Docker
docker run -d \
  --name elasticsearch \
  -p 9200:9200 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  -e "ES_JAVA_OPTS=-Xms512m -Xmx512m" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0

# Wait 30 seconds for it to start
sleep 30

# Verify it's running
curl http://localhost:9200
```

You should see JSON response with cluster info.

### Step 3: Configure Environment

```bash
# Copy environment template
cp .env.example .env
```

Edit `.env` file:

```env
# Use local Elasticsearch
ES_URL=http://localhost:9200

# Use local LLM (Ollama)
USE_LOCAL=true
LOCAL_MODEL=phi3:latest

# Or use cloud LLM (faster)
# USE_LOCAL=false
# GROQ_API_KEY=your_key_here
```

### Step 4: Setup Ollama (if using local LLM)

```bash
# Install Ollama (if not installed)
# Mac/Linux:
curl -fsSL https://ollama.com/install.sh | sh

# Pull a model
ollama pull phi3:latest
# or
ollama pull llama3.2:3b

# Start Ollama server
ollama serve
```

### Step 5: Ingest Legal Documents

```bash
# Make sure you have PDFs in legal_KB/ folder
ls legal_KB/

# Run ingestion
python ingestion/ingest.py
```

This will:

- Extract text from all PDFs
- Create chunks with overlap
- Generate embeddings
- Index in Elasticsearch

### Step 6: Start API Server

```bash
# Terminal 1: Start API server
python api_server.py
```

You should see:

```
🚀 Starting Legal Case API Server on port 5000
📚 Elasticsearch: Local
🌐 CORS: Enabled for all origins
```

### Step 7: Test the API

```bash
# Health check
curl http://localhost:5000/api/health

# Test analysis
curl -X POST http://localhost:5000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"facts": "Police took my brother without warrant at night"}'
```

### Step 8: Open Frontend

**Option A: Direct Open**

- Open `frontend/index.html` in your browser
- Or right-click → Open with Live Server (VS Code extension)

**Option B: Simple HTTP Server**

```bash
cd frontend
python -m http.server 3000
```

Then open http://localhost:3000

---

## 🧪 Testing Checklist

### API Tests

```bash
# 1. Health check
curl http://localhost:5000/api/health

# 2. Search documents
curl -X POST http://localhost:5000/api/search \
  -H "Content-Type: application/json" \
  -d '{"query": "section 307 ipc attempt murder"}'

# 3. Analyze case
curl -X POST http://localhost:5000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"facts": "A woman was terminated after complaining about sexual harassment"}'

# 4. Upload file
curl -X POST http://localhost:5000/api/upload \
  -F "file=@/path/to/your/document.pdf"
```

### Frontend Tests

1. **File Upload**
   - Drag and drop a PDF
   - Check it appears in file list
   - Verify text extraction in case input

2. **Case Analysis**
   - Enter case description
   - Click "Analyze Case"
   - Wait for results (30-60 seconds)
   - Check three columns appear

3. **Results Verification**
   - Petitioner score displayed
   - Respondent score displayed
   - Predicted winner shown
   - Citations verified
   - Loop holes identified

4. **Export**
   - Click "Export JSON" - file downloads
   - Click "Export PDF" - print dialog opens

5. **Chat History**
   - Analysis saves to sidebar
   - Click history item to reload
   - "New Case" clears everything

---

## 🔧 Troubleshooting

### Elasticsearch Issues

**Problem:** Connection refused

```bash
# Check if Docker is running
docker ps

# Restart Elasticsearch
docker restart elasticsearch

# Or reset completely
docker rm -f elasticsearch
docker run -d --name elasticsearch -p 9200:9200 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0
```

**Problem:** Out of memory

```bash
# Increase Docker memory limit
# Or use smaller ES instance
docker run ... -e "ES_JAVA_OPTS=-Xms256m -Xmx256m" ...
```

### LLM Issues

**Problem:** Ollama not responding

```bash
# Check if Ollama is running
ollama list

# Restart Ollama
ollama serve

# Test directly
ollama run phi3:latest "Hello"
```

**Problem:** Slow responses

- Use cloud LLM (Groq) instead: Set `USE_LOCAL=false` and add `GROQ_API_KEY`

### API Issues

**Problem:** CORS errors in browser

- Check `CORS_ORIGINS` in `.env`
- For local dev, use `CORS_ORIGINS=*`

**Problem:** Module not found

```bash
# Reinstall dependencies
pip install -r requirements.txt
```

### Frontend Issues

**Problem:** API not connecting

- Check API server is running on port 5000
- Check `API_BASE_URL` in `frontend/app.js`
- For local: should be `http://localhost:5000`

**Problem:** Styles not loading

- Open browser DevTools (F12)
- Check Console for errors
- Verify `styles.css` path is correct

---

## 📊 Performance Tips

### Speed Up Analysis

1. **Use Cloud LLM**

   ```env
   USE_LOCAL=false
   GROQ_API_KEY=your_key
   ```

   Groq is 10x faster than local Ollama

2. **Reduce Search Results**
   - Edit `search/hybrid_search.py`
   - Change `size=25` to `size=10`

3. **Use Smaller Model**
   ```env
   LOCAL_MODEL=llama3.2:3b  # Faster than phi3
   ```

### Reduce Memory Usage

1. **Smaller Elasticsearch**

   ```bash
   docker run ... -e "ES_JAVA_OPTS=-Xms256m -Xmx256m" ...
   ```

2. **Fewer Workers**
   ```bash
   python api_server.py  # Single worker for dev
   ```

---

## 🔄 Development Workflow

### Making Changes

1. **Edit code** → Save
2. **API changes:** Server auto-reloads (if debug=True)
3. **Frontend changes:** Refresh browser
4. **Test:** Run curl commands or use frontend

### Adding New Features

1. **New Agent:** Add to `agents/` folder
2. **New Endpoint:** Add to `api_server.py`
3. **New UI:** Edit `frontend/index.html` and `app.js`

### Testing Before Deploy

```bash
# 1. Test locally with Docker ES
./test_local.sh

# 2. Test with Elastic Cloud (staging)
# Edit .env with staging credentials
python api_server.py

# 3. Deploy to production
# Follow DEPLOYMENT.md
```

---

## ✅ Pre-Deployment Verification

Before deploying to Elastic Cloud, verify:

- [ ] All API endpoints respond correctly
- [ ] File upload works
- [ ] Case analysis completes without errors
- [ ] Frontend displays results properly
- [ ] Citations are verified
- [ ] Export functions work
- [ ] Chat history persists
- [ ] Mobile responsive design works

---

## 🆘 Getting Help

If stuck:

1. Check logs:

   ```bash
   # API logs
   python api_server.py  # Watch console

   # Elasticsearch logs
   docker logs elasticsearch
   ```

2. Test components individually:

   ```bash
   # Test ES connection
   python -c "from config import get_elasticsearch_config; print(get_elasticsearch_config())"

   # Test LLM
   python -c "from services.llm import ask_llm; print(ask_llm('test', 'hello'))"
   ```

3. Refer to:
   - `DEPLOYMENT.md` - Production deployment
   - `TODO.md` - Project status
   - Code comments in each file

---

**You're now ready to develop locally and deploy to Elastic Cloud! 🚀**
