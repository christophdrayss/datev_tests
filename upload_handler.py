"""
DATEV Upload Handler - Standalone functions for document, EXTF, and ZIP uploads
"""

import os
import uuid
import aiofiles
import logging
import json
import httpx
import unicodedata
import re
from typing import Dict, Any, Optional, List
from fastapi import UploadFile, HTTPException
import zipfile
import shutil
from pathlib import Path
from datetime import datetime
from config import setup_logging
from dotenv import load_dotenv

#load env
load_dotenv()

CLIENT_ID = os.getenv("DATEV_CLIENT_ID", "b210497353bffdf8bedb9df93ad5e395")

# Configure logging
logger = setup_logging("datev_upload")

class UploadHandler:
    """Handles file uploads for DATEV integration"""
    
    # Base URLs for sandbox and production
    DOCUMENTS_BASE_URL_SANDBOX = "https://accounting-documents.api.datev.de/platform-sandbox/v2"
    DOCUMENTS_BASE_URL_PROD = "https://accounting-documents.api.datev.de/platform/v2"
    EXTF_BASE_URL_SANDBOX = "https://accounting-extf-files.api.datev.de/platform-sandbox/v3"
    EXTF_BASE_URL_PROD = "https://accounting-extf-files.api.datev.de/platform/v3"

    def __init__(self, upload_dir: str = "uploads", environment: str = "sandbox", access_token: str = None):
        self.upload_dir = upload_dir
        self.environment = environment
        self.access_token = access_token
        os.makedirs(upload_dir, exist_ok=True)
        logger.info(f"Upload handler initialized with upload directory: {upload_dir}")
        logger.info(f"DATEV environment: {self.environment}")
    
    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename according to DATEV requirements"""
        # Precompose unicode
        filename = unicodedata.normalize('NFC', filename)
        # Allowed chars: Space &()+-._ 0-9A-Za-zÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ
        allowed = r"A-Za-z0-9 \&\(\)\+\-\._ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ"
        filename = re.sub(f'[^{allowed}]', '_', filename)
        return filename
    
    def _create_job_index(self, job_id: str, job_type: str, initial_status: str = "created") -> Dict[str, Any]:
        """Create initial job index.json"""
        job_index = {
            "job_id": job_id,
            "job_type": job_type,
            "status": initial_status,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "files": [],
            "datev_uploads": [],
            "errors": [],
            "metadata": {}
        }
        return job_index
    
    async def _update_job_index(self, job_id: str, updates: Dict[str, Any]):
        """Update job index.json with new information"""
        job_folder = os.path.join(self.upload_dir, job_id)
        index_path = os.path.join(job_folder, "index.json")
        
        try:
            if os.path.exists(index_path):
                async with aiofiles.open(index_path, 'r', encoding='utf-8') as f:
                    content = await f.read()
                    job_index = json.loads(content)
            else:
                job_index = self._create_job_index(job_id, "unknown")
            
            # Update fields
            job_index.update(updates)
            job_index["updated_at"] = datetime.now().isoformat()
            
            # Write back
            async with aiofiles.open(index_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(job_index, indent=2, ensure_ascii=False))
                
        except Exception as e:
            logger.error(f"Error updating job index for {job_id}: {str(e)}")
    
    def _get_documents_base_url(self):
        return self.DOCUMENTS_BASE_URL_SANDBOX if self.environment == "sandbox" else self.DOCUMENTS_BASE_URL_PROD

    def _get_extf_base_url(self):
        return self.EXTF_BASE_URL_SANDBOX if self.environment == "sandbox" else self.EXTF_BASE_URL_PROD

    async def _upload_to_datev(self, file_path: str, client_id: str, document_id: str, 
                              document_type: Optional[str] = None, note: Optional[str] = None) -> Dict[str, Any]:
        """Upload a document to DATEV API (PUT /clients/{client-id}/documents/{document-id})"""
        if not self.access_token:
            raise HTTPException(status_code=401, detail="DATEV access token required")
        
        url = f"{self._get_documents_base_url()}/clients/{client_id}/documents/{document_id}"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "X-Datev-Client-ID": CLIENT_ID,
            "accept": "application/json"
        }
        metadata = {}
        if document_type:
            metadata["document_type"] = document_type
        if note:
            metadata["note"] = note
        
        # Create comprehensive upload log
        upload_log = {
            "timestamp": datetime.now().isoformat(),
            "upload_type": "document",
            "url": url,
            "method": "PUT",
            "headers": headers,
            "metadata": metadata,
            "file_info": {
                "filename": os.path.basename(file_path),
                "file_path": file_path,
                "file_size": os.path.getsize(file_path) if os.path.exists(file_path) else 0
            },
            "client_id": client_id,
            "document_id": document_id,
            "environment": self.environment
        }
        
        # Log to console
        logger.info(f"[DATEV DOC UPLOAD] URL: {url}")
        logger.info(f"[DATEV DOC UPLOAD] HEADERS: {json.dumps(headers, indent=2)}")
        logger.info(f"[DATEV DOC UPLOAD] METADATA: {json.dumps(metadata, indent=2)}")
        logger.info(f"[DATEV DOC UPLOAD] FILE: {os.path.basename(file_path)}")
        logger.info(f"[DATEV DOC UPLOAD] CLIENT_ID: {client_id}")
        logger.info(f"[DATEV DOC UPLOAD] DOCUMENT_ID: {document_id}")
        
        try:
            async with httpx.AsyncClient() as client:
                with open(file_path, "rb") as f:
                    files = {
                        "file": (self._sanitize_filename(os.path.basename(file_path)), f, None)
                    }
                    data = {"metadata": json.dumps(metadata)} if metadata else {}
                    response = await client.put(url, headers=headers, files=files, data=data)
                    
                    # Add response information to upload log
                    upload_log["response"] = {
                        "status_code": response.status_code,
                        "headers": dict(response.headers),
                        "response_time": response.elapsed.total_seconds() if getattr(response, 'elapsed', None) is not None else None,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    response.raise_for_status()
                    result = response.json()
                    
                    # Add successful result to upload log
                    upload_log["success"] = True
                    upload_log["result"] = result
                    
                    # Log success to console
                    logger.info(f"[DATEV DOC UPLOAD] SUCCESS - Status: {response.status_code}")
                    logger.info(f"[DATEV DOC UPLOAD] RESPONSE: {json.dumps(result, indent=2)}")
                    
                    return {
                        "result": result,
                        "upload_log": upload_log
                    }
                    
        except httpx.HTTPStatusError as e:
            # Add error information to upload log
            upload_log["success"] = False
            upload_log["error"] = {
                "status_code": e.response.status_code,
                "error_message": e.response.text,
                "headers": dict(e.response.headers),
                "timestamp": datetime.now().isoformat()
            }
            
            # Log error to console
            logger.error(f"[DATEV DOC UPLOAD] FAILED - Status: {e.response.status_code}")
            logger.error(f"[DATEV DOC UPLOAD] ERROR: {e.response.text}")
            
            raise HTTPException(status_code=e.response.status_code, 
                              detail=f"DATEV upload failed: {e.response.text}")
        except Exception as e:
            # Add general error information to upload log
            upload_log["success"] = False
            upload_log["error"] = {
                "error_type": type(e).__name__,
                "error_message": str(e),
                "timestamp": datetime.now().isoformat()
            }
            
            # Log error to console
            logger.error(f"[DATEV DOC UPLOAD] ERROR: {str(e)}")
            
            raise HTTPException(status_code=500, detail=f"DATEV upload error: {str(e)}")
    
    async def upload_document(self, file: UploadFile, client_id: str, access_token: str, 
                            document_type: Optional[str] = None, note: Optional[str] = None) -> Dict[str, Any]:
        """Upload a document file to DATEV"""
        try:
            # Set access token if provided
            if access_token and access_token != "demo_token":
                self.access_token = access_token
            
            job_id = str(uuid.uuid4())
            job_folder = os.path.join(self.upload_dir, job_id)
            os.makedirs(job_folder, exist_ok=True)
            
            # Create initial job index
            job_index = self._create_job_index(job_id, "document", "processing")
            async with aiofiles.open(os.path.join(job_folder, "index.json"), 'w', encoding='utf-8') as f:
                await f.write(json.dumps(job_index, indent=2, ensure_ascii=False))
            
            # Save file locally
            file_path = os.path.join(job_folder, file.filename)
            async with aiofiles.open(file_path, 'wb') as f:
                content = await file.read()
                await f.write(content)
            
            file_size = len(content)
            logger.info(f"Document saved locally: {file.filename} -> {file_path} ({file_size} bytes)")
            
            # Update job index with file info
            await self._update_job_index(job_id, {
                "files": [{
                    "name": file.filename,
                    "path": file_path,
                    "size": file_size,
                    "uploaded_at": datetime.now().isoformat()
                }]
            })
            
            # Upload to DATEV if access token is available
            datev_result = None
            upload_log = None
            if self.access_token and self.access_token != "demo_token":
                try:
                    document_id = str(uuid.uuid4())
                    upload_response = await self._upload_to_datev(
                        file_path, client_id, document_id, document_type, note
                    )
                    datev_result = upload_response["result"]
                    upload_log = upload_response["upload_log"]
                    
                    # Update job index with DATEV result and upload log
                    await self._update_job_index(job_id, {
                        "status": "completed",
                        "datev_uploads": [{
                            "document_id": document_id,
                            "datev_response": datev_result,
                            "upload_log": upload_log,
                            "uploaded_at": datetime.now().isoformat()
                        }]
                    })
                    
                except Exception as e:
                    logger.error(f"DATEV upload failed: {str(e)}")
                    await self._update_job_index(job_id, {
                        "status": "datev_failed",
                        "errors": [{
                            "error": str(e),
                            "timestamp": datetime.now().isoformat()
                        }]
                    })
                    raise
            else:
                # Update job index for demo mode
                await self._update_job_index(job_id, {
                    "status": "saved_locally",
                    "metadata": {
                        "note": "Demo mode - not uploaded to DATEV"
                    }
                })
            
            result = {
                "job_id": job_id,
                "file": file.filename,
                "file_path": file_path,
                "file_size": file_size,
                "client_id": client_id,
                "document_type": document_type,
                "note": note,
                "status": "completed" if datev_result else "saved_locally",
                "upload_type": "document",
                "datev_result": datev_result,
                "upload_log": upload_log
            }
            
            logger.info(f"Document upload job completed: {job_id}")
            return result
            
        except Exception as e:
            logger.error(f"Error uploading document {file.filename}: {str(e)}")
            if 'job_id' in locals():
                await self._update_job_index(job_id, {
                    "status": "failed",
                    "errors": [{
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    }]
                })
            raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
    
    async def upload_extf(self, file: UploadFile, client_id: str, access_token: str) -> Dict[str, Any]:
        """Upload an EXTF file to DATEV (POST /clients/{client-id}/extf-files/import)"""
        try:
            if not file.filename.lower().endswith('.extf') and not file.filename.lower().endswith('.csv'):
                raise HTTPException(status_code=400, detail="File must be an EXTF or CSV file")
            
            if access_token and access_token != "demo_token":
                self.access_token = access_token
            
            job_id = str(uuid.uuid4())
            job_folder = os.path.join(self.upload_dir, job_id)
            os.makedirs(job_folder, exist_ok=True)
            
            # Create initial job index
            job_index = self._create_job_index(job_id, "extf", "processing")
            async with aiofiles.open(os.path.join(job_folder, "index.json"), 'w', encoding='utf-8') as f:
                await f.write(json.dumps(job_index, indent=2, ensure_ascii=False))
            
            file_path = os.path.join(job_folder, file.filename)
            async with aiofiles.open(file_path, 'wb') as f:
                content = await file.read()
                await f.write(content)
            
            file_size = len(content)
            logger.info(f"EXTF file saved locally: {file.filename} -> {file_path} ({file_size} bytes)")
            
            # Update job index with file info
            await self._update_job_index(job_id, {
                "files": [{
                    "name": file.filename,
                    "path": file_path,
                    "size": file_size,
                    "uploaded_at": datetime.now().isoformat()
                }]
            })
            
            url = f"{self._get_extf_base_url()}/clients/{client_id}/extf-files/import"
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "X-Datev-Client-ID": CLIENT_ID,
                "accept": "application/json;charset=utf-8",
                "content-type": "application/octet-stream",
                "Filename": self._sanitize_filename(file.filename),
                "Reference-Id": f"EXTF_{job_id}",
                "Client-Application-Version": "2.0c"
            }
            
            # Create comprehensive upload log
            upload_log = {
                "timestamp": datetime.now().isoformat(),
                "upload_type": "extf",
                "url": url,
                "method": "POST",
                "headers": headers,
                "file_info": {
                    "filename": file.filename,
                    "file_path": file_path,
                    "file_size": file_size
                },
                "client_id": client_id,
                "job_id": job_id,
                "environment": self.environment
            }
            
            # Log to console
            logger.info(f"[DATEV EXTF UPLOAD] URL: {url}")
            logger.info(f"[DATEV EXTF UPLOAD] HEADERS: {json.dumps(headers, indent=2)}")
            logger.info(f"[DATEV EXTF UPLOAD] FILE: {os.path.basename(file_path)}")
            logger.info(f"[DATEV EXTF UPLOAD] CLIENT_ID: {client_id}")
            logger.info(f"[DATEV EXTF UPLOAD] JOB_ID: {job_id}")
            
            # Upload to DATEV if access token is available
            if self.access_token and self.access_token != "demo_token":
                try:
                    async with httpx.AsyncClient() as client:
                        with open(file_path, "rb") as f:
                            response = await client.post(url, headers=headers, content=f.read())
                            
                            # Add response information to upload log
                            upload_log["response"] = {
                                "status_code": response.status_code,
                                "headers": dict(response.headers),
                                "response_time": response.elapsed.total_seconds() if getattr(response, 'elapsed', None) is not None else None,
                                "timestamp": datetime.now().isoformat()
                            }
                            
                            response.raise_for_status()
                            
                            # Add successful result to upload log
                            upload_log["success"] = True
                            upload_log["result"] = {
                                "status_code": response.status_code,
                                "headers": dict(response.headers),
                                "location": response.headers.get("Location"),
                                "retry_after": response.headers.get("Retry-After")
                            }
                            
                            # Log success to console
                            logger.info(f"[DATEV EXTF UPLOAD] SUCCESS - Status: {response.status_code}")
                            logger.info(f"[DATEV EXTF UPLOAD] RESPONSE HEADERS: {json.dumps(dict(response.headers), indent=2)}")
                            
                            # Update job index with DATEV result and upload log
                            await self._update_job_index(job_id, {
                                "status": "completed",
                                "datev_uploads": [{
                                    "upload_log": upload_log,
                                    "uploaded_at": datetime.now().isoformat()
                                }]
                            })
                            
                            return {
                                "status_code": response.status_code,
                                "headers": dict(response.headers),
                                "location": response.headers.get("Location"),
                                "retry_after": response.headers.get("Retry-After"),
                                "job_id": job_id,
                                "file": file.filename,
                                "client_id": client_id,
                                "upload_log": upload_log
                            }
                            
                except httpx.HTTPStatusError as e:
                    # Add error information to upload log
                    upload_log["success"] = False
                    upload_log["error"] = {
                        "status_code": e.response.status_code,
                        "error_message": e.response.text,
                        "headers": dict(e.response.headers),
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    # Log error to console
                    logger.error(f"[DATEV EXTF UPLOAD] FAILED - Status: {e.response.status_code}")
                    logger.error(f"[DATEV EXTF UPLOAD] ERROR: {e.response.text}")
                    
                    # Update job index with error
                    await self._update_job_index(job_id, {
                        "status": "datev_failed",
                        "errors": [{
                            "error": f"DATEV EXTF upload failed: {e.response.text}",
                            "timestamp": datetime.now().isoformat()
                        }],
                        "upload_log": upload_log
                    })
                    
                    raise HTTPException(status_code=e.response.status_code, 
                                      detail=f"DATEV EXTF upload failed: {e.response.text}")
                except Exception as e:
                    # Add general error information to upload log
                    upload_log["success"] = False
                    upload_log["error"] = {
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    # Log error to console
                    logger.error(f"[DATEV EXTF UPLOAD] ERROR: {str(e)}")
                    
                    # Update job index with error
                    await self._update_job_index(job_id, {
                        "status": "datev_failed",
                        "errors": [{
                            "error": str(e),
                            "timestamp": datetime.now().isoformat()
                        }],
                        "upload_log": upload_log
                    })
                    
                    raise HTTPException(status_code=500, detail=f"DATEV EXTF upload error: {str(e)}")
            else:
                # Update job index for demo mode
                await self._update_job_index(job_id, {
                    "status": "saved_locally",
                    "metadata": {
                        "note": "Demo mode - not uploaded to DATEV"
                    }
                })
                
                return {
                    "job_id": job_id,
                    "file": file.filename,
                    "client_id": client_id,
                    "status": "saved_locally",
                    "upload_log": upload_log
                }
                
        except Exception as e:
            logger.error(f"Error uploading EXTF file {file.filename}: {str(e)}")
            if 'job_id' in locals():
                await self._update_job_index(job_id, {
                    "status": "failed",
                    "errors": [{
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    }]
                })
            raise HTTPException(status_code=500, detail=f"EXTF upload failed: {str(e)}")
    
    async def upload_zip(self, file: UploadFile, client_id: str, access_token: str) -> Dict[str, Any]:
        """Upload and process a ZIP file containing multiple documents"""
        try:
            if not file.filename.lower().endswith('.zip'):
                raise HTTPException(status_code=400, detail="File must be a ZIP file")
            
            # Set access token if provided
            if access_token and access_token != "demo_token":
                self.access_token = access_token
            
            job_id = str(uuid.uuid4())
            job_folder = os.path.join(self.upload_dir, job_id)
            os.makedirs(job_folder, exist_ok=True)
            
            # Create initial job index
            job_index = self._create_job_index(job_id, "zip", "processing")
            async with aiofiles.open(os.path.join(job_folder, "index.json"), 'w', encoding='utf-8') as f:
                await f.write(json.dumps(job_index, indent=2, ensure_ascii=False))
            
            # Save ZIP file locally
            zip_path = os.path.join(job_folder, file.filename)
            async with aiofiles.open(zip_path, 'wb') as f:
                content = await file.read()
                await f.write(content)
            
            zip_size = len(content)
            logger.info(f"ZIP file saved locally: {file.filename} -> {zip_path} ({zip_size} bytes)")
            
            # Extract ZIP contents
            extracted_files = []
            try:
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(job_folder)
                    extracted_files = zip_ref.namelist()
                logger.info(f"ZIP file extracted successfully: {len(extracted_files)} files")
            except zipfile.BadZipFile:
                raise HTTPException(status_code=400, detail="Invalid ZIP file")
            # Update job index with ZIP and extracted files info
            files_info = [{
                "name": file.filename,
                "path": zip_path,
                "size": zip_size,
                "type": "zip_archive",
                "uploaded_at": datetime.now().isoformat()
            }]
            for extracted_file in extracted_files:
                extracted_path = os.path.join(job_folder, extracted_file)
                if os.path.isfile(extracted_path):
                    file_size = os.path.getsize(extracted_path)
                    files_info.append({
                        "name": extracted_file,
                        "path": extracted_path,
                        "size": file_size,
                        "type": "extracted",
                        "extracted_at": datetime.now().isoformat()
                    })
            await self._update_job_index(job_id, {
                "files": files_info,
                "extracted_count": len(extracted_files)
            })
            
            # Upload extracted documents to DATEV if access token is available
            datev_uploads = []
            if self.access_token and self.access_token != "demo_token":
                for extracted_file in extracted_files:
                    extracted_path = os.path.join(job_folder, extracted_file)
                    if os.path.isfile(extracted_path):
                        try:
                            document_id = str(uuid.uuid4())
                            upload_response = await self._upload_to_datev(
                                extracted_path, client_id, document_id
                            )
                            datev_result = upload_response["result"]
                            upload_log = upload_response["upload_log"]
                            
                            datev_uploads.append({
                                "document_id": document_id,
                                "file": extracted_file,
                                "datev_response": datev_result,
                                "upload_log": upload_log,
                                "uploaded_at": datetime.now().isoformat()
                            })
                            
                            # Log individual file upload success
                            logger.info(f"[DATEV ZIP UPLOAD] Successfully uploaded {extracted_file} to DATEV")
                            
                        except Exception as e:
                            logger.error(f"Failed to upload {extracted_file} to DATEV: {str(e)}")
                            # Add failed upload to datev_uploads with error info
                            datev_uploads.append({
                                "file": extracted_file,
                                "error": str(e),
                                "uploaded_at": datetime.now().isoformat()
                            })
                            # Continue with other files
                
                # Update job index with DATEV results
                await self._update_job_index(job_id, {
                    "status": "completed" if any("datev_response" in upload for upload in datev_uploads) else "datev_failed",
                    "datev_uploads": datev_uploads
                })
            else:
                # Update job index for demo mode
                await self._update_job_index(job_id, {
                    "status": "extracted_locally",
                    "metadata": {
                        "note": "Demo mode - extracted files not uploaded to DATEV"
                    }
                })
            
            result = {
                "job_id": job_id,
                "file": file.filename,
                "zip_path": zip_path,
                "zip_size": zip_size,
                "client_id": client_id,
                "extracted_files": extracted_files,
                "extracted_count": len(extracted_files),
                "status": "completed" if datev_uploads and any("datev_response" in upload for upload in datev_uploads) else "extracted_locally",
                "upload_type": "zip",
                "datev_uploads": datev_uploads
            }
            
            logger.info(f"ZIP upload job completed: {job_id} with {len(extracted_files)} extracted files")
            return result
            
        except Exception as e:
            logger.error(f"Error uploading ZIP file {file.filename}: {str(e)}")
            if 'job_id' in locals():
                await self._update_job_index(job_id, {
                    "status": "failed",
                    "errors": [{
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    }]
                })
            raise HTTPException(status_code=500, detail=f"ZIP upload failed: {str(e)}")
    
    def cleanup_job(self, job_id: str) -> bool:
        """Clean up a job folder and all its contents"""
        try:
            job_folder = os.path.join(self.upload_dir, job_id)
            if os.path.exists(job_folder):
                shutil.rmtree(job_folder)
                logger.info(f"Cleaned up job folder: {job_folder}")
                return True
            else:
                logger.warning(f"Job folder not found: {job_folder}")
                return False
        except Exception as e:
            logger.error(f"Error cleaning up job {job_id}: {str(e)}")
            return False
    
    def get_job_info(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific job"""
        try:
            job_folder = os.path.join(self.upload_dir, job_id)
            if not os.path.exists(job_folder):
                return None
            
            # Read job index.json
            index_path = os.path.join(job_folder, "index.json")
            if os.path.exists(index_path):
                with open(index_path, 'r', encoding='utf-8') as f:
                    job_index = json.load(f)
            else:
                job_index = None
            
            # Get file information
            files = []
            for file_path in Path(job_folder).rglob('*'):
                if file_path.is_file() and file_path.name != "index.json":
                    files.append({
                        "name": file_path.name,
                        "path": str(file_path),
                        "size": file_path.stat().st_size
                    })
            
            result = {
                "job_id": job_id,
                "folder": job_folder,
                "files": files,
                "file_count": len(files),
                "job_index": job_index
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting job info for {job_id}: {str(e)}")
            return None 