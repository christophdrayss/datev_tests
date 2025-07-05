# DATEV Upload Handler

This module provides standalone upload functions for DATEV document processing, extracted from the main FastAPI application. It allows you to test and use the upload functionality independently without starting the server.

## Files Created

1. **`upload_handler.py`** - Main upload handler class with all upload functions
2. **`test_upload_handler.py`** - Comprehensive test suite for the upload functions
3. **`example_usage.py`** - Examples showing how to use the upload handler
4. **`UPLOAD_HANDLER_README.md`** - This documentation file

## Features

### Upload Functions

- **Document Upload** (`upload_document`) - Upload individual documents (PDF, images, etc.)
- **EXTF Upload** (`upload_extf`) - Upload DATEV EXTF files for accounting data
- **ZIP Upload** (`upload_zip`) - Upload and extract ZIP files containing multiple documents

### Additional Features

- **Job Management** - Each upload creates a unique job with UUID
- **File Validation** - Validates file types and extensions
- **Cleanup Functions** - Remove job folders and files
- **Job Information** - Get details about uploaded jobs
- **Comprehensive Logging** - Detailed logging for debugging

## Quick Start

### 1. Basic Usage

```python
from upload_handler import UploadHandler

# Initialize the handler
handler = UploadHandler(upload_dir="uploads")

# Upload a document
result = await handler.upload_document(
    file=upload_file,
    client_id="your_client_id",
    access_token="your_datev_token",
    document_type="invoice",
    note="Optional note"
)
```

### 2. Running Tests

Test all upload functions independently:

```bash
python test_upload_handler.py
```

This will run comprehensive tests including:
- Document upload functionality
- EXTF file upload
- ZIP file extraction
- Error handling for invalid files
- Cleanup functionality

### 3. Running Examples

See usage examples:

```bash
python example_usage.py
```

## API Reference

### UploadHandler Class

#### Constructor
```python
UploadHandler(upload_dir: str = "uploads")
```

#### Methods

##### `upload_document(file, client_id, access_token, document_type=None, note=None)`
Upload a document file to DATEV.

**Parameters:**
- `file`: UploadFile object
- `client_id`: DATEV client ID
- `access_token`: DATEV access token
- `document_type`: Optional document type
- `note`: Optional note for the document

**Returns:** Dict with job information

##### `upload_extf(file, client_id, access_token)`
Upload an EXTF file to DATEV.

**Parameters:**
- `file`: UploadFile object (must have .extf extension)
- `client_id`: DATEV client ID
- `access_token`: DATEV access token

**Returns:** Dict with job information

##### `upload_zip(file, client_id, access_token)`
Upload and extract a ZIP file.

**Parameters:**
- `file`: UploadFile object (must have .zip extension)
- `client_id`: DATEV client ID
- `access_token`: DATEV access token

**Returns:** Dict with job information and extracted files list

##### `cleanup_job(job_id)`
Remove a job folder and all its contents.

**Parameters:**
- `job_id`: The job ID to clean up

**Returns:** True if successful, False otherwise

##### `get_job_info(job_id)`
Get information about a specific job.

**Parameters:**
- `job_id`: The job ID to get info for

**Returns:** Dict with job information or None if not found

## Integration with FastAPI

The upload handler can be easily integrated into your FastAPI endpoints:

```python
from fastapi import FastAPI, UploadFile, File, Form
from upload_handler import UploadHandler

app = FastAPI()
handler = UploadHandler()

@app.post("/upload-document")
async def upload_document(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    access_token: str = Form(...)
):
    return await handler.upload_document(file, client_id, access_token)

@app.post("/upload-extf")
async def upload_extf(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    access_token: str = Form(...)
):
    return await handler.upload_extf(file, client_id, access_token)

@app.post("/upload-zip")
async def upload_zip(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    access_token: str = Form(...)
):
    return await handler.upload_zip(file, client_id, access_token)
```

## Testing

### Running Tests
```bash
python test_upload_handler.py
```

### Test Coverage
The test suite covers:
- ✅ Document upload functionality
- ✅ EXTF file upload
- ✅ ZIP file extraction
- ✅ File type validation
- ✅ Error handling
- ✅ Cleanup functionality
- ✅ Job information retrieval

### Test Output Example
```
🚀 Starting DATEV Upload Handler Tests
==================================================

=== Testing Document Upload ===
✅ Document upload successful!
   Job ID: fce36092-74a0-470c-b23c-ed45a5d945d5
   File: test_document.pdf
   Status: saved and ready for DATEV upload
   Upload Type: document

=== Testing EXTF Upload ===
✅ EXTF upload successful!
   Job ID: d409402f-3fcf-4cc4-9363-e784ea1ce284
   File: test_file.extf
   Status: saved and ready for DATEV EXTF upload

=== Testing ZIP Upload ===
✅ ZIP upload successful!
   Job ID: 41c75731-8e67-4096-a4ed-45856c2d6040
   File: test_files.zip
   Status: ZIP extracted and ready for processing
   Extracted files: 4

📊 Test Summary:
   Document Upload: ✅ PASSED
   EXTF Upload: ✅ PASSED
   ZIP Upload: ✅ PASSED
```

## File Structure

```
uploads/
├── {job_id_1}/
│   ├── document1.pdf
│   └── metadata.json
├── {job_id_2}/
│   ├── data.extf
│   └── metadata.json
└── {job_id_3}/
    ├── batch.zip
    ├── extracted_file1.pdf
    ├── extracted_file2.jpg
    └── metadata.json
```

## Error Handling

The upload handler includes comprehensive error handling:

- **File Type Validation**: Rejects files with wrong extensions
- **ZIP Validation**: Validates ZIP file integrity
- **File System Errors**: Handles disk space and permission issues
- **DATEV API Errors**: Prepared for DATEV API integration

## Logging

The handler includes detailed logging:

```python
import logging

# Configure logging level
logging.basicConfig(level=logging.INFO)

# Logs include:
# - Upload initialization
# - File processing steps
# - Job creation
# - Error details
# - Cleanup operations
```

## Dependencies

Required packages:
- `fastapi` - For UploadFile type
- `aiofiles` - For async file operations
- `zipfile` - For ZIP file processing
- `pathlib` - For file path operations
- `uuid` - For job ID generation

## Future Enhancements

Potential improvements:
- DATEV API integration for actual uploads
- File compression and optimization
- Batch processing with progress tracking
- Database integration for job persistence
- Retry logic for failed uploads
- File validation (virus scanning, format checking)
- Webhook notifications for job completion

## Support

For issues or questions:
1. Check the test output for error details
2. Review the logging output
3. Ensure all dependencies are installed
4. Verify file permissions for upload directory 