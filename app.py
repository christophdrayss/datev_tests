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
from datetime import datetime
import aiofiles
from PIL import Image
from urllib.parse import urlencode
import unicodedata, re
from dotenv import load_dotenv
import secrets, hashlib, base64
from config import setup_logging
import uuid
from upload_handler import UploadHandler
import zipfile

app = FastAPI(title="DATEV Document Upload Service", version="1.1.0")

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

load_dotenv()

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------
CLIENT_ID = os.getenv("DATEV_CLIENT_ID", "b210497353bffdf8bedb9df93ad5e395")
CLIENT_SECRET = os.getenv("DATEV_CLIENT_SECRET", "5cf69ef59fc98edb6ed958a4e831e310")
REDIRECT_URI = os.getenv("DATEV_REDIRECT_URI")  # e.g. http://localhost:8000/auth/datev/callback/dev
BASE_URL = os.getenv("BASE_URL", "http://localhost:3000")

UPLOAD_DIR = "uploads"
JOBS_DIR = "jobs"
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(JOBS_DIR, exist_ok=True)

# ---------------------------------------------------------------------
# DATEV endpoints/scopes (env-aware)
# ---------------------------------------------------------------------
AUTHZ_URL = {
    "sandbox": "https://login.datev.de/openidsandbox/authorize",
    "prod":    "https://login.datev.de/openid/authorize",
}
TOKEN_URL = {
    "sandbox": "https://sandbox-api.datev.de/token",
    "prod":    "https://api.datev.de/token",
}
# Scopes for the products you use (AuthN + product scopes)
SCOPES = {
    "sandbox": "openid profile email datev:accounting:clients accounting:documents datev:accounting:extf-files-import",
    "prod":    "openid profile email datev:accounting:clients accounting:documents datev:accounting:extf-files-import",
}
# Product API bases
API_BASE = {
    "sandbox": {
        "clients":   "https://accounting-clients.api.datev.de/platform-sandbox/v2",
        "documents": "https://accounting-documents.api.datev.de/platform-sandbox/v2",
        "extf":      "https://accounting-extf-files.api.datev.de/platform-sandbox/v3",
    },
    "prod": {
        "clients":   "https://accounting-clients.api.datev.de/platform/v2",
        "documents": "https://accounting-documents.api.datev.de/platform/v2",
        "extf":      "https://accounting-extf-files.api.datev.de/platform/v3",
    },
}
def svc(env: str, name: str) -> str:
    env = "sandbox" if env not in ("sandbox", "prod") else env
    return API_BASE[env][name]

# In-memory storage for tokens (for demo only)
token_storage: Dict[str, Dict[str, Any]] = {}

# Temporary in-memory store for PKCE and state (for demo only)
pkce_store: Dict[str, Dict[str, str]] = {}

# --- Logging Setup ---
logger = setup_logging()

# ---------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------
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

# ---------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------
async def optimize_image(file_path: str) -> str:
    try:
        with Image.open(file_path) as img:
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            optimized_path = file_path.replace('.', '_optimized.')
            img.save(optimized_path, 'JPEG', quality=85, optimize=True)
            return optimized_path
    except Exception as e:
        logger.warning(f"Image optimization failed: {e}")
        return file_path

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

def _basic_auth_header() -> str:
    return base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode("utf-8")).decode()

