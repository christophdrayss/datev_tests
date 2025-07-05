# -*- coding: utf-8 -*-
"""
DATEV Document Upload Service - FastAPI Backend
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import httpx
import os
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
import json
from datetime import datetime, timedelta
import aiofiles
from PIL import Image
from urllib.parse import urlencode
import unicodedata, re
from dotenv import load_dotenv
import secrets, hashlib, base64
from config import setup_logging
import uuid
from upload_handler import UploadHandler
import shutil
import csv
import zipfile

app = FastAPI(title="DATEV Document Upload Service", version="1.0.0")

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

load_dotenv()

# Configuration from environment
CLIENT_ID = os.getenv("DATEV_CLIENT_ID", "b210497353bffdf8bedb9df93ad5e395")
CLIENT_SECRET = os.getenv("DATEV_CLIENT_SECRET", "5cf69ef59fc98edb6ed958a4e831e310")
REDIRECT_URI = os.getenv("DATEV_REDIRECT_URI")
DATEV_AUTH_URL = "https://login.datev.de/oauth/authorize"
DATEV_TOKEN_URL = "https://api-name.api.datev.de/platform-sandbox/oauth/token"
DATEV_SANDBOX_BASE_URL = "https://accounting-extf-files.api.datev.de/platform-sandbox/v3"
DATEV_PRODUCTION_BASE_URL = "https://api-name.api.datev.de/platform"
UPLOAD_DIR = "uploads"
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB

# Sandbox and Production OAuth URLs and scopes
DATEV_AUTH_URL_DEV = "https://login.datev.de/openidsandbox/authorize"
DATEV_TOKEN_URL_DEV = "https://sandbox-api.datev.de/token"
DATEV_SCOPE_DEV = "openid profile email datev:accounting:clients datev:accounting:extf-files-import accounting:documents"

DATEV_AUTH_URL_PROD = "https://login.datev.de/oauth/authorize"
DATEV_TOKEN_URL_PROD = "https://api-name.api.datev.de/platform-sandbox/oauth/token"  # Replace with production token URL if needed
DATEV_SCOPE_PROD = "AccountingDocuments"

# Ensure upload directory exists
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Pydantic models
class DatevAuthRequest(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str
    code: str

class DatevClient(BaseModel):
    id: str
    name: str
    advisor_number: str
    client_number: str

class DatevDocumentType(BaseModel):
    id: str
    name: str
    description: Optional[str] = None

# In-memory storage for tokens (for demo only)
token_storage = {}

# Temporary in-memory store for PKCE and state (for demo only)
pkce_store = {}

# --- Logging Setup ---
logger = setup_logging()

class DatevAPI:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.client = httpx.AsyncClient()
    
    async def get_access_token(self, code: str) -> str:
        data = {
            "grant_type": "authorization_code",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code": code,
            "redirect_uri": REDIRECT_URI
        }
        logger.info(f"[REQUEST] POST {DATEV_TOKEN_URL}")
        logger.info(f"[REQUEST] HEADERS: {{'Content-Type': 'application/x-www-form-urlencoded'}}")
        logger.info(f"[REQUEST] DATA: {json.dumps(data, indent=2)}")
        try:
            response = await self.client.post(DATEV_TOKEN_URL, data=data)
            response.raise_for_status()
            token_data = response.json()
            return token_data.get("access_token")
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Token request failed: {e.response.text}")
    
    async def get_clients(self, access_token: str) -> List[DatevClient]:
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients"
        logger.info(f"[REQUEST] GET {url}")
        logger.info(f"[REQUEST] HEADERS: {json.dumps(headers, indent=2)}")
        try:
            response = await self.client.get(url, headers=headers)
            response.raise_for_status()
            clients_data = response.json()
            clients = []
            for client in clients_data.get("clients", []):
                clients.append(DatevClient(
                    id=client["id"],
                    name=client["name"],
                    advisor_number=client.get("advisorNumber", ""),
                    client_number=client.get("clientNumber", "")
                ))
            return clients
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Failed to get clients: {e.response.text}")
    
    async def get_document_types(self, access_token: str, client_id: str) -> List[DatevDocumentType]:
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients/{client_id}/document-types"
        logger.info(f"[REQUEST] GET {url}")
        logger.info(f"[REQUEST] HEADERS: {json.dumps(headers, indent=2)}")
        try:
            response = await self.client.get(url, headers=headers)
            response.raise_for_status()
            types_data = response.json()
            document_types = []
            for doc_type in types_data.get("documentTypes", []):
                document_types.append(DatevDocumentType(
                    id=doc_type["id"],
                    name=doc_type["name"],
                    description=doc_type.get("description")
                ))
            return document_types
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Failed to get document types: {e.response.text}")
    
    async def upload_document(self, access_token: str, client_id: str, file_path: str, 
                            document_type: str, note: Optional[str] = None) -> Dict[str, Any]:
        def sanitize_filename(filename):
            filename = unicodedata.normalize('NFC', filename)
            allowed = r"A-Za-z0-9 \&\(\)\+\-\._ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ"
            filename = re.sub(f'[^{allowed}]', '_', filename)
            return filename

        sanitized_filename = sanitize_filename(os.path.basename(file_path))
        url = f"{self.base_url}/v2/clients/{client_id}/documents"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Datev-Client-ID": CLIENT_ID,
            "accept": "application/json"
        }
        metadata = {}
        if document_type is not None:
            metadata["document_type"] = document_type
        if note is not None:
            metadata["note"] = note
        if "document_type" in metadata and not metadata["document_type"]:
            del metadata["document_type"]
        logger.info(f"[REQUEST] POST {url}")
        logger.info(f"[REQUEST] HEADERS: {json.dumps(headers, indent=2)}")
        logger.info(f"[REQUEST] FILE: {sanitized_filename}")
        logger.info(f"[REQUEST] DATA: {json.dumps(metadata, indent=2)}")
        try:
            with open(file_path, "rb") as f:
                files = {
                    "file": (sanitized_filename, f, None)
                }
                data = {"metadata": json.dumps(metadata)} if metadata else {}
                response = await self.client.post(url, headers=headers, files=files, data=data)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            try:
                return e.response.json()
            except Exception:
                raise HTTPException(status_code=400, detail=f"Failed to upload document: {e.response.text}")
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="File not found")

# Initialize DATEV API instances
datev_sandbox = DatevAPI(DATEV_SANDBOX_BASE_URL)
datev_production = DatevAPI(DATEV_PRODUCTION_BASE_URL)

def get_datev_api(environment: str = "sandbox"):
    return datev_sandbox if environment == "sandbox" else datev_production

async def optimize_image(file_path: str) -> str:
    try:
        with Image.open(file_path) as img:
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            optimized_path = file_path.replace('.', '_optimized.')
            img.save(optimized_path, 'JPEG', quality=85, optimize=True)
            return optimized_path
    except Exception as e:
        print(f"Image optimization failed: {e}")
        return file_path

@app.get("/auth/datev/login")
def datev_login():
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "AccountingDocuments",  # adjust as needed
        "state": "xyz123"  # for CSRF protection in production
    }
    url = f"{DATEV_AUTH_URL}?{urlencode(params)}"
    return RedirectResponse(url)

@app.get("/auth/datev/callback")
async def datev_callback(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code:
        return HTMLResponse("<h2>Authorization failed: No code returned.</h2>")
    # Exchange code for access token
    datev_api = get_datev_api()
    access_token = await datev_api.get_access_token(code)
    # For demo: show token in browser (in production, set session/cookie and redirect to frontend)
    frontend_url = "https://YOUR_NGROK_URL"  # e.g. https://b414-195-226-184-170.ngrok-free.app
    redirect_url = f"{frontend_url}?token={access_token}"
    return RedirectResponse(url=redirect_url)

@app.get("/clients")
async def get_clients(environment: str = "sandbox", access_token: str = "demo_token"):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    datev_api = get_datev_api(environment)
    clients = await datev_api.get_clients(access_token)
    return {"clients": [client.dict() for client in clients]}

@app.get("/clients/{client_id}/document-types")
async def get_document_types(client_id: str, environment: str = "sandbox", access_token: str = "demo_token"):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    datev_api = get_datev_api(environment)
    document_types = await datev_api.get_document_types(access_token, client_id)
    return {"document_types": [doc_type.dict() for doc_type in document_types]}

JOBS_DIR = "jobs"
os.makedirs(JOBS_DIR, exist_ok=True)

def save_job(job):
    job_id = job["id"]
    with open(os.path.join(JOBS_DIR, f"{job_id}.json"), "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2, default=str)

def load_job(job_id):
    with open(os.path.join(JOBS_DIR, f"{job_id}.json"), "r", encoding="utf-8") as f:
        return json.load(f)

def list_jobs():
    jobs = []
    for fname in os.listdir(JOBS_DIR):
        if fname.endswith(".json"):
            with open(os.path.join(JOBS_DIR, fname), "r", encoding="utf-8") as f:
                jobs.append(json.load(f))
    return sorted(jobs, key=lambda j: j["created_at"], reverse=True)

# --- Job Endpoints ---
from fastapi import BackgroundTasks

@app.get("/jobs")
def get_jobs():
    return {"jobs": list_jobs()}

@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    try:
        return load_job(job_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found")

@app.post("/jobs/{job_id}/execute")
async def execute_job(job_id: str, background_tasks: BackgroundTasks):
    try:
        job = load_job(job_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] not in ["pending", "error"]:
        raise HTTPException(status_code=400, detail="Job already executed or in progress")
    job["status"] = "processing"
    job["started_at"] = datetime.now().isoformat()
    save_job(job)
    background_tasks.add_task(process_job, job_id)
    return {"detail": "Job execution started"}

async def process_job(job_id: str):
    job = load_job(job_id)
    try:
        # Get job details
        job_type = job.get("type")
        client_id = job.get("client_id")
        access_token = job.get("access_token")
        environment = job.get("environment", "sandbox")
        note = job.get("note")
        
        # Find the uploaded file(s)
        upload_dir = os.path.join(UPLOAD_DIR, job_id)
        if not os.path.exists(upload_dir):
            raise Exception(f"Upload directory not found: {upload_dir}")
        
        # Get all files in the folder
        files = [f for f in os.listdir(upload_dir) if os.path.isfile(os.path.join(upload_dir, f))]
        
        # Use UploadHandler for the actual upload with enhanced logging
        upload_handler = UploadHandler(upload_dir=UPLOAD_DIR, environment=environment, access_token=access_token)
        
        result_log = []
        
        if job_type == "zip":
            # Identify EXTF/CSV and document files
            extf_file = next((f for f in files if f.lower().endswith('.extf') or f.lower().endswith('.csv')), None)
            doc_files = [f for f in files if f != extf_file and not f.lower().endswith('.zip') and not f == "index.json"]
            # 1) Upload all documents
            for doc_file in doc_files:
                doc_path = os.path.join(upload_dir, doc_file)
                class MockUploadFile:
                    def __init__(self, filename, file_path):
                        self.filename = filename
                        self.file_path = file_path
                    async def read(self):
                        with open(self.file_path, 'rb') as f:
                            return f.read()
                mock_file = MockUploadFile(doc_file, doc_path)
                try:
                    doc_result = await upload_handler.upload_document(mock_file, client_id, access_token)
                    result_log.append({
                        "file": doc_file,
                        "type": "document",
                        "status": "success",
                        "datev_result": doc_result.get("datev_result"),
                        "upload_log": doc_result.get("upload_log")
                    })
                except Exception as e:
                    result_log.append({
                        "file": doc_file,
                        "type": "document",
                        "status": "error",
                        "error": str(e)
                    })
            # 2) Upload the EXTF/CSV file
            if extf_file:
                extf_path = os.path.join(upload_dir, extf_file)
                class MockUploadFile:
                    def __init__(self, filename, file_path):
                        self.filename = filename
                        self.file_path = file_path
                    async def read(self):
                        with open(self.file_path, 'rb') as f:
                            return f.read()
                mock_file = MockUploadFile(extf_file, extf_path)
                try:
                    extf_result = await upload_handler.upload_extf(mock_file, client_id, access_token)
                    result_log.append({
                        "file": extf_file,
                        "type": "extf",
                        "status": "success",
                        "datev_result": extf_result.get("datev_result"),
                        "upload_log": extf_result.get("upload_log")
                    })
                except Exception as e:
                    result_log.append({
                        "file": extf_file,
                        "type": "extf",
                        "status": "error",
                        "error": str(e)
                    })
            # Save the result log
            job["status"] = "done"
            job["finished_at"] = datetime.now().isoformat()
            job["result"] = result_log
        else:
            # Non-zip jobs: single file logic as before
            # Get the first file (assuming single file uploads for now)
            files = os.listdir(upload_dir)
            if not files:
                raise Exception("No files found in upload directory")
            file_path = os.path.join(upload_dir, files[0])
            if not os.path.isfile(file_path):
                raise Exception(f"File not found: {file_path}")
            class MockUploadFile:
                def __init__(self, filename: str, file_path: str):
                    self.filename = filename
                    self.file_path = file_path
                async def read(self):
                    with open(self.file_path, 'rb') as f:
                        return f.read()
            mock_file = MockUploadFile(files[0], file_path)
            if job_type == "document":
                result = await upload_handler.upload_document(mock_file, client_id, access_token, note=note)
            elif job_type == "extf":
                result = await upload_handler.upload_extf(mock_file, client_id, access_token)
            else:
                raise Exception(f"Unknown job type: {job_type}")
            job["status"] = "done"
            job["finished_at"] = datetime.now().isoformat()
            job["result"] = result
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
        logger.error(f"Job {job_id} failed: {str(e)}")
    save_job(job)

# --- Refactor Upload Endpoints to Create Jobs ---
async def handle_job_upload(file: UploadFile, client_id: str, access_token: str, job_type: str, note: Optional[str] = None, environment: str = "sandbox"):
    job_id = str(uuid.uuid4())
    upload_dir = os.path.join(UPLOAD_DIR, job_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, file.filename)
    async with aiofiles.open(file_path, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)
    files_list = [{
        "name": file.filename,
        "path": file_path,
        "size": len(content),
        "type": "zip_archive" if job_type == "zip" else "uploaded",
        "uploaded_at": datetime.now().isoformat()
    }]
    # If ZIP, unzip and add extracted files to files_list
    if job_type == "zip":
        try:
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(upload_dir)
                extracted_files = zip_ref.namelist()
            for extracted_file in extracted_files:
                extracted_path = os.path.join(upload_dir, extracted_file)
                if os.path.isfile(extracted_path):
                    files_list.append({
                        "name": extracted_file,
                        "path": extracted_path,
                        "size": os.path.getsize(extracted_path),
                        "type": "extracted",
                        "extracted_at": datetime.now().isoformat()
                    })
        except Exception as e:
            print(f"Error unzipping file: {e}")
    job = {
        "id": job_id,
        "type": job_type,
        "client_id": client_id,
        "access_token": access_token,
        "note": note,
        "environment": environment,
        "files": [f["name"] for f in files_list],
        "status": "pending",
        "created_at": datetime.now().isoformat(),
    }
    save_job(job)
    # Also update the job index.json in the upload folder if it exists
    index_path = os.path.join(upload_dir, "index.json")
    if os.path.exists(index_path):
        with open(index_path, 'r', encoding='utf-8') as f:
            job_index = json.load(f)
    else:
        job_index = {}
    job_index["files"] = files_list
    with open(index_path, 'w', encoding='utf-8') as f:
        json.dump(job_index, f, ensure_ascii=False, indent=2, default=str)
    return {"job_id": job_id, "detail": f"Job created for {job_type} upload"}

@app.post("/upload-document")
async def upload_document(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    note: Optional[str] = Form(None),
    environment: str = Form("sandbox"),
    access_token: str = Form(...)
):
    return await handle_job_upload(file, client_id, access_token, job_type="document", note=note, environment=environment)

@app.post("/upload-extf")
async def upload_extf(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    environment: str = Form("sandbox"),
    access_token: str = Form(...)
):
    return await handle_job_upload(file, client_id, access_token, job_type="extf", environment=environment)

@app.post("/upload-zip")
async def upload_zip(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    environment: str = Form("sandbox"),
    access_token: str = Form(...)
):
    return await handle_job_upload(file, client_id, access_token, job_type="zip", environment=environment)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.get("/auth/datev/login/dev")
def datev_login_dev():
    # PKCE
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b'=').decode()
    # CSRF
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    # Store for callback
    pkce_store[state] = {
        "code_verifier": code_verifier,
        "nonce": nonce
    }
    logger.info(f"[DEV LOGIN] CLIENT_ID={CLIENT_ID} | Generated PKCE and state: state={state}, nonce={nonce}, code_verifier={code_verifier[:8]}... (truncated)")
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": DATEV_SCOPE_DEV,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "enableWindowsSso": "true"
    }
    url = f"{DATEV_AUTH_URL_DEV}?{urlencode(params)}"
    logger.info(f"[DEV LOGIN] CLIENT_ID={CLIENT_ID} | Redirecting to DATEV authorize URL: {url}")
    return RedirectResponse(url)

@app.get("/auth/datev/login/prod")
def datev_login_prod():
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI + "/prod",
        "response_type": "code",
        "scope": DATEV_SCOPE_PROD,
        "state": "prod123"
    }
    url = f"{DATEV_AUTH_URL_PROD}?{urlencode(params)}"
    return RedirectResponse(url)

@app.get("/auth/datev/callback/dev")
async def datev_callback_dev(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Received callback with code={code[:8] if code else None}... (truncated), state={state}")
    if not code or not state:
        logger.error(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Missing code or state in callback.")
        return HTMLResponse("<h2>Authorization failed: No code or state returned.</h2>")
    # Retrieve PKCE and nonce
    pkce = pkce_store.pop(state, None)
    if not pkce:
        logger.error(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Invalid or expired state: {state}")
        return HTMLResponse("<h2>Session expired or invalid state.</h2>")
    code_verifier = pkce["code_verifier"]
    redirect_uri = REDIRECT_URI
    logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Using code_verifier={code_verifier[:8]}... (truncated) for token exchange.")
    logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | redirect_uri={redirect_uri}")
    
    # Create Basic Authorization header
    auth_header = base64.b64encode(
        f"{CLIENT_ID}:{CLIENT_SECRET}".encode("utf-8")
    ).decode()
    
    # Exchange code for access token (sandbox) with Basic Auth
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier
    }
    
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    
    logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Exchanging code for token at {DATEV_TOKEN_URL_DEV} with Basic Auth header")
    async with httpx.AsyncClient() as client:
        response = await client.post(DATEV_TOKEN_URL_DEV, data=data, headers=headers)
        logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | /token response status code: {response.status_code}")
        try:
            response.raise_for_status()
            token_data = response.json()
            access_token = token_data.get("access_token")
            #print access token
            logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Access token: {access_token}")
            logger.info(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Token exchange successful. Access token received (truncated).")
        except Exception:
            logger.error(f"[DEV CALLBACK] CLIENT_ID={CLIENT_ID} | Token exchange failed: {response.text}")
            return HTMLResponse(f"<h2>Token exchange failed:</h2><pre>{response.text}</pre>")
    
    # Redirect to frontend with token at /login
    frontend_url = os.getenv("BASE_URL")
    if not frontend_url:
        frontend_url = "http://localhost:3000"
    redirect_url = f"{frontend_url}/login?token={access_token}"
    return RedirectResponse(url=redirect_url)

@app.get("/auth/datev/callback/prod")
async def datev_callback_prod(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code:
        return HTMLResponse("<h2>Authorization failed: No code returned.</h2>")
    # Exchange code for access token (production)
    data = {
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": code,
        "redirect_uri": REDIRECT_URI + "/prod"
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(DATEV_TOKEN_URL_PROD, data=data)
        try:
            response.raise_for_status()
            token_data = response.json()
            access_token = token_data.get("access_token")
        except Exception:
            return HTMLResponse(f"<h2>Token exchange failed:</h2><pre>{response.text}</pre>")
    html = f"""
    <h2>Production Authentication successful!</h2>
    <p>Access Token:</p>
    <pre>{access_token}</pre>
    <p>Copy this token and paste it in your app, or store it in localStorage.</p>
    <a href='http://localhost:3000'>Go to App</a>
    """
    return HTMLResponse(html)

@app.get("/clients-sandbox")
async def get_clients_sandbox(access_token: str = "demo_token", filter: str = None, skip: int = 0, top: int = 100):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    url = "https://accounting-clients.api.datev.de/platform-sandbox/v2/clients"
    params = {"skip": skip, "top": top}
    if filter:
        params["filter"] = filter
    headers = {
        "Authorization": f"Bearer {access_token}",
        "X-Datev-Client-ID": CLIENT_ID,
        "accept": "application/json;charset=utf-8"
    }
    logger.info(f"DATEV /clients headers: {headers}")
    logger.info(f"DATEV /clients url: {url} params: {params}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"DATEV error: {e.response.text}")
            raise HTTPException(status_code=500, detail=f"DATEV error: {e.response.text}")

@app.get("/upload-job/{job_id}")
async def get_upload_job(job_id: str):
    """Get information about a specific upload job including all logs"""
    try:
        upload_handler = UploadHandler()
        job_info = upload_handler.get_job_info(job_id)
        if job_info is None:
            raise HTTPException(status_code=404, detail="Upload job not found")
        return job_info
    except Exception as e:
        logger.error(f"Error getting upload job {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error retrieving job: {str(e)}")

@app.delete("/upload-job/{job_id}")
async def delete_upload_job(job_id: str):
    """Delete an upload job and all its files"""
    try:
        upload_handler = UploadHandler()
        success = upload_handler.cleanup_job(job_id)
        if not success:
            raise HTTPException(status_code=404, detail="Upload job not found")
        return {"detail": f"Upload job {job_id} deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting upload job {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error deleting job: {str(e)}")

@app.get("/upload-job/{job_id}/file/{filename}")
async def get_job_file_content(job_id: str, filename: str):
    """Get the content of a specific file from a job for review purposes"""
    try:
        upload_handler = UploadHandler()
        job_info = upload_handler.get_job_info(job_id)
        if job_info is None:
            raise HTTPException(status_code=404, detail="Upload job not found")
        
        # Find the file in the job
        file_info = None
        for file in job_info.get("files", []):
            if file["name"] == filename:
                file_info = file
                break
        
        if not file_info:
            raise HTTPException(status_code=404, detail="File not found in job")
        
        file_path = file_info["path"]
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found on disk")
        
        # Read file content
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            # If UTF-8 fails, try with a different encoding or return binary info
            with open(file_path, 'rb') as f:
                content = f.read()
                return {
                    "filename": filename,
                    "size": len(content),
                    "type": "binary",
                    "message": "This is a binary file and cannot be displayed as text."
                }
        
        return {
            "filename": filename,
            "content": content,
            "size": len(content),
            "type": "text"
        }
        
    except Exception as e:
        logger.error(f"Error reading file {filename} from job {job_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error reading file: {str(e)}")

@app.get("/upload-job/{job_id}/extf-buchungen")
async def get_zip_extf_buchungen(job_id: str):
    """For a ZIP job, parse the EXTF and check for each Buchungs GUID if a matching document exists."""
    import csv
    upload_handler = UploadHandler()
    job_info = upload_handler.get_job_info(job_id)
    if not job_info:
        raise HTTPException(status_code=404, detail="Job not found")
    files = job_info.get("files", [])
    # Find EXTF file
    extf_file = next((f for f in files if f["name"].lower().endswith('.extf') or f["name"].lower().endswith('.csv')), None)
    if not extf_file:
        raise HTTPException(status_code=404, detail="No EXTF/CSV file found in ZIP job")
    # Read EXTF content (semicolon delimiter, skip metadata line)
    try:
        with open(extf_file["path"], encoding="utf-8") as f:
            lines = f.readlines()
            if len(lines) > 1:
                lines = lines[1:]  # skip metadata line
            reader = csv.DictReader(lines, delimiter=';')
            rows = list(reader)
            fieldnames = reader.fieldnames or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse EXTF: {str(e)}")
    # Find Buchungs GUID column (case-insensitive)
    guid_col = next((col for col in fieldnames if col.strip().lower() in ["buchungs guid", "buchungsguid", "guid"]), None)
    if not guid_col and fieldnames:
        guid_col = fieldnames[0]  # fallback to first column
    # Build set of document filenames (case-insensitive, no extension, strip)
    doc_files = set()
    for f in files:
        if f["name"] != extf_file["name"]:
            doc_files.add(f["name"].rsplit('.', 1)[0].strip().lower())
    # For each buchung, check if document exists
    result = []
    for row in rows:
        guid = (row.get(guid_col) or '').strip()
        has_doc = guid.strip().lower() in doc_files if guid else False
        result.append({
            "guid": guid,
            "has_document": has_doc,
            "row": row
        })
    return {
        "fieldnames": fieldnames,
        "guid_column": guid_col,
        "buchungen": result
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
