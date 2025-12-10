// src/App.jsx

import { useState } from 'react';
import { usePDFProcessor } from './hooks/usePDFProcessor';
import PDFUpload from './components/PDFUpload';
import PDFPreview from './components/PDFPreview';
import PageSelector from './components/PageSelector';
import FieldMapper from './components/FieldMapper';
import { FileText, RefreshCw } from 'lucide-react';

function App() {
  const { document, job, loading, error, uploadDocument, createJob, reset } = usePDFProcessor();
  const [selectedPage, setSelectedPage] = useState(0);
  const [context, setContext] = useState('');

  const handleUploadSuccess = (doc) => {
    console.log('Document uploaded:', doc);
  };

  const handleUploadError = (err) => {
    console.error('Upload error:', err);
  };

  const handlePageSelect = (page) => {
    setSelectedPage(page);
  };

  const handleProcess = async () => {
    if (!document) return;
    try {
      await createJob(document.id, selectedPage, context);
    } catch (err) {
      console.error('Failed to create job:', err);
    }
  };

  const handleReset = () => {
    reset();
    setSelectedPage(0);
    setContext('');
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        <header className="mb-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <FileText className="h-8 w-8 text-blue-600 dark:text-blue-400" />
              <h1 className="text-3xl font-bold text-gray-900 dark:text-white">
                PDF Form Filler
              </h1>
            </div>
            {(document || job) && (
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 rounded hover:bg-gray-300 dark:hover:bg-gray-600"
              >
                <RefreshCw className="h-4 w-4" />
                Reset
              </button>
            )}
          </div>
          <p className="mt-2 text-gray-600 dark:text-gray-400">
            Upload a PDF form and let AI fill it automatically
          </p>
        </header>

        {error && (
          <div className="mb-6 p-4 bg-red-100 dark:bg-red-900/20 border border-red-300 dark:border-red-800 rounded">
            <p className="text-red-700 dark:text-red-400">{error}</p>
          </div>
        )}

        {!document ? (
          <div className="space-y-6">
            <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                Step 1: Upload PDF
              </h2>
              <PDFUpload
                onUploadSuccess={handleUploadSuccess}
                onUploadError={handleUploadError}
              />
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="space-y-6">
              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                  Document: {document.original_filename}
                </h2>
                <PDFPreview
                  fileUrl={`http://localhost:8000${document.file_path}`}
                  onPageSelect={handlePageSelect}
                  selectedPage={selectedPage}
                />
              </div>

              <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                  Step 2: Select Page & Context
                </h2>
                <PageSelector
                  totalPages={document.total_pages}
                  selectedPage={selectedPage}
                  onPageSelect={handlePageSelect}
                />
                <div className="mt-4">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Context (optional):
                  </label>
                  <textarea
                    value={context}
                    onChange={(e) => setContext(e.target.value)}
                    placeholder="Provide any context about what to fill in the form..."
                    className="w-full px-3 py-2 border rounded dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                    rows={3}
                  />
                </div>
                <button
                  onClick={handleProcess}
                  disabled={loading}
                  className="mt-4 w-full px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {loading ? 'Processing...' : 'Process Form'}
                </button>
              </div>
            </div>

            <div className="space-y-6">
              {job && (
                <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                  <h2 className="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">
                    Step 3: Processing Results
                  </h2>
                  <FieldMapper jobId={job.id} />
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
