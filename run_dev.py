#!/usr/bin/env python3
"""
Development server script with auto-reload
Run this script to start the FastAPI server with automatic reloading on file changes
"""

import uvicorn
import os
import sys

if __name__ == "__main__":
    # Get the port from environment or use default
    port = int(os.getenv("PORT", 8000))
    
    # Get the host from environment or use default
    host = os.getenv("HOST", "127.0.0.1")
    
    print(f"Starting FastAPI development server with auto-reload...")
    print(f"Server will be available at: http://{host}:{port}")
    print(f"Auto-reload is enabled - server will restart when files change")
    print(f"Press Ctrl+C to stop the server")
    print("-" * 60)
    
    # Run uvicorn with auto-reload
    uvicorn.run(
        "app:app",  # Import string for your FastAPI app
        host=host,
        port=port,
        reload=True,  # Enable auto-reload
        reload_dirs=["."],  # Watch current directory for changes
        reload_excludes=["*.pyc", "__pycache__", "uploads/*", "*.log"],  # Exclude certain files/dirs
        log_level="info"
    ) 