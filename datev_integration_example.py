"""
Example: DATEV Integration with Upload Handler
Shows how to use the upload handler with real DATEV API integration
"""

import asyncio
import os
from upload_handler import UploadHandler
from fastapi import UploadFile
from io import BytesIO

class ExampleUploadFile:
    """Example UploadFile for demonstration"""
    def __init__(self, filename: str, content: bytes):
        self.filename = filename
        self.content = content
    
    async def read(self):
        return self.content

async def example_error_handling():
    """Example of error handling and job status tracking"""
    print("\n⚠️ Example: Error Handling")
    
    handler = UploadHandler(upload_dir="datev_error_uploads")
    
    # Test with invalid access token
    document_content = b"Test document for error handling"
    mock_file = ExampleUploadFile("error_test.pdf", document_content)
    
    try:
        result = await handler.upload_document(
            file=mock_file,
            client_id="invalid_client",
            access_token="invalid_token",
            document_type="test",
            note="Testing error handling"
        )
        
        print(f"✅ Document saved locally (demo mode)")
        print(f"   Job ID: {result['job_id']}")
        print(f"   Status: {result['status']}")
        
        # Check job index for error information
        job_info = handler.get_job_info(result['job_id'])
        if job_info and job_info['job_index']:
            index = job_info['job_index']
            print(f"   Job Status: {index['status']}")
            print(f"   Errors: {len(index['errors'])}")
            
            if index['errors']:
                for error in index['errors']:
                    print(f"     - Error: {error['error']}")
                    print(f"     - Time: {error['timestamp']}")
        
        # Clean up
        handler.cleanup_job(result['job_id'])
        
    except Exception as e:
        print(f"❌ Expected error occurred: {str(e)}")

async def example_job_monitoring():
    """Example of monitoring job status and progress"""
    print("\n📊 Example: Job Monitoring")
    
    handler = UploadHandler(upload_dir="datev_monitoring")
    
    # Create a test job
    document_content = b"Test document for monitoring"
    mock_file = ExampleUploadFile("monitor_test.pdf", document_content)
    
    result = await handler.upload_document(
        file=mock_file,
        client_id="test_client",
        access_token="demo_token",
        document_type="monitoring_test",
        note="Testing job monitoring"
    )
    
    job_id = result['job_id']
    print(f"✅ Job created: {job_id}")
    
    # Monitor job status
    job_info = handler.get_job_info(job_id)
    if job_info and job_info['job_index']:
        index = job_info['job_index']
        print(f"📊 Job Status Report:")
        print(f"   Job ID: {index['job_id']}")
        print(f"   Type: {index['job_type']}")
        print(f"   Status: {index['status']}")
        print(f"   Created: {index['created_at']}")
        print(f"   Updated: {index['updated_at']}")
        print(f"   Files: {len(index['files'])}")
        print(f"   DATEV Uploads: {len(index['datev_uploads'])}")
        print(f"   Errors: {len(index['errors'])}")
        
        # Show file details
        if index['files']:
            print(f"   File Details:")
            for file_info in index['files']:
                print(f"     - {file_info['name']} ({file_info['size']} bytes)")
                print(f"       Uploaded: {file_info['uploaded_at']}")
        
        # Show DATEV upload details
        if index['datev_uploads']:
            print(f"   DATEV Upload Details:")
            for upload in index['datev_uploads']:
                print(f"     - Document ID: {upload['document_id']}")
                print(f"       Uploaded: {upload['uploaded_at']}")
    
    # Clean up
    handler.cleanup_job(job_id)
    print(f"🧹 Job cleaned up: {job_id}")

async def main():
    """Run all DATEV integration examples"""
    print("🚀 DATEV Upload Handler - Integration Examples")
    print("=" * 60)
    
    # Run examples that work with demo mode
    await example_error_handling()
    await example_job_monitoring()
    
    print("\n" + "=" * 60)
    print("🎉 Integration examples completed!")
    print("\n💡 To test with real DATEV integration:")
    print("   1. Get a valid DATEV access token")
    print("   2. Get a valid client ID")
    print("   3. Update the handler with real credentials")
    print("   4. Run the examples again")

if __name__ == "__main__":
    # Run the examples
    asyncio.run(main()) 