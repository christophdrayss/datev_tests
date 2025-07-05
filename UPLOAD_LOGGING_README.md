# DATEV Upload Logging Documentation

## Overview

The DATEV upload system now includes comprehensive logging for all upload types (document, EXTF, and ZIP). This logging captures detailed information about each upload attempt, including URLs, headers, metadata, and responses, both in the console and in JSON files for audit purposes.

## Enhanced Logging Features

### 1. Console Logging
All upload operations now log detailed information to the console with structured prefixes:

- `[DATEV DOC UPLOAD]` - Document uploads
- `[DATEV EXTF UPLOAD]` - EXTF file uploads  
- `[DATEV ZIP UPLOAD]` - ZIP file uploads

### 2. JSON File Logging
Each upload creates a comprehensive log stored in the job's `index.json` file, including:

- **Upload Details**: URL, method, headers, metadata
- **File Information**: filename, path, size
- **Request Information**: client ID, document ID, environment
- **Response Information**: status code, headers, response time
- **Error Information**: detailed error messages and stack traces

## Upload Types and Logging

### Document Uploads (`/upload-document`)

**Console Output:**
```
[DATEV DOC UPLOAD] URL: https://accounting-documents.api.datev.de/platform-sandbox/v2/clients/{client_id}/documents/{document_id}
[DATEV DOC UPLOAD] HEADERS: {"Authorization": "Bearer ...", "X-Datev-Client-ID": "...", "accept": "application/json"}
[DATEV DOC UPLOAD] METADATA: {"document_type": "invoice", "note": "Test upload"}
[DATEV DOC UPLOAD] FILE: document.pdf
[DATEV DOC UPLOAD] CLIENT_ID: client_123
[DATEV DOC UPLOAD] DOCUMENT_ID: uuid-12345
[DATEV DOC UPLOAD] SUCCESS - Status: 200
[DATEV DOC UPLOAD] RESPONSE: {"id": "doc_123", "status": "uploaded"}
```

**JSON Log Structure:**
```json
{
  "upload_log": {
    "timestamp": "2024-01-15T10:30:00.000Z",
    "upload_type": "document",
    "url": "https://accounting-documents.api.datev.de/platform-sandbox/v2/clients/client_123/documents/uuid-12345",
    "method": "PUT",
    "headers": {
      "Authorization": "Bearer ...",
      "X-Datev-Client-ID": "...",
      "accept": "application/json"
    },
    "metadata": {
      "document_type": "invoice",
      "note": "Test upload"
    },
    "file_info": {
      "filename": "document.pdf",
      "file_path": "/uploads/job_id/document.pdf",
      "file_size": 1024
    },
    "client_id": "client_123",
    "document_id": "uuid-12345",
    "environment": "sandbox",
    "success": true,
    "response": {
      "status_code": 200,
      "headers": {...},
      "response_time": "0.5s",
      "timestamp": "2024-01-15T10:30:00.500Z"
    },
    "result": {
      "id": "doc_123",
      "status": "uploaded"
    }
  }
}
```

### EXTF Uploads (`/upload-extf`)

**Console Output:**
```
[DATEV EXTF UPLOAD] URL: https://accounting-extf-files.api.datev.de/platform-sandbox/v3/clients/{client_id}/extf-files/import
[DATEV EXTF UPLOAD] HEADERS: {"Authorization": "Bearer ...", "X-Datev-Client-ID": "...", "Filename": "data.extf", "Reference-Id": "EXTF_job_id"}
[DATEV EXTF UPLOAD] FILE: data.extf
[DATEV EXTF UPLOAD] CLIENT_ID: client_123
[DATEV EXTF UPLOAD] JOB_ID: job_id
[DATEV EXTF UPLOAD] SUCCESS - Status: 202
[DATEV EXTF UPLOAD] RESPONSE HEADERS: {"Location": "...", "Retry-After": "30"}
```

**JSON Log Structure:**
```json
{
  "upload_log": {
    "timestamp": "2024-01-15T10:30:00.000Z",
    "upload_type": "extf",
    "url": "https://accounting-extf-files.api.datev.de/platform-sandbox/v3/clients/client_123/extf-files/import",
    "method": "POST",
    "headers": {
      "Authorization": "Bearer ...",
      "X-Datev-Client-ID": "...",
      "accept": "application/json;charset=utf-8",
      "content-type": "application/octet-stream",
      "Filename": "data.extf",
      "Reference-Id": "EXTF_job_id",
      "Client-Application-Version": "2.0c"
    },
    "file_info": {
      "filename": "data.extf",
      "file_path": "/uploads/job_id/data.extf",
      "file_size": 2048
    },
    "client_id": "client_123",
    "job_id": "job_id",
    "environment": "sandbox",
    "success": true,
    "response": {
      "status_code": 202,
      "headers": {...},
      "response_time": "0.3s",
      "timestamp": "2024-01-15T10:30:00.300Z"
    },
    "result": {
      "status_code": 202,
      "headers": {...},
      "location": "https://...",
      "retry_after": "30"
    }
  }
}
```

