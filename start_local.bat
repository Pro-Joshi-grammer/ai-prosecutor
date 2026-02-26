@echo off
echo ========================================
echo Legal Case Argument Generator - Local Startup
echo ========================================
echo.

:: Check if Docker is running
docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not running. Please start Docker Desktop first.
    exit /b 1
)

:: Check if Elasticsearch is running
docker ps | findstr "elasticsearch" >nul
if errorlevel 1 (
    echo [INFO] Starting Elasticsearch...
    
    :: Check if container exists but stopped
    docker ps -a | findstr "elasticsearch" >nul
    if errorlevel 1 (
        :: Create new container
        docker run -d --name elasticsearch -p 9200:9200 -e "discovery.type=single-node" -e "xpack.security.enabled=false" -e "ES_JAVA_OPTS=-Xms512m -Xmx512m" docker.elastic.co/elasticsearch/elasticsearch:8.11.0
    ) else (
        docker start elasticsearch
    )
    
    echo [INFO] Waiting for Elasticsearch to start (30s)...
    timeout /t 30 /nobreak >nul
    
    :: Verify Elasticsearch is up
    curl -s http://localhost:9200 >nul
    if errorlevel 1 (
        echo [ERROR] Elasticsearch failed to start
        exit /b 1
    )
    echo [OK] Elasticsearch is ready
) else (
    echo [OK] Elasticsearch is already running
)

:: Check if virtual environment exists
if not exist "virenv" (
    echo [INFO] Creating virtual environment...
    python -m venv virenv
)

:: Activate virtual environment and install dependencies
echo [INFO] Activating virtual environment...
call virenv\Scripts\activate.bat

echo [INFO] Checking dependencies...
pip install -q -r requirements.txt

:: Check if documents are indexed
echo [INFO] Checking if legal documents are indexed...
for /f "tokens=*" %%a in ('curl -s http://localhost:9200/legal_kb/_count 2^>nul ^| findstr "count"') do (
    set "doc_count=%%a"
)

if not defined doc_count (
    echo [INFO] No documents found. Running ingestion...
    python ingestion\ingest.py
) else (
    echo [OK] Documents are indexed
)

:: Run tests
echo [INFO] Running quick tests...
python test_local.py

:: Start API server
echo.
echo ========================================
echo [OK] Starting API Server...
echo API will be available at: http://localhost:5000
echo Frontend: Open frontend/index.html in your browser
echo ========================================
echo.

python api_server.py
