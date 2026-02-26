#!/bin/bash

# Legal Case Argument Generator - Local Startup Script
# This script starts all services for local development

set -e

echo "🚀 Starting Legal Case Argument Generator (Local Mode)"
echo "======================================================"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}❌ Docker is not running. Please start Docker first.${NC}"
    exit 1
fi

# Check if Elasticsearch is running
if docker ps | grep -q "elasticsearch"; then
    echo -e "${GREEN}✅ Elasticsearch is already running${NC}"
else
    echo -e "${YELLOW}🔄 Starting Elasticsearch...${NC}"
    
    # Check if container exists but stopped
    if docker ps -a | grep -q "elasticsearch"; then
        docker start elasticsearch
    else
        # Create new container
        docker run -d \
            --name elasticsearch \
            -p 9200:9200 \
            -e "discovery.type=single-node" \
            -e "xpack.security.enabled=false" \
            -e "ES_JAVA_OPTS=-Xms512m -Xmx512m" \
            docker.elastic.co/elasticsearch/elasticsearch:8.11.0
        
        echo -e "${YELLOW}⏳ Waiting for Elasticsearch to start (30s)...${NC}"
        sleep 30
    fi
    
    # Verify Elasticsearch is up
    if curl -s http://localhost:9200 > /dev/null; then
        echo -e "${GREEN}✅ Elasticsearch is ready${NC}"
    else
        echo -e "${RED}❌ Elasticsearch failed to start${NC}"
        exit 1
    fi
fi

# Check if virtual environment exists
if [ ! -d "virenv" ]; then
    echo -e "${YELLOW}🔄 Creating virtual environment...${NC}"
    python3 -m venv virenv
fi

# Activate virtual environment
echo -e "${YELLOW}🔄 Activating virtual environment...${NC}"
source virenv/bin/activate

# Install dependencies
echo -e "${YELLOW}🔄 Checking dependencies...${NC}"
pip install -q -r requirements.txt

# Check if documents are indexed
echo -e "${YELLOW}🔍 Checking if legal documents are indexed...${NC}"
DOC_COUNT=$(curl -s http://localhost:9200/legal_kb/_count | python3 -c "import sys, json; print(json.load(sys.stdin).get('count', 0))" 2>/dev/null || echo "0")

if [ "$DOC_COUNT" -eq "0" ]; then
    echo -e "${YELLOW}📚 No documents found. Running ingestion...${NC}"
    echo -e "${YELLOW}   (This may take a few minutes for large document sets)${NC}"
    python ingestion/ingest.py
else
    echo -e "${GREEN}✅ Found $DOC_COUNT indexed documents${NC}"
fi

# Check Ollama (if using local LLM)
if [ "$USE_LOCAL" != "false" ]; then
    if command -v ollama &> /dev/null; then
        if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
            echo -e "${YELLOW}⚠️  Ollama is not running. Starting Ollama...${NC}"
            echo -e "${YELLOW}   Run 'ollama serve' in another terminal${NC}"
        else
            echo -e "${GREEN}✅ Ollama is running${NC}"
        fi
    else
        echo -e "${YELLOW}⚠️  Ollama not found. Install from https://ollama.com${NC}"
    fi
fi

# Run tests
echo -e "${YELLOW}🧪 Running quick tests...${NC}"
python test_local.py

# Start API server
echo ""
echo -e "${GREEN}🎉 Starting API Server...${NC}"
echo -e "${GREEN}   API will be available at: http://localhost:5000${NC}"
echo -e "${GREEN}   Frontend: Open frontend/index.html in your browser${NC}"
echo ""

python api_server.py
