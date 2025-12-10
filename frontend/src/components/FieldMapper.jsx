// src/components/FieldMapper.jsx

import { useState, useEffect } from 'react';
import { CheckCircle, XCircle, Loader2, Download } from 'lucide-react';
import { jobAPI } from '../services/api';

export default function FieldMapper({ jobId, onDownload }) {
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!jobId) return;

    let interval = null;
    let isPolling = true;

    const fetchJob = async () => {
      // Don't fetch if we've stopped polling
      if (!isPolling) return;

      try {
        const response = await jobAPI.get(jobId);
        const jobData = response.data;
        setJob(jobData);

        // Stop polling if job is completed or failed
        if (jobData.status === 'completed' || jobData.status === 'failed') {
          isPolling = false;
          if (interval) {
            clearInterval(interval);
            interval = null;
          }
        }
      } catch (err) {
        setError(err.message);
        isPolling = false;
        if (interval) {
          clearInterval(interval);
          interval = null;
        }
      } finally {
        setLoading(false);
      }
    };

    // Initial fetch
    fetchJob();

    // Poll every 2 seconds while job is still processing
    interval = setInterval(() => {
      if (isPolling) {
        fetchJob();
      }
    }, 2000);

    return () => {
      isPolling = false;
      if (interval) clearInterval(interval);
    };
  }, [jobId]);

  const handleDownload = async () => {
    try {
      const response = await jobAPI.download(jobId);
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `filled_${job.document.original_filename}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      onDownload?.();
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading && !job) {
    return (
      <div className="border rounded-lg p-8 text-center">
        <Loader2 className="h-8 w-8 animate-spin mx-auto mb-4" />
        <p>Loading job status...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="border rounded-lg p-8 text-center text-red-600 dark:text-red-400">
        <XCircle className="h-8 w-8 mx-auto mb-4" />
        <p>Error: {error}</p>
      </div>
    );
  }

  if (!job) return null;

  return (
    <div className="border rounded-lg p-6 bg-white dark:bg-gray-800">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-800 dark:text-gray-200">
          Processing Status
        </h3>
        {job.status === 'completed' && (
          <CheckCircle className="h-6 w-6 text-green-500" />
        )}
        {job.status === 'failed' && (
          <XCircle className="h-6 w-6 text-red-500" />
        )}
        {(job.status === 'pending' || job.status === 'processing') && (
          <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
        )}
      </div>

      <div className="space-y-4">
        <div>
          <p className="text-sm text-gray-600 dark:text-gray-400">Status:</p>
          <p className="font-medium capitalize">{job.status}</p>
        </div>

        {job.form_fields && Object.keys(job.form_fields).length > 0 && (
          <div>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
              Detected Fields ({Object.keys(job.form_fields).length}):
            </p>
            <div className="flex flex-wrap gap-2">
              {Object.keys(job.form_fields).map((fieldName) => (
                <span
                  key={fieldName}
                  className="px-2 py-1 bg-gray-100 dark:bg-gray-700 rounded text-sm"
                >
                  {fieldName}
                </span>
              ))}
            </div>
          </div>
        )}

        {job.filled_values && Object.keys(job.filled_values).length > 0 && (
          <div>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
              Generated Values:
            </p>
            <div className="bg-gray-50 dark:bg-gray-900 rounded p-3">
              <pre className="text-xs overflow-auto">
                {JSON.stringify(job.filled_values, null, 2)}
              </pre>
            </div>
          </div>
        )}

        {job.error_message && (
          <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded p-3">
            <p className="text-sm text-red-600 dark:text-red-400">
              {job.error_message}
            </p>
          </div>
        )}

        {job.status === 'completed' && (
          <button
            onClick={handleDownload}
            className="flex items-center gap-2 px-4 py-2 bg-green-500 text-white rounded hover:bg-green-600"
          >
            <Download className="h-4 w-4" />
            Download Filled PDF
          </button>
        )}
      </div>
    </div>
  );
}