# ---------------------------------------------------------------------
# DATEV API wrapper
# ---------------------------------------------------------------------
class DatevAPI:
    """
    Thin wrapper using the correct product bases per method + env.
    """
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60)

    async def exchange_code_for_token(self, code: str, environment: str, redirect_uri: str, code_verifier: Optional[str] = None) -> Dict[str, Any]:
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        }
        headers = {
            "Authorization": f"Basic {_basic_auth_header()}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        # PKCE support if provided
        if code_verifier:
            data["code_verifier"] = code_verifier

        token_url = TOKEN_URL["sandbox" if environment != "prod" else "prod"]
        logger.info(f"[TOKEN] POST {token_url} | data={ {k:('***' if k in ('code','code_verifier') else v) for k,v in data.items()} }")
        r = await self.client.post(token_url, data=data, headers=headers)
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError:
            logger.error(f"[TOKEN] Error: {r.text}")
            raise HTTPException(status_code=400, detail=f"Token request failed: {r.text}")
        return r.json()

    async def get_clients(self, access_token: str, environment: str) -> List[DatevClient]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-DATEV-Client-Id": CLIENT_ID,
            "accept": "application/json;charset=utf-8",
        }
        url = f"{svc(environment, 'clients')}/clients"
        logger.info(f"[REQUEST] GET {url}")
        r = await self.client.get(url, headers=headers)
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError:
            logger.error(f"[CLIENTS] Error: {r.text}")
            raise HTTPException(status_code=400, detail=f"Failed to get clients: {r.text}")
        data = r.json()
        clients = []
        for c in data.get("clients", []):
            clients.append(
                DatevClient(
                    id=c["id"],
                    name=c["name"],
                    advisor_number=c.get("advisorNumber", ""),
                    client_number=c.get("clientNumber", ""),
                )
            )
        return clients

    async def get_document_types(self, access_token: str, client_id: str, environment: str) -> List[DatevDocumentType]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-DATEV-Client-Id": CLIENT_ID,
            "accept": "application/json;charset=utf-8",
        }
        url = f"{svc(environment, 'documents')}/clients/{client_id}/document-types"
        logger.info(f"[REQUEST] GET {url}")
        r = await self.client.get(url, headers=headers)
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError:
            logger.error(f"[DOC TYPES] Error: {r.text}")
            raise HTTPException(status_code=400, detail=f"Failed to get document types: {r.text}")
        data = r.json()
        items = []
        for dt in data.get("documentTypes", []):
            items.append(
                DatevDocumentType(
                    id=dt["id"],
                    name=dt["name"],
                    description=dt.get("description"),
                )
            )
        return items

    async def upload_document(self, access_token: str, client_id: str, file_path: str, environment: str,
                              document_type: Optional[str] = None, note: Optional[str] = None) -> Dict[str, Any]:
        def sanitize_filename(filename: str) -> str:
            filename = unicodedata.normalize('NFC', filename)
            allowed = r"A-Za-z0-9 \&\(\)\+\-\._ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ"
            filename = re.sub(f'[^{allowed}]', '_', filename)
            return filename

        sanitized_filename = sanitize_filename(os.path.basename(file_path))
        url = f"{svc(environment, 'documents')}/clients/{client_id}/documents"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-DATEV-Client-Id": CLIENT_ID,
            "accept": "application/json",
        }
        metadata: Dict[str, Any] = {}
        if document_type:
            metadata["document_type"] = document_type
        if note:
            metadata["note"] = note

        logger.info(f"[REQUEST] POST {url} | file={sanitized_filename} | meta={metadata}")
        try:
            with open(file_path, "rb") as f:
                files = {"file": (sanitized_filename, f, None)}
                data = {"metadata": json.dumps(metadata)} if metadata else {}
                r = await self.client.post(url, headers=headers, files=files, data=data)
                try:
                    r.raise_for_status()
                except httpx.HTTPStatusError:
                    # Try to return JSON error body if available
                    try:
                        return r.json()
                    except Exception:
                        raise
                return r.json()
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="File not found")

datev_api = DatevAPI()

# ---------------------------------------------------------------------
# Auth flows
# ---------------------------------------------------------------------
@app.get("/auth/datev/login")
def datev_login(environment: str = "sandbox"):
    env = "sandbox" if environment != "prod" else "prod"
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    # For a simple code flow (no PKCE)
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI if env == "sandbox" else f"{REDIRECT_URI}/prod",
        "response_type": "code",
        "scope": SCOPES[env],
        "state": state,
        "nonce": nonce,
    }
    url = f"{AUTHZ_URL[env]}?{urlencode(params)}"
    return RedirectResponse(url)