### ZIP Uploads (`/upload-zip`)

ZIP uploads create individual logs for each extracted file that gets uploaded to DATEV.

**Console Output:**
```
[DATEV ZIP UPLOAD] Successfully uploaded document1.pdf to DATEV
[DATEV ZIP UPLOAD] Successfully uploaded document2.pdf to DATEV
```

**JSON Log Structure:**
```json
{
  "datev_uploads": [
    {
      "document_id": "uuid-1",
      "file": "document1.pdf",
      "datev_response": {...},
      "upload_log": {
        "timestamp": "2024-01-15T10:30:00.000Z",
        "upload_type": "document",
        "url": "https://accounting-documents.api.datev.de/platform-sandbox/v2/clients/client_123/documents/uuid-1",
        "method": "PUT",
        "headers": {...},
        "metadata": {},
        "file_info": {
          "filename": "document1.pdf",
          "file_path": "/uploads/job_id/document1.pdf",
          "file_size": 512
        },
        "client_id": "client_123",
        "document_id": "uuid-1",
        "environment": "sandbox",
        "success": true,
        "response": {...},
        "result": {...}
      },
      "uploaded_at": "2024-01-15T10:30:00.000Z"
    }
  ]
}
```

## Error Logging

When uploads fail, comprehensive error information is logged:

**Console Output:**
```
[DATEV DOC UPLOAD] FAILED - Status: 401
[DATEV DOC UPLOAD] ERROR: {"error": "Unauthorized", "message": "Invalid access token"}
```

**JSON Error Log:**
```json
{
  "upload_log": {
    "success": false,
    "error": {
      "status_code": 401,
      "error_message": "{\"error\": \"Unauthorized\", \"message\": \"Invalid access token\"}",
      "headers": {...},
      "timestamp": "2024-01-15T10:30:00.000Z"
    }
  }
}
```

## API Endpoints

### Upload Endpoints
- `POST /upload-document` - Upload individual documents
- `POST /upload-extf` - Upload EXTF files
- `POST /upload-zip` - Upload and process ZIP files

### Job Management Endpoints
- `GET /upload-job/{job_id}` - Get detailed job information including all logs
- `DELETE /upload-job/{job_id}` - Delete job and all associated files

## File Structure

Uploads are organized in the following structure:
```
uploads/
├── {job_id}/
│   ├── index.json          # Comprehensive job log
│   ├── uploaded_file.pdf   # Original uploaded file
│   └── extracted_files/    # For ZIP uploads
│       ├── document1.pdf
│       └── document2.pdf
```

## Job Index Structure

Each job creates an `index.json` file with the following structure:

```json
{
  "job_id": "uuid-12345",
  "job_type": "document|extf|zip",
  "status": "completed|failed|datev_failed|saved_locally",
  "created_at": "2024-01-15T10:30:00.000Z",
  "updated_at": "2024-01-15T10:30:05.000Z",
  "files": [
    {
      "name": "document.pdf",
      "path": "/uploads/job_id/document.pdf",
      "size": 1024,
      "uploaded_at": "2024-01-15T10:30:00.000Z"
    }
  ],
  "datev_uploads": [
    {
      "document_id": "uuid-123",
      "datev_response": {...},
      "upload_log": {...},
      "uploaded_at": "2024-01-15T10:30:00.000Z"
    }
  ],
  "errors": [
    {
      "error": "Upload failed",
      "timestamp": "2024-01-15T10:30:00.000Z"
    }
  ],
  "metadata": {
    "note": "Additional information"
  }
}
```

## Testing

Run the test script to verify logging functionality:

```bash
python test_upload_handler.py
```

This will test all upload types and verify that logs are properly created and stored.

## Environment Variables

- `DATEV_ACCESS_TOKEN` - For testing with real DATEV tokens
- `DATEV_CLIENT_ID` - DATEV client ID
- `DATEV_CLIENT_SECRET` - DATEV client secret

## Best Practices

1. **Monitor Console Logs**: Check console output for real-time upload status
2. **Review JSON Logs**: Use `/upload-job/{job_id}` endpoint to get detailed logs
3. **Error Handling**: Check both console and JSON logs for comprehensive error information
4. **Cleanup**: Use `/upload-job/{job_id}` DELETE endpoint to clean up old jobs
5. **Audit Trail**: JSON logs provide complete audit trail for compliance requirements

## Troubleshooting

### Common Issues

1. **Access Token Errors**: Check if access token is valid and not expired
2. **File Size Limits**: Ensure files are within DATEV size limits
3. **Network Issues**: Check response times and connection stability
4. **File Format**: Verify file formats are supported by DATEV

### Debug Information

All upload attempts include:
- Complete request details (URL, headers, metadata)
- File information (name, size, path)
- Response details (status, headers, timing)
- Error information (if applicable)

Use the job ID from upload responses to retrieve complete logs via the `/upload-job/{job_id}` endpoint. 