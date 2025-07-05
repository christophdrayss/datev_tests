#!/usr/bin/env python3
"""
Simple test script for DATEV Document Upload Service
"""

import requests
import json
import os
from pathlib import Path

# Test configuration
BASE_URL = "http://localhost:8000"
TEST_FILE_PATH = "test_document.pdf"

def test_health_endpoint():
    """Test the health check endpoint"""
    print("Testing health endpoint...")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            print("✅ Health endpoint working")
            return True
        else:
            print(f"❌ Health endpoint failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend server. Is it running?")
        return False

def test_clients_endpoint():
    """Test the clients endpoint"""
    print("Testing clients endpoint...")
    try:
        response = requests.get(f"{BASE_URL}/clients")
        if response.status_code == 200:
            print("✅ Clients endpoint working")
            data = response.json()
            print(f"   Found {len(data.get('clients', []))} clients")
            return True
        else:
            print(f"❌ Clients endpoint failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend server")
        return False

def test_document_types_endpoint():
    """Test the document types endpoint"""
    print("Testing document types endpoint...")
    try:
        # Use a dummy client ID for testing
        client_id = "test-client-id"
        response = requests.get(f"{BASE_URL}/clients/{client_id}/document-types")
        if response.status_code == 200:
            print("✅ Document types endpoint working")
            data = response.json()
            print(f"   Found {len(data.get('document_types', []))} document types")
            return True
        else:
            print(f"❌ Document types endpoint failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend server")
        return False

def test_upload_endpoint():
    """Test the upload endpoint"""
    print("Testing upload endpoint...")
    
    # Create a test file if it doesn't exist
    if not os.path.exists(TEST_FILE_PATH):
        print(f"Creating test file: {TEST_FILE_PATH}")
        with open(TEST_FILE_PATH, 'w') as f:
            f.write("This is a test document for DATEV upload testing.")
    
    try:
        with open(TEST_FILE_PATH, 'rb') as f:
            files = {'file': f}
            data = {
                'client_id': 'test-client-id',
                'document_type': 'test-doc-type',
                'note': 'Test upload from automated test',
                'environment': 'sandbox'
            }
            
            response = requests.post(f"{BASE_URL}/upload", files=files, data=data)
            if response.status_code == 200:
                print("✅ Upload endpoint working")
                return True
            else:
                print(f"❌ Upload endpoint failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return False
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend server")
        return False
    except FileNotFoundError:
        print(f"❌ Test file not found: {TEST_FILE_PATH}")
        return False

def test_frontend_files():
    """Test if frontend files exist"""
    print("Testing frontend files...")
    
    frontend_dir = Path("frontend")
    required_files = [
        "package.json",
        "src/App.js",
        "src/index.js",
        "public/index.html"
    ]
    
    all_exist = True
    for file_path in required_files:
        full_path = frontend_dir / file_path
        if full_path.exists():
            print(f"✅ {file_path}")
        else:
            print(f"❌ {file_path} - Missing")
            all_exist = False
    
    return all_exist

def test_python_dependencies():
    """Test if Python dependencies are installed"""
    print("Testing Python dependencies...")
    
    required_packages = [
        'fastapi',
        'uvicorn',
        'httpx',
        'aiofiles',
        'PIL'
    ]
    
    all_installed = True
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package} - Not installed")
            all_installed = False
    
    return all_installed

def main():
    """Run all tests"""
    print("DATEV Document Upload Service - Test Suite")
    print("=" * 50)
    
    tests = [
        ("Python Dependencies", test_python_dependencies),
        ("Frontend Files", test_frontend_files),
        ("Health Endpoint", test_health_endpoint),
        ("Clients Endpoint", test_clients_endpoint),
        ("Document Types Endpoint", test_document_types_endpoint),
        ("Upload Endpoint", test_upload_endpoint),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n{test_name}:")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} - Error: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The application is ready to use.")
    else:
        print("⚠️  Some tests failed. Please check the issues above.")
    
    # Cleanup
    if os.path.exists(TEST_FILE_PATH):
        try:
            os.remove(TEST_FILE_PATH)
            print(f"\nCleaned up test file: {TEST_FILE_PATH}")
        except:
            pass

if __name__ == "__main__":
    main() 