@app.get("/auth/datev/callback")
async def datev_callback(request: Request):
    # Backward-compat for your earlier single callback (sandbox)
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code:
        return HTMLResponse("<h2>Authorization failed: No code returned.</h2>")
    token_data = await datev_api.exchange_code_for_token(code, "sandbox", REDIRECT_URI)
    access_token = token_data.get("access_token")
    frontend_url = BASE_URL
    redirect_url = f"{frontend_url}?token={access_token}"
    return RedirectResponse(url=redirect_url)

# ---- Dev (sandbox) with PKCE ----
@app.get("/auth/datev/login/dev")
def datev_login_dev():
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b'=').decode()
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)

    pkce_store[state] = {"code_verifier": code_verifier, "nonce": nonce}

    redirect_uri_dev = f"{REDIRECT_URI.rstrip('/')}/dev"   # <-- EXACT match to what you whitelisted
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": redirect_uri_dev,
        "response_type": "code",
        "scope": SCOPES["sandbox"],
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        # Try without Windows SSO while debugging:
        # "enableWindowsSso": "true",
    }
    return RedirectResponse(f"{AUTHZ_URL['sandbox']}?{urlencode(params)}")

@app.get("/auth/datev/login/prod")
def datev_login_prod():
    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": f"{REDIRECT_URI}/prod",
        "response_type": "code",
        "scope": SCOPES["prod"],
        "state": state,
        "nonce": nonce,
    }
    url = f"{AUTHZ_URL['prod']}?{urlencode(params)}"
    return RedirectResponse(url)

@app.get("/auth/datev/callback/dev")
async def datev_callback_dev(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    pkce = pkce_store.pop(state, None)
    if not code or not pkce:
        return HTMLResponse("<h2>Missing code/state or session expired.</h2>")

    redirect_uri_dev = f"{REDIRECT_URI.rstrip('/')}/dev"   # <-- same value
    token_data = await datev_api.exchange_code_for_token(
        code=code,
        environment="sandbox",
        redirect_uri=redirect_uri_dev,
        code_verifier=pkce["code_verifier"],
    )
    access_token = token_data.get("access_token")
    return RedirectResponse(f"{BASE_URL}/login?token={access_token}")


@app.get("/auth/datev/callback/prod")
async def datev_callback_prod(request: Request):
    code = request.query_params.get("code")
    if not code:
        return HTMLResponse("<h2>Authorization failed: No code returned.</h2>")
    try:
        token_data = await datev_api.exchange_code_for_token(
            code=code,
            environment="prod",
            redirect_uri=f"{REDIRECT_URI}/prod",
        )
    except HTTPException as e:
        return HTMLResponse(f"<h2>Token exchange failed:</h2><pre>{e.detail}</pre>")

    access_token = token_data.get("access_token")
    html = f"""
    <h2>Production Authentication successful!</h2>
    <p>Access Token:</p>
    <pre>{access_token}</pre>
    <p>Copy this token and paste it in your app, or store it in localStorage.</p>
    <a href='{BASE_URL}'>Go to App</a>
    """
    return HTMLResponse(html)
    

# ---------------------------------------------------------------------
# Product API endpoints (sample wrappers)
# ---------------------------------------------------------------------
@app.get("/clients")
async def get_clients(environment: str = "sandbox", access_token: str = "demo_token"):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    clients = await datev_api.get_clients(access_token, environment)
    return {"clients": [c.dict() for c in clients]}

@app.get("/clients/{client_id}/document-types")
async def get_document_types(client_id: str, environment: str = "sandbox", access_token: str = "demo_token"):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    items = await datev_api.get_document_types(access_token, client_id, environment)
    return {"document_types": [x.dict() for x in items]}

# Direct sandbox clients endpoint (kept, now consistent headers)
@app.get("/clients-sandbox")
async def get_clients_sandbox(access_token: str = "demo_token", filter: str = None, skip: int = 0, top: int = 100):
    if access_token == "demo_token":
        raise HTTPException(status_code=401, detail="Valid access token required")
    url = f"{svc('sandbox', 'clients')}/clients"
    params = {"skip": skip, "top": top}
    if filter:
        params["filter"] = filter
    headers = {
        "Authorization": f"Bearer {access_token}",
        "X-DATEV-Client-Id": CLIENT_ID,
        "accept": "application/json;charset=utf-8",
    }
    logger.info(f"[CLIENTS SBX] GET {url} params={params}")
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            r = await client.get(url, headers=headers, params=params)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"DATEV error: {e.response.text}")
            raise HTTPException(status_code=500, detail=f"DATEV error: {e.response.text}")

