"""
Example usage of DATEV Upload Handler
Shows how to integrate the upload handler into your application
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

async def example_document_upload():
    """Example of uploading a document"""
    print("📄 Example: Document Upload")
    
    # Initialize upload handler
    handler = UploadHandler(upload_dir="example_uploads")
    
    # Create a mock document file
    document_content = b"This is an example invoice document for DATEV."
    mock_file = ExampleUploadFile("invoice_2024_001.pdf", document_content)
    
    try:
        # Upload the document
        result = await handler.upload_document(
            file=mock_file,
            client_id="client_12345",
            access_token="your_datev_access_token",
            document_type="invoice",
            note="Q1 2024 invoice for client"
        )
        
        print(f"✅ Document uploaded successfully!")
        print(f"   Job ID: {result['job_id']}")
        print(f"   File: {result['file']}")
        print(f"   Status: {result['status']}")
        
        # Get job information
        job_info = handler.get_job_info(result['job_id'])
        if job_info:
            print(f"   Files in job: {job_info['file_count']}")
        
        return result['job_id']
        
    except Exception as e:
        print(f"❌ Upload failed: {str(e)}")
        return None

async def example_extf_upload():
    """Example of uploading an EXTF file"""
    print("\n📊 Example: EXTF Upload")
    
    handler = UploadHandler(upload_dir="example_uploads")
    
    # Create a mock EXTF file
    extf_content = b"EXTF file content for DATEV accounting data import."
    mock_file = ExampleUploadFile("accounting_data.extf", extf_content)
    
    try:
        result = await handler.upload_extf(
            file=mock_file,
            client_id="client_12345",
            access_token="your_datev_access_token"
        )
        
        print(f"✅ EXTF file uploaded successfully!")
        print(f"   Job ID: {result['job_id']}")
        print(f"   File: {result['file']}")
        print(f"   Status: {result['status']}")
        
        return result['job_id']
        
    except Exception as e:
        print(f"❌ EXTF upload failed: {str(e)}")
        return None

async def example_zip_upload():
    """Example of uploading a ZIP file with multiple documents"""
    print("\n📦 Example: ZIP Upload")
    
    handler = UploadHandler(upload_dir="example_uploads")
    
    # Create a mock ZIP file with multiple documents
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
            client_id="client_12345",
            access_token="your_datev_access_token"
        )
        
        print(f"✅ ZIP file uploaded and extracted successfully!")
        print(f"   Job ID: {result['job_id']}")
        print(f"   File: {result['file']}")
        print(f"   Status: {result['status']}")
        print(f"   Extracted files: {len(result['extracted_files'])}")
        for file_name in result['extracted_files']:
            print(f"     - {file_name}")
        
        return result['job_id']
        
    except Exception as e:
        print(f"❌ ZIP upload failed: {str(e)}")
        return None

async def example_batch_processing():
    """Example of processing multiple uploads in batch"""
    print("\n🔄 Example: Batch Processing")
    
    handler = UploadHandler(upload_dir="example_uploads")
    
    # Create multiple test files
    files_to_upload = [
        ("document1.pdf", b"Document 1 content"),
        ("document2.pdf", b"Document 2 content"),
        ("document3.pdf", b"Document 3 content"),
    ]
    
    job_ids = []
    
    for filename, content in files_to_upload:
        mock_file = ExampleUploadFile(filename, content)
        
        try:
            result = await handler.upload_document(
                file=mock_file,
                client_id="client_12345",
                access_token="your_datev_access_token",
                document_type="document",
                note=f"Batch upload - {filename}"
            )
            
            job_ids.append(result['job_id'])
            print(f"✅ Uploaded {filename} -> Job ID: {result['job_id']}")
            
        except Exception as e:
            print(f"❌ Failed to upload {filename}: {str(e)}")
    
    print(f"\n📊 Batch processing completed: {len(job_ids)} files uploaded")
    
    # Clean up all jobs
    for job_id in job_ids:
        if handler.cleanup_job(job_id):
            print(f"🧹 Cleaned up job: {job_id}")

async def example_integration_with_fastapi():
    """Example of how to integrate with FastAPI endpoints"""
    print("\n🌐 Example: FastAPI Integration")
    
    # This shows how you would use the upload handler in FastAPI endpoints
    handler = UploadHandler(upload_dir="example_uploads")
    
    # Simulate FastAPI endpoint logic
    async def simulate_fastapi_upload(file: UploadFile, client_id: str, access_token: str):
        """Simulate FastAPI upload endpoint"""
        try:
            if file.filename.lower().endswith('.extf'):
                result = await handler.upload_extf(file, client_id, access_token)
            elif file.filename.lower().endswith('.zip'):
                result = await handler.upload_zip(file, client_id, access_token)
            else:
                result = await handler.upload_document(file, client_id, access_token)
            
            return {"success": True, "result": result}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # Test the simulated endpoint
    test_file = ExampleUploadFile("test_document.pdf", b"Test content")
    result = await simulate_fastapi_upload(test_file, "client_123", "token_456")
    
    if result["success"]:
        print(f"✅ FastAPI integration successful!")
        print(f"   Job ID: {result['result']['job_id']}")
    else:
        print(f"❌ FastAPI integration failed: {result['error']}")

async def main():
    """Run all examples"""
    print("🚀 DATEV Upload Handler - Usage Examples")
    print("=" * 60)
    
    # Run examples
    await example_document_upload()
    await example_extf_upload()
    await example_zip_upload()
    await example_batch_processing()
    await example_integration_with_fastapi()
    
    print("\n" + "=" * 60)
    print("🎉 All examples completed!")
    print("\n💡 Tips:")
    print("   - Replace 'your_datev_access_token' with actual DATEV tokens")
    print("   - Implement proper error handling in production")
    print("   - Add file validation and security checks")
    print("   - Consider implementing retry logic for failed uploads")
    print("   - Add monitoring and logging for production use")

if __name__ == "__main__":
    # Run the examples
    asyncio.run(main()) 