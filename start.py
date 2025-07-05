#!/usr/bin/env python3
"""
Startup script for DATEV Document Upload Service
This script can start both the backend and frontend applications
"""

import subprocess
import sys
import os
import time
import signal
import threading
from pathlib import Path

def run_backend():
    """Run the FastAPI backend server"""
    print("Starting FastAPI backend server...")
    try:
        subprocess.run([sys.executable, "app.py"], check=True)
    except KeyboardInterrupt:
        print("\nBackend server stopped.")
    except Exception as e:
        print(f"Error starting backend: {e}")

def run_frontend():
    """Run the React frontend development server"""
    print("Starting React frontend development server...")
    frontend_dir = Path("frontend")
    
    if not frontend_dir.exists():
        print("Frontend directory not found. Please run 'npm install' in the frontend directory first.")
        return
    
    try:
        # Change to frontend directory and start npm
        os.chdir(frontend_dir)
        subprocess.run(["npm", "start"], check=True)
    except KeyboardInterrupt:
        print("\nFrontend server stopped.")
    except FileNotFoundError:
        print("npm not found. Please install Node.js and npm first.")
    except Exception as e:
        print(f"Error starting frontend: {e}")

def main():
    """Main function to start both applications"""
    print("DATEV Document Upload Service")
    print("=" * 40)
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "backend":
            run_backend()
        elif command == "frontend":
            run_frontend()
        elif command == "install":
            install_dependencies()
        else:
            print_usage()
    else:
        print_usage()

def install_dependencies():
    """Install dependencies for both backend and frontend"""
    print("Installing dependencies...")
    
    # Install Python dependencies
    print("Installing Python dependencies...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        print("✅ Python dependencies installed successfully")
    except subprocess.CalledProcessError:
        print("❌ Failed to install Python dependencies")
        return
    
    # Install Node.js dependencies
    print("Installing Node.js dependencies...")
    frontend_dir = Path("frontend")
    if frontend_dir.exists():
        try:
            os.chdir(frontend_dir)
            subprocess.run(["npm", "install"], check=True)
            print("✅ Node.js dependencies installed successfully")
        except subprocess.CalledProcessError:
            print("❌ Failed to install Node.js dependencies")
        except FileNotFoundError:
            print("❌ npm not found. Please install Node.js and npm first.")
    else:
        print("❌ Frontend directory not found")

def print_usage():
    """Print usage information"""
    print("Usage:")
    print("  python start.py backend    - Start only the backend server")
    print("  python start.py frontend   - Start only the frontend server")
    print("  python start.py install    - Install dependencies")
    print()
    print("To run both applications:")
    print("  1. Start backend: python start.py backend")
    print("  2. In another terminal, start frontend: python start.py frontend")
    print()
    print("Or run them manually:")
    print("  Backend:  python app.py")
    print("  Frontend: cd frontend && npm start")

if __name__ == "__main__":
    main() 