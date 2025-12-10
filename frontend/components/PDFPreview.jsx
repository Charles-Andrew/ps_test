'use client'

import { useState, useMemo } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import { ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';

// Set up PDF.js worker
// Use unpkg CDN with https protocol for reliable worker loading
pdfjs.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

export default function PDFPreview({ fileUrl, onPageSelect, selectedPage = 0 }) {
  const [numPages, setNumPages] = useState(null);
  const [pageNumber, setPageNumber] = useState(selectedPage + 1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Memoize PDF.js options to prevent unnecessary re-renders
  const pdfOptions = useMemo(() => ({
    cMapUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/cmaps/`,
    cMapPacked: true,
    standardFontDataUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/standard_fonts/`,
    httpHeaders: {},
    withCredentials: false,
  }), []);

  function onDocumentLoadSuccess({ numPages }) {
    setNumPages(numPages);
    setLoading(false);
    setError(null);
  }

  function onDocumentLoadError(error) {
    console.error('PDF load error:', error);
    // Provide more helpful error messages
    let errorMessage = error.message || 'Unknown error';
    if (errorMessage.includes('Invalid Root reference')) {
      errorMessage = 'The PDF file appears to be corrupted or invalid. Please try uploading a different PDF file.';
    } else if (errorMessage.includes('Failed to fetch')) {
      errorMessage = 'Failed to load PDF. Please check your connection and try again.';
    }
    setError(errorMessage);
    setLoading(false);
  }

  const goToPrevPage = () => {
    if (pageNumber > 1) {
      const newPage = pageNumber - 1;
      setPageNumber(newPage);
      onPageSelect?.(newPage - 1);
    }
  };

  const goToNextPage = () => {
    if (pageNumber < numPages) {
      const newPage = pageNumber + 1;
      setPageNumber(newPage);
      onPageSelect?.(newPage - 1);
    }
  };

  if (error) {
    return (
      <div className="border rounded-lg p-8 text-center text-red-600 dark:text-red-400">
        <p>Error loading PDF: {error}</p>
      </div>
    );
  }

  return (
    <div className="border rounded-lg p-4 bg-white dark:bg-gray-800">
      <div className="flex items-center justify-between mb-4">
        <button
          onClick={goToPrevPage}
          disabled={pageNumber <= 1}
          className="flex items-center gap-2 px-4 py-2 bg-gray-100 dark:bg-gray-700 rounded hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <ChevronLeft className="h-4 w-4" />
          Previous
        </button>
        <p className="text-sm text-gray-600 dark:text-gray-300">
          Page {pageNumber} of {numPages || '...'}
        </p>
        <button
          onClick={goToNextPage}
          disabled={pageNumber >= numPages}
          className="flex items-center gap-2 px-4 py-2 bg-gray-100 dark:bg-gray-700 rounded hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Next
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>

      <div className="flex justify-center">
        {loading && (
          <div className="flex items-center gap-2 p-8">
            <Loader2 className="h-6 w-6 animate-spin" />
            <span>Loading PDF...</span>
          </div>
        )}
        <Document
          file={fileUrl}
          onLoadSuccess={onDocumentLoadSuccess}
          onLoadError={onDocumentLoadError}
          loading={null}
          options={pdfOptions}
        >
          <Page
            pageNumber={pageNumber}
            renderTextLayer={true}
            renderAnnotationLayer={true}
            className="max-w-full"
          />
        </Document>
      </div>
    </div>
  );
}