# ---------------------------------------------------------------------
# Job Endpoints
# ---------------------------------------------------------------------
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

        result_log: List[Dict[str, Any]] = []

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
                    # Assumes UploadHandler.upload_document posts to the correct documents host
                    doc_result = await upload_handler.upload_document(mock_file, client_id, access_token, note=note)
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
                    # Assumes UploadHandler.upload_extf posts to the extf v3 host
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
            # Non-zip jobs: single file logic
            files = os.listdir(upload_dir)
            if not files:
                raise Exception("No files found in upload directory")
            file_name = files[0]
            file_path = os.path.join(upload_dir, file_name)
            if not os.path.isfile(file_path):
                raise Exception(f"File not found: {file_path}")

            class MockUploadFile:
                def __init__(self, filename: str, file_path: str):
                    self.filename = filename
                    self.file_path = file_path
                async def read(self):
                    with open(self.file_path, 'rb') as f:
                        return f.read()

            mock_file = MockUploadFile(file_name, file_path)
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

# ---------------------------------------------------------------------
# Upload endpoints -> create jobs
# ---------------------------------------------------------------------
async def handle_job_upload(file: UploadFile, client_id: str, access_token: str, job_type: str,
                            note: Optional[str] = None, environment: str = "sandbox"):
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
            logger.error(f"Error unzipping file: {e}")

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

    # Also update the job index.json in the upload folder
    index_path = os.path.join(upload_dir, "index.json")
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
    access_token: str = Form(...),
):
    return await handle_job_upload(file, client_id, access_token, job_type="document", note=note, environment=environment)

@app.post("/upload-extf")
async def upload_extf(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    environment: str = Form("sandbox"),
    access_token: str = Form(...),
):
    return await handle_job_upload(file, client_id, access_token, job_type="extf", environment=environment)

@app.post("/upload-zip")
async def upload_zip(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    environment: str = Form("sandbox"),
    access_token: str = Form(...),
):
    return await handle_job_upload(file, client_id, access_token, job_type="zip", environment=environment)

# ---------------------------------------------------------------------
# Upload job inspection helpers (use UploadHandler store)
# ---------------------------------------------------------------------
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
        for f in job_info.get("files", []):
            if f["name"] == filename:
                file_info = f
                break

        if not file_info:
            raise HTTPException(status_code=404, detail="File not found in job")

        file_path = file_info["path"]
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found on disk")

        # Read file content
        try:
            with open(file_path, 'r', encoding='utf-8') as fh:
                content = fh.read()
            return {"filename": filename, "content": content, "size": len(content), "type": "text"}
        except UnicodeDecodeError:
            with open(file_path, 'rb') as fh:
                content = fh.read()
            return {
                "filename": filename,
                "size": len(content),
                "type": "binary",
                "message": "This is a binary file and cannot be displayed as text.",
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
        with open(extf_file["path"], encoding="utf-8") as fh:
            lines = fh.readlines()
            if len(lines) > 1:
                lines = lines[1:]  # skip metadata line
            reader = csv.DictReader(lines, delimiter=';')
            rows = list(reader)
            fieldnames = reader.fieldnames or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse EXTF: {str(e)}")

    # Find Buchungs GUID column (case-insensitive)
    guid_col = next((col for col in fieldnames if col and col.strip().lower() in ["buchungs guid", "buchungsguid", "guid"]), None)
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
        result.append({"guid": guid, "has_document": has_doc, "row": row})

    return {"fieldnames": fieldnames, "guid_column": guid_col, "buchungen": result}

# ---------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------
@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# ---------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
