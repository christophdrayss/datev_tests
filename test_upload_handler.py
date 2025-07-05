#!/usr/bin/env python3
"""
Test script for enhanced DATEV upload logging functionality
"""

import asyncio
import json
import os
from datetime import datetime
from upload_handler import UploadHandler
from fastapi import UploadFile
import tempfile

class MockUploadFile:
    """Mock UploadFile for testing"""
    def __init__(self, filename: str, content: bytes):
        self.filename = filename
        self._content = content
    
    async def read(self):
        return self._content

async def test_document_upload():
    """Test document upload with enhanced logging"""
    print("=== Testing Document Upload ===")
    
    # Create test file
    test_content = b"This is a test document content"
    mock_file = MockUploadFile("test_document.pdf", test_content)
    
    # Create upload handler
    upload_handler = UploadHandler(upload_dir="test_uploads", environment="sandbox")
    
    try:
        # Test upload (will fail due to no access token, but should log everything)
        result = await upload_handler.upload_document(
            mock_file, 
            client_id="test_client_123", 
            access_token="demo_token",
            note="Test document upload"
        )
        
        print(f"Upload result: {json.dumps(result, indent=2)}")
        
        # Check if job index was created with logs
        job_id = result["job_id"]
        job_info = upload_handler.get_job_info(job_id)
        
        if job_info and job_info.get("job_index"):
            print(f"Job index created successfully")
            print(f"Job status: {job_info['job_index'].get('status')}")
            print(f"Files count: {job_info.get('file_count')}")
        else:
            print("No job index found")
            
    except Exception as e:
        print(f"Expected error (no real access token): {str(e)}")

async def test_extf_upload():
    """Test EXTF upload with enhanced logging"""
    print("\n=== Testing EXTF Upload ===")
    
    # Create test EXTF file
    test_content = b"EXTF,2024,1,1,Test Company,Test Data"
    mock_file = MockUploadFile("test_data.extf", test_content)
    
    # Create upload handler
    upload_handler = UploadHandler(upload_dir="test_uploads", environment="sandbox")
    
    try:
        # Test upload (will fail due to no access token, but should log everything)
        result = await upload_handler.upload_extf(
            mock_file, 
            client_id="test_client_123", 
            access_token="demo_token"
        )
        
        print(f"Upload result: {json.dumps(result, indent=2)}")
        
        # Check if job index was created with logs
        job_id = result["job_id"]
        job_info = upload_handler.get_job_info(job_id)
        
        if job_info and job_info.get("job_index"):
            print(f"Job index created successfully")
            print(f"Job status: {job_info['job_index'].get('status')}")
        else:
            print("No job index found")
            
    except Exception as e:
        print(f"Expected error (no real access token): {str(e)}")

async def test_zip_upload():
    """Test ZIP upload with enhanced logging"""
    print("\n=== Testing ZIP Upload ===")
    
    # Create a simple ZIP file for testing
    import zipfile
    import tempfile
    
    temp_zip = None
    try:
        temp_zip = tempfile.NamedTemporaryFile(suffix='.zip', delete=False)
        with zipfile.ZipFile(temp_zip.name, 'w') as zip_file:
            zip_file.writestr("test_doc1.pdf", "Test document 1 content")
            zip_file.writestr("test_doc2.pdf", "Test document 2 content")
        
        # Close the temp file first
        temp_zip.close()
        
        # Read the ZIP file
        with open(temp_zip.name, 'rb') as f:
            zip_content = f.read()
        
        # Clean up temp file
        os.unlink(temp_zip.name)
        
    except Exception as e:
        print(f"Error creating test ZIP: {str(e)}")
        if temp_zip:
            temp_zip.close()
            try:
                os.unlink(temp_zip.name)
            except:
                pass
        return
    
    mock_file = MockUploadFile("test_documents.zip", zip_content)
    
    # Create upload handler
    upload_handler = UploadHandler(upload_dir="test_uploads", environment="sandbox")
    
    try:
        # Test upload (will fail due to no access token, but should log everything)
        result = await upload_handler.upload_zip(
            mock_file, 
            client_id="test_client_123", 
            access_token="demo_token"
        )
        
        print(f"Upload result: {json.dumps(result, indent=2)}")
        
        # Check if job index was created with logs
        job_id = result["job_id"]
        job_info = upload_handler.get_job_info(job_id)
        
        if job_info and job_info.get("job_index"):
            print(f"Job index created successfully")
            print(f"Job status: {job_info['job_index'].get('status')}")
            print(f"Extracted files: {job_info['job_index'].get('extracted_count')}")
        else:
            print("No job index found")
            
    except Exception as e:
        print(f"Expected error (no real access token): {str(e)}")

async def test_with_real_token():
    """Test with a real access token (if available)"""
    print("\n=== Testing with Real Token ===")
    
    # Check if we have a real access token
    access_token = os.getenv("DATEV_ACCESS_TOKEN")
    if not access_token:
        print("No DATEV_ACCESS_TOKEN environment variable found")
        print("Skipping real token test")
        return
    
    # Create test file
    test_content = b"This is a test document for real upload"
    mock_file = MockUploadFile("real_test_document.pdf", test_content)
    
    # Create upload handler
    upload_handler = UploadHandler(upload_dir="test_uploads", environment="sandbox")
    
    try:
        # Test real upload
        result = await upload_handler.upload_document(
            mock_file, 
            client_id="test_client_123", 
            access_token=access_token,
            note="Real token test"
        )
        
        print(f"Real upload result: {json.dumps(result, indent=2)}")
        
        # Check upload log
        if result.get("upload_log"):
            print("Upload log found:")
            print(f"  URL: {result['upload_log'].get('url')}")
            print(f"  Method: {result['upload_log'].get('method')}")
            print(f"  Success: {result['upload_log'].get('success')}")
            if result['upload_log'].get('response'):
                print(f"  Status Code: {result['upload_log']['response'].get('status_code')}")
        
    except Exception as e:
        print(f"Real upload failed: {str(e)}")

async def main():
    """Run all tests"""
    print("Starting DATEV Upload Handler Tests")
    print("=" * 50)
    
    # Create test uploads directory
    os.makedirs("test_uploads", exist_ok=True)
    
    # Run tests
    await test_document_upload()
    await test_extf_upload()
    await test_zip_upload()
    await test_with_real_token()
    
    print("\n" + "=" * 50)
    print("Tests completed!")
    print("Check the test_uploads directory for generated files and logs")

if __name__ == "__main__":
    asyncio.run(main()) 