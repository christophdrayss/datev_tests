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

async def example_with_real_datev_token():
    """Example using real DATEV access token"""
    print("🔐 Example: Real DATEV Integration")
    
    # Initialize upload handler with DATEV configuration
    handler = UploadHandler(
        upload_dir="datev_uploads",
        datev_base_url="https://accounting-documents.api.datev.de/platform-sandbox/v2",
        access_token="your_real_datev_access_token_here"  # Replace with actual token
    )
    
    # Create a test document
    document_content = b"This is a test invoice document for DATEV upload."
    mock_file = ExampleUploadFile("invoice_2024_001.pdf", document_content)
    
    try:
        result = await handler.upload_document(
            file=mock_file,
            client_id="your_client_id",  # Replace with actual client ID
            access_token="your_real_datev_access_token_here",  # Replace with actual token
            document_type="Rechnungseingang",  # DATEV document type
            note="Test invoice upload via API"
        )
        
        print(f"✅ Document uploaded to DATEV!")
        print(f"   Job ID: {result['job_id']}")
        print(f"   File: {result['file']}")
        print(f"   Status: {result['status']}")
        
        if result.get('datev_result'):
            print(f"   DATEV Response: {result['datev_result']}")
        
        # Get detailed job information
        job_info = handler.get_job_info(result['job_id'])
        if job_info and job_info['job_index']:
            index = job_info['job_index']
            print(f"   Job Status: {index['status']}")
            print(f"   DATEV Uploads: {len(index['datev_uploads'])}")
            
            for upload in index['datev_uploads']:
                print(f"     - Document ID: {upload['document_id']}")
                print(f"     - Uploaded at: {upload['uploaded_at']}")
        
        return result['job_id']
        
    except Exception as e:
        print(f"❌ DATEV upload failed: {str(e)}")
        return None

async def example_batch_upload_to_datev():
    """Example of batch uploading multiple documents to DATEV"""
    print("\n📦 Example: Batch Upload to DATEV")
    
    handler = UploadHandler(
        upload_dir="datev_batch_uploads",
        datev_base_url="https://accounting-documents.api.datev.de/platform-sandbox/v2",
        access_token="your_real_datev_access_token_here"  # Replace with actual token
    )
    
    # Create multiple test documents
    documents = [
        ("invoice_001.pdf", b"Invoice 001 content"),
        ("invoice_002.pdf", b"Invoice 002 content"),
        ("receipt_001.pdf", b"Receipt 001 content"),
    ]
    
    job_ids = []
    
    for filename, content in documents:
        mock_file = ExampleUploadFile(filename, content)
        
        try:
            result = await handler.upload_document(
                file=mock_file,
                client_id="your_client_id",  # Replace with actual client ID
                access_token="your_real_datev_access_token_here",  # Replace with actual token
                document_type="Rechnungseingang",
                note=f"Batch upload - {filename}"
            )
            
            job_ids.append(result['job_id'])
            print(f"✅ Uploaded {filename} -> Job ID: {result['job_id']}")
            print(f"   Status: {result['status']}")
            
        except Exception as e:
            print(f"❌ Failed to upload {filename}: {str(e)}")
    
    print(f"\n📊 Batch upload completed: {len(job_ids)} documents uploaded")
    
    # Show summary of all jobs
    for job_id in job_ids:
        job_info = handler.get_job_info(job_id)
        if job_info and job_info['job_index']:
            index = job_info['job_index']
            print(f"   Job {job_id}: {index['status']} - {len(index['datev_uploads'])} DATEV uploads")
    
    # Clean up all jobs
    for job_id in job_ids:
        if handler.cleanup_job(job_id):
            print(f"🧹 Cleaned up job: {job_id}")

async def example_zip_upload_to_datev():
    """Example of uploading ZIP file and processing extracted documents"""
    print("\n📦 Example: ZIP Upload to DATEV")
    
    handler = UploadHandler(
        upload_dir="datev_zip_uploads",
        datev_base_url="https://accounting-documents.api.datev.de/platform-sandbox/v2",
        access_token="your_real_datev_access_token_here"  # Replace with actual token
    )
    
    # Create a ZIP file with multiple documents
    import zipfile
    from io import BytesIO
    
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
        zip_file.writestr('invoice_001.pdf', b"Invoice 001 content")
        zip_file.writestr('invoice_002.pdf', b"Invoice 002 content")
        zip_file.writestr('receipt_001.jpg', b"Receipt image content")
        zip_file.writestr('expense_report.csv', b"Expense report data")
    
    mock_file = ExampleUploadFile("batch_documents.zip", zip_buffer.getvalue())
    
    try:
        result = await handler.upload_zip(
            file=mock_file,
            client_id="your_client_id",  # Replace with actual client ID
            access_token="your_real_datev_access_token_here"  # Replace with actual token
        )
        
        print(f"✅ ZIP processed and uploaded to DATEV!")
        print(f"   Job ID: {result['job_id']}")
        print(f"   ZIP File: {result['file']}")
        print(f"   Status: {result['status']}")
        print(f"   Extracted files: {len(result['extracted_files'])}")
        
        # Show DATEV upload results
        if result.get('datev_uploads'):
            print(f"   DATEV uploads: {len(result['datev_uploads'])}")
            for upload in result['datev_uploads']:
                print(f"     - {upload['file']} -> Document ID: {upload['document_id']}")
        
        # Get detailed job information
        job_info = handler.get_job_info(result['job_id'])
        if job_info and job_info['job_index']:
            index = job_info['job_index']
            print(f"   Job Status: {index['status']}")
            print(f"   Total DATEV Uploads: {len(index['datev_uploads'])}")
        
        return result['job_id']
        
    except Exception as e:
        print(f"❌ ZIP upload failed: {str(e)}")
        return None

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
    
    # Note: These examples require real DATEV credentials
    print("⚠️  Note: Some examples require real DATEV access tokens")
    print("   Replace 'your_real_datev_access_token_here' with actual tokens")
    print("   Replace 'your_client_id' with actual client IDs")
    print()
    
    # Run examples that work with demo mode
    await example_error_handling()
    await example_job_monitoring()
    
    print("\n" + "=" * 60)
    print("🎉 Integration examples completed!")
    print("\n💡 To test with real DATEV integration:")
    print("   1. Get a valid DATEV access token")
    print("   2. Get a valid client ID")
    print("   3. Update the example functions with real credentials")
    print("   4. Run the examples again")
    print("\n📋 Example usage with real credentials:")
    print("   handler = UploadHandler(")
    print("       upload_dir='uploads',")
    print("       datev_base_url='https://accounting-documents.api.datev.de/platform-sandbox/v2',")
    print("       access_token='your_real_token'")
    print("   )")

if __name__ == "__main__":
    # Run the examples
    asyncio.run(main()) 