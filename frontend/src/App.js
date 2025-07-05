import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { BrowserRouter as Router, Route, Routes, Navigate, useNavigate } from 'react-router-dom';
import { useDropzone } from 'react-dropzone';
import { 
  CloudArrowUpIcon, 
  DocumentTextIcon, 
  CheckCircleIcon, 
  ExclamationTriangleIcon,
  ArrowRightOnRectangleIcon,
  UserIcon,
  BuildingOfficeIcon,
  DocumentArrowUpIcon
} from '@heroicons/react/24/outline';
import { Tab } from '@headlessui/react';
import Papa from 'papaparse';

// API base URL
const API_BASE_URL = 'http://localhost:8000';
const ENVIRONMENT = 'dev';

// --- Auth Utilities ---
const getToken = () => localStorage.getItem('datev_token');
const setToken = (token) => localStorage.setItem('datev_token', token);
const removeToken = () => localStorage.removeItem('datev_token');

// --- Private Route ---
function PrivateRoute({ children }) {
  const isAuthenticated = Boolean(getToken());
  return isAuthenticated ? children : <Navigate to="/login" replace />;
}

// --- Login Page ---
function LoginPage() {
  // Move hooks to top
  const [hasHandledToken, setHasHandledToken] = useState(false);

  useEffect(() => {
    if (hasHandledToken) return;
    // Handle token in URL (from backend redirect)
    const urlParams = new URLSearchParams(window.location.search);
    const tokenFromUrl = urlParams.get('token');
    if (tokenFromUrl) {
      setToken(tokenFromUrl);
      window.history.replaceState({}, document.title, '/dashboard');
      setHasHandledToken(true);
      window.location.reload();
    }
  }, [hasHandledToken]);

  const handleLogin = () => {
    window.location.href = `${API_BASE_URL}/auth/datev/login/${ENVIRONMENT}`;
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex justify-center">
          <div className="bg-white p-3 rounded-full shadow-lg">
            <DocumentTextIcon className="h-12 w-12 text-blue-600" />
          </div>
        </div>
        <h2 className="mt-6 text-center text-3xl font-extrabold text-gray-900">
          Datev Automatic Capital Call Accountant
        </h2>
        <p className="mt-2 text-center text-sm text-gray-600">
          Authenticate with DATEV to upload documents or Buchungsstapel
        </p>
      </div>
      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-4 shadow-xl rounded-xl sm:px-10">
          <button
            onClick={handleLogin}
            className="w-full flex justify-center py-3 px-4 border border-transparent rounded-lg shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors duration-200"
          >
            <DocumentArrowUpIcon className="h-5 w-5 mr-2" />
            Authenticate with DATEV
          </button>
        </div>
      </div>
    </div>
  );
}

// Utility function for conditional class names
function classNames(...classes) {
  return classes.filter(Boolean).join(' ');
}

