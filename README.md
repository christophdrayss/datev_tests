# DATEV Document Upload Service

A comprehensive application for integrating with DATEV's Belegbilderservice Rechnungswesen API. This project consists of a Python FastAPI backend and a React frontend that allows users to authenticate with DATEV and upload documents.

## Features

- **DATEV OAuth Authentication**: Secure authentication with DATEV's OAuth 2.0 flow
- **Client Management**: View and select available DATEV clients
- **Document Type Management**: Dynamic fetching of available document types from DATEV
- **File Upload**: Drag-and-drop file upload with support for multiple formats
- **Image Optimization**: Automatic image optimization for better OCR and smaller file sizes
- **Environment Support**: Support for both Sandbox and Production environments
- **Modern UI**: Beautiful, responsive interface built with React and Tailwind CSS

## Project Structure

```
datev/
├── app.py                 # FastAPI backend application
├── requirements.txt       # Python dependencies
├── uploads/              # Temporary file storage
├── frontend/             # React frontend application
│   ├── public/
│   ├── src/
│   │   ├── App.js        # Main React component
│   │   ├── index.js      # React entry point
│   │   └── index.css     # Styles
│   ├── package.json      # Node.js dependencies
│   └── tailwind.config.js # Tailwind CSS configuration
└── README.md             # This file
```

## Prerequisites

- Python 3.8+
- Node.js 16+
- npm or yarn
- DATEV API credentials (Client ID, Client Secret)

## Installation

### Backend Setup

1. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the FastAPI server**:
   ```bash
   python app.py
   ```
   
   The backend will be available at `http://localhost:8000`

### Frontend Setup

1. **Navigate to the frontend directory**:
   ```bash
   cd frontend
   ```

2. **Install Node.js dependencies**:
   ```bash
   npm install
   ```

3. **Start the React development server**:
   ```bash
   npm start
   ```
   
   The frontend will be available at `http://localhost:3000`

## API Endpoints

### Authentication
- `POST /auth/datev` - Authenticate with DATEV OAuth

### Client Management
- `GET /clients` - Get available clients
- `GET /clients/{client_id}` - Get specific client details
- `GET /clients/{client_id}/document-types` - Get document types for a client

### File Upload
- `POST /upload` - Upload a document to DATEV

### Health Check
- `GET /health` - Health check endpoint

## Usage

### 1. Authentication

1. Open the application in your browser at `http://localhost:3000`
2. Enter your DATEV API credentials:
   - **Client ID**: Your DATEV application client ID
   - **Client Secret**: Your DATEV application client secret
   - **Redirect URI**: Your application's redirect URI
   - **Authorization Code**: The authorization code received from DATEV OAuth flow

### 2. Client Selection

1. After successful authentication, you'll see a list of available clients
2. Choose between Sandbox and Production environments
3. Select the client you want to upload documents to

### 3. Document Upload

1. Select a document type from the available options
2. Optionally add a note to the document
3. Drag and drop files or click to select files
4. Supported formats: PDF, DOC, DOCX, JPG, PNG, GIF, BMP (Max 20MB)

## DATEV API Integration

This application implements the DATEV Belegbilderservice Rechnungswesen API workflow:

1. **Permission Check**: Verify user permissions for the DATEV service
2. **Metadata Retrieval**: Fetch available document types from DATEV Belege online
3. **Document Upload**: Upload individual files/documents manually or automatically
4. **Recurring Verification**: Check permissions and metadata before each upload

### API Workflow Compliance

- ✅ **MUST**: Uses both endpoints for permission checking with pagination support
- ✅ **MUST**: Displays company name and advisor/client numbers
- ✅ **MUST**: Fetches document types and validates before upload
- ✅ **MUST**: Shows successful upload of documents with different types
- ✅ **MUST**: Implements image optimization for better OCR and smaller file sizes
- ✅ **SHOULD**: Supports note field for document metadata
- ✅ **DONT**: Avoids hardcoded document types and unnecessary API calls

## Configuration

### Environment Variables

You can configure the application by setting environment variables:

```bash
# DATEV API URLs
DATEV_SANDBOX_BASE_URL=https://api-name.api.datev.de/platform-sandbox
DATEV_PRODUCTION_BASE_URL=https://api-name.api.datev.de/platform

# File upload settings
MAX_FILE_SIZE=20971520  # 20MB in bytes
UPLOAD_DIR=uploads
```

### DATEV API Configuration

To use this application with DATEV, you need to:

1. Register your application with DATEV
2. Obtain Client ID and Client Secret
3. Configure redirect URIs
4. Set up proper OAuth flow

## Development

### Backend Development

The backend is built with FastAPI and includes:

- **Async HTTP client** for DATEV API communication
- **Image optimization** using Pillow
- **File handling** with aiofiles
- **CORS middleware** for frontend integration
- **Error handling** and validation

### Frontend Development

The frontend is built with React and includes:

- **Modern UI components** with Tailwind CSS
- **Drag-and-drop file upload** with react-dropzone
- **State management** with React hooks
- **Responsive design** for all screen sizes
- **Error handling** and loading states

## Security Considerations

- Store tokens securely (use environment variables in production)
- Implement proper session management
- Validate file types and sizes
- Use HTTPS in production
- Implement rate limiting
- Add proper logging and monitoring

## Production Deployment

For production deployment:

1. **Backend**:
   - Use a production ASGI server (e.g., Gunicorn with Uvicorn)
   - Set up proper environment variables
   - Configure database for token storage
   - Add monitoring and logging

2. **Frontend**:
   - Build the production version: `npm run build`
   - Serve static files with a web server
   - Configure proper CORS settings
   - Set up SSL certificates

## Troubleshooting

### Common Issues

1. **CORS Errors**: Ensure the backend CORS settings match your frontend URL
2. **File Upload Failures**: Check file size limits and supported formats
3. **Authentication Errors**: Verify DATEV API credentials and OAuth flow
4. **Image Optimization Issues**: Ensure Pillow is properly installed

### Debug Mode

To enable debug mode:

```bash
# Backend
export DEBUG=1
python app.py

# Frontend
npm start
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support with DATEV API integration, refer to the official DATEV documentation and API specifications. 