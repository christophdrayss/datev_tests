from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import os
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
import json
from datetime import datetime, timedelta
import aiofiles
from PIL import Image
import io

app = FastAPI(title="DATEV Document Upload Service", version="1.0.0")

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
DATEV_SANDBOX_BASE_URL = "https://api-name.api.datev.de/platform-sandbox"
DATEV_PRODUCTION_BASE_URL = "https://api-name.api.datev.de/platform"
UPLOAD_DIR = "uploads"
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB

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

class DatevDocumentUpload(BaseModel):
    client_id: str
    document_type: str
    note: Optional[str] = None

# In-memory storage for tokens (in production, use a proper database)
token_storage = {}

class DatevAPI:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.client = httpx.AsyncClient()
    
    async def get_access_token(self, client_id: str, client_secret: str, code: str, redirect_uri: str) -> str:
        """Get access token from DATEV OAuth"""
        token_url = f"{self.base_url}/oauth/token"
        data = {
            "grant_type": "authorization_code",
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": redirect_uri
        }
        
        try:
            response = await self.client.post(token_url, data=data)
            response.raise_for_status()
            token_data = response.json()
            return token_data.get("access_token")
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Token request failed: {e.response.text}")
    
    async def get_clients(self, access_token: str) -> List[DatevClient]:
        """Get available clients for the authenticated user"""
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients"
        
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
    
    async def get_client(self, access_token: str, client_id: str) -> DatevClient:
        """Get specific client details"""
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients/{client_id}"
        
        try:
            response = await self.client.get(url, headers=headers)
            response.raise_for_status()
            client_data = response.json()
            
            return DatevClient(
                id=client_data["id"],
                name=client_data["name"],
                advisor_number=client_data.get("advisorNumber", ""),
                client_number=client_data.get("clientNumber", "")
            )
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Failed to get client: {e.response.text}")
    
    async def get_document_types(self, access_token: str, client_id: str) -> List[DatevDocumentType]:
        """Get available document types for a client"""
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients/{client_id}/document-types"
        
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
        """Upload a document to DATEV"""
        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.base_url}/accounting-documents/clients/{client_id}/documents"
        
        metadata = {
            "document_type": document_type,
            "note": note or ""
        }
        
        try:
            with open(file_path, "rb") as f:
                files = {"file": f}
                data = {"metadata": json.dumps(metadata)}
                response = await self.client.post(url, headers=headers, files=files, data=data)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=400, detail=f"Failed to upload document: {e.response.text}")
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="File not found")

# Initialize DATEV API instances
datev_sandbox = DatevAPI(DATEV_SANDBOX_BASE_URL)
datev_production = DatevAPI(DATEV_PRODUCTION_BASE_URL)

def get_datev_api(environment: str = "sandbox"):
    """Get DATEV API instance based on environment"""
    return datev_sandbox if environment == "sandbox" else datev_production

async def optimize_image(file_path: str) -> str:
    """Optimize image for better OCR and smaller file size"""
    try:
        with Image.open(file_path) as img:
            # Convert to RGB if necessary
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            
            # Optimize quality for OCR while keeping file size reasonable
            optimized_path = file_path.replace('.', '_optimized.')
            img.save(optimized_path, 'JPEG', quality=85, optimize=True)
            return optimized_path
    except Exception as e:
        print(f"Image optimization failed: {e}")
        return file_path

@app.post("/auth/datev")
async def authenticate_datev(auth_request: DatevAuthRequest):
    """Authenticate with DATEV and get access token"""
    try:
        datev_api = get_datev_api()
        access_token = await datev_api.get_access_token(
            auth_request.client_id,
            auth_request.client_secret,
            auth_request.code,
            auth_request.redirect_uri
        )
        
        if access_token:
            token_storage[auth_request.client_id] = {
                "access_token": access_token,
                "expires_at": datetime.now() + timedelta(hours=1)
            }
            return {"success": True, "access_token": access_token}
        else:
            raise HTTPException(status_code=400, detail="Failed to get access token")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/clients")
async def get_clients(environment: str = "sandbox"):
    """Get available clients for the authenticated user"""
    try:
        # In a real application, you'd get the access token from the session/user
        # For demo purposes, we'll use a placeholder
        access_token = "demo_token"
        datev_api = get_datev_api(environment)
        clients = await datev_api.get_clients(access_token)
        return {"clients": [client.dict() for client in clients]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/clients/{client_id}")
async def get_client(client_id: str, environment: str = "sandbox"):
    """Get specific client details"""
    try:
        access_token = "demo_token"
        datev_api = get_datev_api(environment)
        client = await datev_api.get_client(access_token, client_id)
        return client.dict()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/clients/{client_id}/document-types")
async def get_document_types(client_id: str, environment: str = "sandbox"):
    """Get available document types for a client"""
    try:
        access_token = "demo_token"
        datev_api = get_datev_api(environment)
        document_types = await datev_api.get_document_types(access_token, client_id)
        return {"document_types": [doc_type.dict() for doc_type in document_types]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    client_id: str = Form(...),
    document_type: str = Form(...),
    note: Optional[str] = Form(None),
    environment: str = Form("sandbox")
):
    """Upload a document to DATEV"""
    try:
        # Validate file size
        if file.size and file.size > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="File too large. Maximum size is 20MB")
        
        # Save uploaded file
        file_path = os.path.join(UPLOAD_DIR, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        async with aiofiles.open(file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        # Optimize image if it's an image file
        if file.content_type and file.content_type.startswith('image/'):
            file_path = await optimize_image(file_path)
        
        # Upload to DATEV
        access_token = "demo_token"
        datev_api = get_datev_api(environment)
        result = await datev_api.upload_document(
            access_token, client_id, file_path, document_type, note
        )
        
        # Clean up temporary file
        try:
            os.remove(file_path)
        except:
            pass
        
        return {"success": True, "document_id": result.get("id"), "message": "Document uploaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000) 