// --- Unified File Upload Component ---
const UnifiedUpload = ({ selectedClient, environment, accessToken, uploadType, accept, supportedFormatsText, uploadUrl }) => {
  const [note, setNote] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);

  const onDrop = async (acceptedFiles) => {
    if (!selectedClient) {
      setUploadStatus({ type: 'error', message: 'Please select a client' });
      return;
    }
    setUploading(true);
    setUploadStatus(null);
    try {
      const formData = new FormData();
      formData.append('file', acceptedFiles[0]);
      formData.append('client_id', selectedClient.id);
      formData.append('note', note);
      if (environment) formData.append('environment', environment);
      formData.append('access_token', accessToken);
      await axios.post(uploadUrl, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadStatus({ type: 'success', message: `${uploadType.toUpperCase()} uploaded successfully!` });
      setNote('');
    } catch (err) {
      setUploadStatus({ type: 'error', message: err.response?.data?.detail || `${uploadType.toUpperCase()} upload failed` });
    } finally {
      setUploading(false);
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept,
    maxSize: 20 * 1024 * 1024, // 20MB
    disabled: uploading
  });

  if (!selectedClient) return null;

  return (
    <div className="space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
        <div className="flex items-center">
          <BuildingOfficeIcon className="h-5 w-5 text-blue-600 mr-2" />
          <div>
            <h3 className="text-lg font-medium text-blue-900">
              Upload to {selectedClient.name}
            </h3>
            <p className="text-sm text-blue-700">
              Advisor: {selectedClient.advisor_number} | Client: {selectedClient.client_number}
            </p>
          </div>
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Note (Optional)
        </label>
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={3}
          className="block w-full border border-gray-300 rounded-lg px-3 py-2 shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          placeholder="Add a note to the document..."
        />
      </div>
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors duration-200 ${
          isDragActive
            ? 'border-blue-400 bg-blue-50'
            : 'border-gray-300 hover:border-blue-400 hover:bg-blue-50'
        } ${uploading ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
      >
        <input {...getInputProps()} />
        <CloudArrowUpIcon className="mx-auto h-12 w-12 text-gray-400" />
        <p className="mt-2 text-sm text-gray-600">
          {isDragActive
            ? 'Drop the files here...'
            : 'Drag and drop files here, or click to select files'}
        </p>
        <p className="text-xs text-gray-500 mt-1">
          {supportedFormatsText}
        </p>
      </div>
      {uploadStatus && (
        <div className={`rounded-lg p-4 ${
          uploadStatus.type === 'success' ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'
        }`}>
          <div className="flex">
            {uploadStatus.type === 'success' ? (
              <CheckCircleIcon className="h-5 w-5 text-green-400" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-400" />
            )}
            <div className="ml-3">
              <p className={`text-sm font-medium ${
                uploadStatus.type === 'success' ? 'text-green-800' : 'text-red-800'
              }`}>
                {uploadStatus.message}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// --- Jobs Overview Component ---
const JobsOverview = ({}) => {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedJob, setSelectedJob] = useState(null);
  const [executingJobId, setExecutingJobId] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const [reviewJob, setReviewJob] = useState(null);
  const [fileContent, setFileContent] = useState(null);
  const [loadingFile, setLoadingFile] = useState(false);

  useEffect(() => {
    setLoading(true);
    axios.get('http://localhost:8000/jobs')
      .then(res => {
        setJobs(res.data.jobs || []);
        setError('');
      })
      .catch(err => {
        setError('Failed to fetch jobs');
      })
      .finally(() => setLoading(false));
  }, [refresh]);

  const handleExecute = async (jobId) => {
    setExecutingJobId(jobId);
    try {
      await axios.post(`http://localhost:8000/jobs/${jobId}/execute`);
      setRefresh(r => r + 1);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to execute job');
    } finally {
      setExecutingJobId(null);
    }
  };

  const handleReviewFiles = async (job) => {
    setReviewJob(job);
    setFileContent(null);
    setLoadingFile(true);
    
    try {
      // Get job details from the upload handler
      const response = await axios.get(`http://localhost:8000/upload-job/${job.id}`);
      const jobInfo = response.data;
      
      if (job.type === 'extf' && jobInfo.files && jobInfo.files.length > 0) {
        // For EXTF files, try to read and display the content
        const extfFile = jobInfo.files.find(f => f.name.endsWith('.extf') || f.name.endsWith('.csv'));
        if (extfFile) {
          // Fetch the actual file content from the backend
          const fileResponse = await axios.get(`http://localhost:8000/upload-job/${job.id}/file/${extfFile.name}`);
          const fileData = fileResponse.data;
          
          setFileContent({
            type: 'extf',
            filename: extfFile.name,
            content: fileData.content || fileData.message,
            size: fileData.size,
            fileType: fileData.type
          });
        }
      } else if (job.type === 'document' && jobInfo.files) {
        // For documents, just list the files
        setFileContent({
          type: 'document',
          files: jobInfo.files
        });
      } else if (job.type === 'zip') {
        // For ZIP files, fetch buchungen info
        try {
          const extfRes = await axios.get(`http://localhost:8000/upload-job/${job.id}/extf-buchungen`);
          setFileContent({
            type: 'zip-buchungen',
            ...extfRes.data
          });
        } catch (err) {
          setFileContent({
            type: 'error',
            message: 'Failed to parse EXTF in ZIP: ' + (err.response?.data?.detail || err.message)
          });
        }
      }
    } catch (err) {
      console.error('Error loading job files:', err);
      setFileContent({
        type: 'error',
        message: 'Failed to load job files: ' + (err.response?.data?.detail || err.message)
      });
    } finally {
      setLoadingFile(false);
    }
  };

  const statusBadge = (status) => {
    const color =
      status === 'done' ? 'bg-green-100 text-green-800' :
      status === 'pending' ? 'bg-yellow-100 text-yellow-800' :
      status === 'processing' ? 'bg-blue-100 text-blue-800' :
      status === 'error' ? 'bg-red-100 text-red-800' :
      'bg-gray-100 text-gray-800';
    return <span className={`px-2 py-1 rounded text-xs font-semibold ${color}`}>{status}</span>;
  };

  // Helper to parse CSV to array
  function parseCsvToTable(csvString) {
    // Use PapaParse for robust CSV parsing
    const parsed = Papa.parse(csvString.trim(), { skipEmptyLines: true });
    return parsed.data;
  }

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Jobs Overview</h2>
      {loading ? (
        <div className="text-gray-500">Loading jobs...</div>
      ) : error ? (
        <div className="text-red-500">{error}</div>
      ) : (
        <div className="overflow-x-auto rounded-lg shadow border border-gray-200 bg-white">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Type</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Client</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider"># Files</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Created At</th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {jobs.map(job => (
                <tr key={job.id} className="hover:bg-blue-50 transition-colors">
                  <td className="px-6 py-4 whitespace-nowrap font-medium text-gray-900">{job.type.toUpperCase()}</td>
                  <td className="px-6 py-4 whitespace-nowrap text-gray-700">{job.client_id}</td>
                  <td className="px-6 py-4 whitespace-nowrap text-gray-700">{job.files.length}</td>
                  <td className="px-6 py-4 whitespace-nowrap">{statusBadge(job.status)}</td>
                  <td className="px-6 py-4 whitespace-nowrap text-gray-500 text-xs">{new Date(job.created_at).toLocaleString()}</td>
                  <td className="px-6 py-4 whitespace-nowrap space-x-2">
                    <button
                      className="text-blue-600 hover:text-blue-800 text-sm font-medium"
                      onClick={() => setSelectedJob(job)}
                    >
                      Details
                    </button>
                    <button
                      className="text-purple-600 hover:text-purple-800 text-sm font-medium"
                      onClick={() => handleReviewFiles(job)}
                    >
                      Review Files
                    </button>
                    <button
                      className={classNames(
                        "text-green-600 hover:text-green-800 text-sm font-medium",
                        (job.status !== 'pending' && job.status !== 'error') && 'opacity-50 cursor-not-allowed'
                      )}
                      onClick={() => handleExecute(job.id)}
                      disabled={job.status !== 'pending' && job.status !== 'error' || executingJobId === job.id}
                    >
                      {executingJobId === job.id ? 'Executing...' : 'Execute'}
                    </button>
                  </td>
                </tr>
              ))}
              {jobs.length === 0 && (
                <tr><td colSpan={6} className="text-center py-8 text-gray-400">No jobs found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      
      {/* Job Details Modal */}
      {selectedJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-40">
          <div className="bg-white rounded-xl shadow-xl max-w-lg w-full max-h-[calc(100vh-32px)] h-auto p-6 relative flex flex-col">
            <div className="flex-shrink-0 flex justify-between items-center">
              <h3 className="text-xl font-bold mb-2">Job Details</h3>
              <button className="text-gray-400 hover:text-gray-600 text-2xl ml-4" onClick={() => setSelectedJob(null)}>&times;</button>
            </div>
            <div className="flex-1 overflow-auto mt-2 space-y-2 text-sm">
              <div><span className="font-semibold">ID:</span> {selectedJob.id}</div>
              <div><span className="font-semibold">Type:</span> {selectedJob.type.toUpperCase()}</div>
              <div><span className="font-semibold">Client:</span> {selectedJob.client_id}</div>
              <div><span className="font-semibold">Status:</span> {statusBadge(selectedJob.status)}</div>
              <div><span className="font-semibold">Created At:</span> {new Date(selectedJob.created_at).toLocaleString()}</div>
              {selectedJob.started_at && <div><span className="font-semibold">Started At:</span> {new Date(selectedJob.started_at).toLocaleString()}</div>}
              {selectedJob.finished_at && <div><span className="font-semibold">Finished At:</span> {new Date(selectedJob.finished_at).toLocaleString()}</div>}
              {selectedJob.note && <div><span className="font-semibold">Note:</span> {selectedJob.note}</div>}
              <div><span className="font-semibold">Files:</span> <ul className="list-disc ml-6">{selectedJob.files.map(f => <li key={f}>{f}</li>)}</ul></div>
              {selectedJob.result && <div className="bg-green-50 border border-green-200 rounded p-2 mt-2"><span className="font-semibold">Result:</span> <pre className="text-xs whitespace-pre-wrap">{JSON.stringify(selectedJob.result, null, 2)}</pre></div>}
              {selectedJob.error && <div className="bg-red-50 border border-red-200 rounded p-2 mt-2"><span className="font-semibold">Error:</span> <pre className="text-xs whitespace-pre-wrap">{selectedJob.error}</pre></div>}
            </div>
          </div>
        </div>
      )}

      {/* Review Files Modal */}
      {reviewJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-40">
          <div className="bg-white rounded-xl shadow-xl w-[calc(100vw-32px)] h-[calc(100vh-32px)] max-w-[calc(100vw-32px)] max-h-[calc(100vh-32px)] p-6 relative flex flex-col">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-xl font-bold">Review Files - {reviewJob.type.toUpperCase()} Job</h3>
              <button className="text-gray-400 hover:text-gray-600 text-2xl" onClick={() => {setReviewJob(null); setFileContent(null);}}>&times;</button>
            </div>
            
            <div className="flex-1 overflow-auto">
              {loadingFile ? (
                <div className="flex items-center justify-center h-full">
                  <div className="text-gray-500">Loading files...</div>
                </div>
              ) : fileContent ? (
                <div className="space-y-4">
                  {fileContent.type === 'document' && (
                    <div>
                      <h4 className="text-lg font-semibold mb-3">Document Files</h4>
                      <div className="bg-gray-50 rounded-lg p-4">
                        <ul className="space-y-2">
                          {fileContent.files.map((file, index) => (
                            <li key={index} className="flex items-center justify-between p-2 bg-white rounded border">
                              <div>
                                <span className="font-medium">{file.name}</span>
                                <span className="text-sm text-gray-500 ml-2">({(file.size / 1024).toFixed(1)} KB)</span>
                              </div>
                              <span className="text-xs text-gray-400">{file.path}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}
                  
                  {fileContent.type === 'extf' && (
                    <div>
                      <h4 className="text-lg font-semibold mb-3">EXTF File Content</h4>
                      <div className="bg-gray-50 rounded-lg p-4">
                        <div className="mb-2 flex justify-between items-center">
                          <span className="font-medium">File: {fileContent.filename}</span>
                          <span className="text-sm text-gray-500">({(fileContent.size / 1024).toFixed(1)} KB)</span>
                        </div>
                        {fileContent.fileType === 'binary' ? (
                          <div className="bg-yellow-50 border border-yellow-200 rounded p-4">
                            <div className="flex items-center">
                              <ExclamationTriangleIcon className="h-5 w-5 text-yellow-400 mr-2" />
                              <span className="text-yellow-800">{fileContent.content}</span>
                            </div>
                          </div>
                        ) : (
                          // Render as table if CSV, else as text
                          fileContent.filename.endsWith('.csv') || fileContent.filename.endsWith('.extf') ? (
                            (() => {
                              const tableData = parseCsvToTable(fileContent.content);
                              if (!tableData || tableData.length === 0) return <div>No data found in file.</div>;
                              return (
                                <div className="overflow-auto max-h-[60vh] border rounded bg-white">
                                  <table className="min-w-full text-xs">
                                    <thead className="bg-gray-100 sticky top-0">
                                      <tr>
                                        {tableData[0].map((cell, idx) => (
                                          <th key={idx} className="px-2 py-1 border-b font-semibold text-gray-700 text-left whitespace-nowrap">{cell}</th>
                                        ))}
                                      </tr>
                                    </thead>
                                    <tbody>
                                      {tableData.slice(1).map((row, rIdx) => (
                                        <tr key={rIdx} className={rIdx % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                                          {row.map((cell, cIdx) => (
                                            <td key={cIdx} className="px-2 py-1 border-b whitespace-nowrap">{cell}</td>
                                          ))}
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              );
                            })()
                          ) : (
                            <div className="bg-white rounded border p-4 font-mono text-sm whitespace-pre-wrap max-h-96 overflow-auto">
                              {fileContent.content}
                            </div>
                          )
                        )}
                      </div>
                    </div>
                  )}
                  
                  {fileContent.type === 'zip-buchungen' && (
                    <div>
                      <h4 className="text-lg font-semibold mb-3">EXTF Buchungen &amp; Document Match</h4>
                      <div className="overflow-auto max-h-[60vh] border rounded bg-white">
                        <table className="min-w-full text-xs">
                          <thead className="bg-gray-100 sticky top-0">
                            <tr>
                              <th className="px-2 py-1 border-b font-semibold text-gray-700 text-left whitespace-nowrap">Match</th>
                              {fileContent.fieldnames.map((col, idx) => (
                                <th key={idx} className={"px-2 py-1 border-b font-semibold text-gray-700 text-left whitespace-nowrap " + (col === fileContent.guid_column ? 'bg-green-50' : '')}>{col}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {fileContent.buchungen.map((b, rIdx) => (
                              <tr key={rIdx} className={rIdx % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                                <td className="px-2 py-1 border-b">
                                  {b.has_document ? (
                                    <span className="inline-block px-2 py-0.5 rounded bg-green-100 text-green-800 text-xs font-semibold">Found</span>
                                  ) : (
                                    <span className="inline-block px-2 py-0.5 rounded bg-red-100 text-red-800 text-xs font-semibold">Missing</span>
                                  )}
                                </td>
                                {fileContent.fieldnames.map((col, cIdx) => (
                                  <td key={cIdx} className={"px-2 py-1 border-b whitespace-nowrap " + (col === fileContent.guid_column ? 'bg-green-50 font-bold' : '')}>{b.row[col]}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                  
                  {fileContent.type === 'zip' && (
                    <div>
                      <h4 className="text-lg font-semibold mb-3">ZIP File</h4>
                      <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                        <div className="flex items-center">
                          <ExclamationTriangleIcon className="h-5 w-5 text-yellow-400 mr-2" />
                          <span className="text-yellow-800">{fileContent.message}</span>
                        </div>
                      </div>
                    </div>
                  )}
                  
                  {fileContent.type === 'error' && (
                    <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                      <div className="flex items-center">
                        <ExclamationTriangleIcon className="h-5 w-5 text-red-400 mr-2" />
                        <span className="text-red-800">{fileContent.message}</span>
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-gray-500 text-center">No files found for this job.</div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// --- Dashboard Page ---
function DashboardPage() {
  const [selectedClient, setSelectedClient] = useState(null);
  const [environment, setEnvironment] = useState('sandbox');
  const [docType, setDocType] = useState('document');
  const [tab, setTab] = useState('upload');
  const accessToken = getToken();
  const navigate = useNavigate();

  const handleLogout = () => {
    removeToken();
    setSelectedClient(null);
    navigate('/login', { replace: true });
  };

  // Define upload config for each type
  const uploadConfigs = {
    document: {
      accept: {
        'image/*': ['.jpeg', '.jpg', '.png', '.gif', '.bmp'],
        'application/pdf': ['.pdf'],
        'application/msword': ['.doc'],
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx']
      },
      supportedFormatsText: 'Supported formats: PDF, DOC, DOCX, JPG, PNG, GIF, BMP (Max 20MB)',
      uploadUrl: `${API_BASE_URL}/upload-document`,
      uploadType: 'document',
    },
    extf: {
      accept: {
        'text/csv': ['.csv'],
        'application/vnd.ms-excel': ['.extf']
      },
      supportedFormatsText: 'Supported formats: EXTF, CSV (Max 20MB)',
      uploadUrl: `${API_BASE_URL}/upload-extf`,
      uploadType: 'extf',
    },
    zip: {
      accept: {
        'application/zip': ['.zip']
      },
      supportedFormatsText: 'Supported formats: ZIP (Max 20MB)',
      uploadUrl: `${API_BASE_URL}/upload-zip`,
      uploadType: 'zip',
    },
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            <div className="flex items-center">
              <div className="bg-blue-600 p-2 rounded-lg mr-3">
                <DocumentTextIcon className="h-6 w-6 text-white" />
              </div>
              <h1 className="text-xl font-semibold text-gray-900">DATEV Dashboard</h1>
            </div>
            <button
              onClick={handleLogout}
              className="flex items-center px-4 py-2 border border-gray-300 rounded-lg shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors duration-200"
            >
              <ArrowRightOnRectangleIcon className="h-4 w-4 mr-2" />
              Logout
            </button>
          </div>
        </div>
      </header>
      <main className="max-w-4xl mx-auto py-8 px-4 sm:px-6 lg:px-8">
        <div className="mb-8 flex gap-4">
          <button
            className={classNames(
              'px-4 py-2 rounded-lg font-medium',
              tab === 'upload' ? 'bg-blue-600 text-white' : 'bg-white text-blue-600 border border-blue-600',
              'transition-colors duration-200 shadow-sm'
            )}
            onClick={() => setTab('upload')}
          >
            Upload
          </button>
          <button
            className={classNames(
              'px-4 py-2 rounded-lg font-medium',
              tab === 'jobs' ? 'bg-blue-600 text-white' : 'bg-white text-blue-600 border border-blue-600',
              'transition-colors duration-200 shadow-sm'
            )}
            onClick={() => setTab('jobs')}
          >
            Jobs
          </button>
        </div>
        {tab === 'upload' ? (
          <div className="bg-white shadow-lg rounded-xl p-8">
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Upload Mode
              </label>
              <select
                value={docType}
                onChange={e => setDocType(e.target.value)}
                className="block w-full border border-gray-300 rounded-lg px-3 py-2 shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="document">Upload Document</option>
                <option value="extf">Upload EXTF</option>
                <option value="zip">Upload ZIP</option>
              </select>
            </div>
            {!selectedClient ? (
              <div>
                <h3 className="text-lg font-medium text-gray-900 mb-4">Select a client to begin</h3>
                <ClientSelection onClientSelect={setSelectedClient} accessToken={accessToken} environment={environment} />
              </div>
            ) : (
              <>
                <UnifiedUpload
                  selectedClient={selectedClient}
                  environment={environment}
                  accessToken={accessToken}
                  uploadType={uploadConfigs[docType].uploadType}
                  accept={uploadConfigs[docType].accept}
                  supportedFormatsText={uploadConfigs[docType].supportedFormatsText}
                  uploadUrl={uploadConfigs[docType].uploadUrl}
                />
                <button
                  className="mt-4 text-blue-600 hover:text-blue-800 text-sm"
                  onClick={() => setSelectedClient(null)}
                >
                  ← Change client
                </button>
              </>
            )}
          </div>
        ) : (
          <JobsOverview />
        )}
      </main>
    </div>
  );
}

// --- CSV Buchungsstapel Upload Component ---
const CsvUpload = ({ accessToken }) => {
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);

  const handleCsvUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    setUploading(true);
    setUploadStatus(null);
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('access_token', accessToken);
      await axios.post('http://localhost:8000/upload-csv', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadStatus({ type: 'success', message: 'CSV uploaded and sent to DATEV successfully!' });
    } catch (err) {
      setUploadStatus({ type: 'error', message: err.response?.data?.detail || 'CSV upload failed' });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-4 bg-blue-50 border border-blue-200 rounded-lg p-6 mt-8">
      <h3 className="text-lg font-medium text-blue-900 mb-2">Upload CSV Buchungsstapel</h3>
      <input
        type="file"
        accept=".csv,text/csv,application/vnd.ms-excel"
        onChange={handleCsvUpload}
        disabled={uploading}
        className="block w-full text-sm text-gray-700 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-blue-100 file:text-blue-700 hover:file:bg-blue-200"
      />
      {uploadStatus && (
        <div className={`rounded-lg p-4 ${
          uploadStatus.type === 'success' ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'
        }`}>
          <div className="flex">
            {uploadStatus.type === 'success' ? (
              <CheckCircleIcon className="h-5 w-5 text-green-400" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-400" />
            )}
            <div className="ml-3">
              <p className={`text-sm font-medium ${
                uploadStatus.type === 'success' ? 'text-green-800' : 'text-red-800'
              }`}>
                {uploadStatus.message}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// Client Selection Component
const ClientSelection = ({ onClientSelect, accessToken, environment }) => {
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!accessToken) return;
    setLoading(true);
    // Use the new /clients-sandbox endpoint
    axios.get(`${API_BASE_URL}/clients-sandbox?access_token=${accessToken}`)
      .then(res => {
        setClients(res.data || []);
        setError('');
      })
      .catch(err => {
        setError(err.response?.data?.detail || 'Failed to fetch clients');
      })
      .finally(() => setLoading(false));
  }, [accessToken]);

  if (loading) return <div className="text-gray-500">Loading clients...</div>;
  if (error) return <div className="text-red-500">{error}</div>;

  return (
    <div className="space-y-2">
      {clients.map(client => (
        <button
          key={client.id}
          onClick={() => onClientSelect(client)}
          className="w-full text-left p-4 border border-gray-200 rounded-lg hover:bg-blue-50 hover:border-blue-300 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors duration-200"
        >
          <div className="font-medium text-gray-900">{client.name}</div>
          <div className="text-sm text-gray-500">
            Advisor: {client.consultant_number} | Client: {client.client_number}
          </div>
        </button>
      ))}
    </div>
  );
};

// --- Main App with Routing ---
function App() {
  return (
    <Router>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/dashboard"
          element={
            <PrivateRoute>
              <DashboardPage />
            </PrivateRoute>
          }
        />
        <Route
          path="*"
          element={<Navigate to={getToken() ? '/dashboard' : '/login'} replace />}
        />
      </Routes>
    </Router>
  );
}

export default App; 