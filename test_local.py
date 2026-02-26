#!/usr/bin/env python3
"""
Local Testing Script for Legal Case Argument Generator
Run this to verify all components are working before deployment
"""

import requests
import sys
import time
import json

# Configuration
API_BASE_URL = "http://localhost:5000"
ES_URL = "http://localhost:9200"

def test_elasticsearch():
    """Test Elasticsearch connection"""
    print("\n🔍 Testing Elasticsearch...")
    try:
        response = requests.get(ES_URL, timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Elasticsearch running: {data.get('cluster_name', 'unknown')}")
            print(f"   Version: {data.get('version', {}).get('number', 'unknown')}")
            return True
        else:
            print(f"❌ Elasticsearch returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to Elasticsearch at {ES_URL}")
        print("   Make sure Docker is running: docker start elasticsearch")
        return False
    except Exception as e:
        print(f"❌ Elasticsearch error: {e}")
        return False

def test_api_health():
    """Test API server health"""
    print("\n🔍 Testing API Server...")
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ API Server running")
            print(f"   Status: {data.get('status')}")
            print(f"   Elasticsearch: {data.get('elasticsearch')}")
            return True
        else:
            print(f"❌ API health check failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"❌ Cannot connect to API at {API_BASE_URL}")
        print("   Make sure API server is running: python api_server.py")
        return False
    except Exception as e:
        print(f"❌ API error: {e}")
        return False

def test_search():
    """Test document search"""
    print("\n🔍 Testing Document Search...")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/search",
            json={"query": "section 307 ipc attempt murder", "limit": 3},
            timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            count = len(data.get('results', []))
            print(f"✅ Search working - found {count} results")
            if count > 0:
                first = data['results'][0]
                print(f"   Top result: {first.get('law_name')} (page {first.get('page')})")
            return True
        else:
            print(f"❌ Search failed: {response.status_code}")
            print(f"   Response: {response.text[:200]}")
            return False
    except Exception as e:
        print(f"❌ Search error: {e}")
        return False

def test_analysis():
    """Test case analysis (this takes 30-60 seconds)"""
    print("\n🔍 Testing Case Analysis (this may take 30-60 seconds)...")
    print("   Sending test case: 'Police took my brother without warrant'")
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{API_BASE_URL}/api/analyze",
            json={"facts": "Police took my brother without warrant at night"},
            timeout=120
        )
        elapsed = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Analysis complete in {elapsed:.1f}s")
            
            # Check results
            petitioner = data.get('petitioner', {})
            respondent = data.get('respondent', {})
            judicial = data.get('judicial_evaluation', {})
            
            print(f"\n📊 Results:")
            print(f"   Petitioner Score: {petitioner.get('strength_score', 'N/A')}/100")
            print(f"   Respondent Score: {respondent.get('strength_score', 'N/A')}/100")
            print(f"   Predicted Winner: {judicial.get('comparative_assessment', {}).get('stronger_side', 'N/A')}")
            
            # Check citations
            citations = judicial.get('citation_verification', {})
            verified = sum(1 for c in citations.values() if c.get('status') == 'verified')
            print(f"   Citations Verified: {verified}")
            
            return True
        else:
            print(f"❌ Analysis failed: {response.status_code}")
            print(f"   Response: {response.text[:500]}")
            return False
            
    except requests.exceptions.Timeout:
        print(f"❌ Analysis timed out (120s)")
        print("   This is normal for slow LLMs. Try using Groq API for faster responses.")
        return False
    except Exception as e:
        print(f"❌ Analysis error: {e}")
        return False

def test_file_upload():
    """Test file upload (optional - requires test file)"""
    print("\n🔍 Testing File Upload...")
    print("   (Optional - create a test PDF to fully test this)")
    
    # Check if uploads directory exists
    import os
    if os.path.exists('uploads'):
        print("✅ Upload directory exists")
    else:
        print("⚠️  Upload directory not found (will be created on first upload)")
    
    return True

def main():
    """Run all tests"""
    print("=" * 60)
    print("🧪 Legal Case Argument Generator - Local Testing")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Elasticsearch", test_elasticsearch()))
    results.append(("API Server", test_api_health()))
    results.append(("Document Search", test_search()))
    results.append(("File Upload", test_file_upload()))
    results.append(("Case Analysis", test_analysis()))
    
    # Summary
    print("\n" + "=" * 60)
    print("📋 Test Summary")
    print("=" * 60)
    
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {name:<20} {status}")
    
    all_passed = all(r[1] for r in results)
    
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 All tests passed! System is ready.")
        print("   You can now:")
        print("   1. Open frontend/index.html in your browser")
        print("   2. Deploy to Elastic Cloud (see DEPLOYMENT.md)")
        return 0
    else:
        print("⚠️  Some tests failed. Check the errors above.")
        print("   Common fixes:")
        print("   - Start Elasticsearch: docker start elasticsearch")
        print("   - Start API server: python api_server.py")
        print("   - Install Ollama: ollama serve")
        return 1

if __name__ == "__main__":
    sys.exit(main())
