# 🚀 Deployment Guide - Legal Case Argument Generator

## Overview

This guide covers deploying the Legal Case Argument Generator to:

- **Elastic Cloud** (Elasticsearch)
- **Heroku/Railway/Render** (Backend API)
- **Vercel/Netlify** (Frontend)
- **Self-hosted** (Docker/VPS)

---

## 📋 Prerequisites

1. **Elasticsearch** (Elastic Cloud or self-hosted)
2. **Python 3.9+** (for backend)
3. **Node.js** (optional, for frontend development)
4. **Git** (for deployment)

---

## 🔧 Step 1: Environment Setup

### 1.1 Copy Environment Template

```bash
cp .env.example .env
```

### 1.2 Configure Environment Variables

#### For Elastic Cloud (Recommended)

```env
# Elasticsearch
ES_CLOUD_ID=your-deployment:ZXVyb3BlLXdlc3Qx...
ES_API_KEY=your_api_key_here

# LLM (Use cloud for production)
USE_LOCAL=false
GROQ_API_KEY=your_groq_key
```

#### For Self-hosted Elasticsearch

```env
ES_URL=https://your-es-server:9200
ES_USERNAME=elastic
ES_PASSWORD=your_password
```

---

## ☁️ Step 2: Deploy Elasticsearch

### Option A: Elastic Cloud (Recommended)

1. Sign up at [elastic.co/cloud](https://www.elastic.co/cloud)
2. Create a deployment
3. Get your `Cloud ID` and `API Key` from the dashboard
4. Add to `.env`:
   ```env
   ES_CLOUD_ID=your-deployment:...
   ES_API_KEY=your_api_key
   ```

### Option B: AWS Elasticsearch Service

1. Create domain in AWS Console
2. Configure access policies
3. Get endpoint URL
4. Add to `.env`:
   ```env
   ES_HOST=https://your-domain.region.es.amazonaws.com
   ES_USERNAME=master_user
   ES_PASSWORD=master_password
   ```

### Option C: Self-hosted

```bash
# Using Docker
docker run -p 9200:9200 -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0
```

---

## 🖥️ Step 3: Deploy Backend API

### Option A: Heroku

```bash
# Install Heroku CLI
heroku login

# Create app
heroku create legal-case-api

# Add environment variables
heroku config:set ES_CLOUD_ID=your_cloud_id
heroku config:set ES_API_KEY=your_api_key
heroku config:set USE_LOCAL=false
heroku config:set GROQ_API_KEY=your_key

# Deploy
git push heroku main
```

### Option B: Railway

1. Connect GitHub repo to Railway
2. Add environment variables in dashboard
3. Deploy automatically on push

### Option C: Render

```yaml
# render.yaml
services:
  - type: web
    name: legal-case-api
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn api_server:app
    envVars:
      - key: ES_CLOUD_ID
        sync: false
      - key: ES_API_KEY
        sync: false
```

### Option D: Self-hosted (Docker)

```dockerfile
# Dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["gunicorn", "api_server:app", "--bind", "0.0.0.0:5000", "--workers", "2"]
```

```bash
# Build and run
docker build -t legal-case-api .
docker run -p 5000:5000 --env-file .env legal-case-api
```

---

## 🎨 Step 4: Deploy Frontend

### Option A: Vercel (Recommended)

```bash
# Install Vercel CLI
npm i -g vercel

# Deploy
cd frontend
vercel
```

Or connect GitHub repo to Vercel dashboard.

### Option B: Netlify

```bash
# Install Netlify CLI
npm i -g netlify-cli

# Deploy
cd frontend
netlify deploy --prod --dir .
```

### Option C: GitHub Pages

1. Push frontend to `gh-pages` branch
2. Enable GitHub Pages in repo settings
3. Update `API_BASE_URL` in `app.js` to point to your deployed API

---

## 🔗 Step 5: Connect Frontend to Backend

### Update Frontend Configuration

In `frontend/app.js`, the API URL is auto-detected:

```javascript
const API_BASE_URL =
  window.location.hostname === "localhost" ? "http://localhost:5000" : ""; // Uses relative URL for same-origin deployment
```

### For Separate Deployments

If frontend and backend are on different domains:

```javascript
// frontend/app.js
const API_BASE_URL = "https://your-api-domain.com";
```

And enable CORS in `api_server.py`:

```python
CORS(app, origins=['https://your-frontend-domain.com'])
```

---

## 📊 Step 6: Verify Deployment

### Health Check

```bash
curl https://your-api-domain.com/api/health
```

Expected response:

```json
{
  "status": "healthy",
  "elasticsearch": "connected"
}
```

### Test Analysis

```bash
curl -X POST https://your-api-domain.com/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"facts": "A woman was terminated after complaining about harassment"}'
```

---

## 🔒 Security Checklist

- [ ] Use HTTPS for all communications
- [ ] Store API keys in environment variables (never in code)
- [ ] Enable authentication for Elasticsearch
- [ ] Set up CORS properly (restrict to your frontend domain)
- [ ] Use strong passwords for all services
- [ ] Enable logging and monitoring
- [ ] Set up rate limiting (add Flask-Limiter)

---

## 📈 Scaling Considerations

### Horizontal Scaling

- Use multiple Gunicorn workers
- Deploy behind a load balancer
- Use Redis for caching (add Flask-Caching)

### Elasticsearch Optimization

- Use appropriate instance sizes
- Enable index lifecycle management
- Monitor query performance

### LLM Optimization

- Use cloud LLM APIs for production (faster, more reliable)
- Implement request queuing for high load
- Add response caching

---

## 🐛 Troubleshooting

### Elasticsearch Connection Issues

```bash
# Test connection
curl -u username:password https://your-es-host:9200
```

### CORS Errors

- Check `CORS_ORIGINS` in backend environment
- Ensure frontend domain is allowed

### File Upload Issues

- Check `MAX_FILE_SIZE` setting
- Verify upload directory permissions

### LLM Timeout

- Increase Gunicorn timeout: `--timeout 120`
- Use cloud LLM for faster responses

---

## 📚 Additional Resources

- [Elastic Cloud Documentation](https://www.elastic.co/guide/en/cloud/current/index.html)
- [Flask Deployment Options](https://flask.palletsprojects.com/en/2.0.x/deploying/)
- [Gunicorn Configuration](https://docs.gunicorn.org/en/stable/configure.html)

---

## ✅ Post-Deployment Checklist

- [ ] Health check endpoint responds correctly
- [ ] File upload works
- [ ] Case analysis returns results
- [ ] Citations are verified
- [ ] Frontend displays results correctly
- [ ] Export functions work
- [ ] Chat history persists
- [ ] Mobile responsive design works
