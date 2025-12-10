// src/components/PageSelector.jsx

import { useState, useEffect } from 'react';
import { FileText } from 'lucide-react';

export default function PageSelector({ totalPages, selectedPage, onPageSelect }) {
  const [pageInput, setPageInput] = useState(
    typeof selectedPage === 'string' ? selectedPage : selectedPage?.toString() || '1'
  );

  useEffect(() => {
    // Update input when selectedPage changes externally
    if (typeof selectedPage === 'string') {
      setPageInput(selectedPage);
    } else if (selectedPage !== undefined) {
      setPageInput(selectedPage.toString());
    }
  }, [selectedPage]);

  const handlePageInputChange = (value) => {
    setPageInput(value);
    // Parse and validate pages (1-indexed: 1 to totalPages)
    const pages = value
      .split(',')
      .map(p => p.trim())
      .filter(p => p !== '')
      .map(p => parseInt(p))
      .filter(p => !isNaN(p) && p >= 1 && p <= totalPages);
    
    // Pass the input string to parent, but also validate
    onPageSelect?.(value);
  };

  return (
    <div className="border rounded-lg p-4 bg-white dark:bg-gray-800">
      <div className="flex items-center gap-2 mb-4">
        <FileText className="h-5 w-5 text-gray-600 dark:text-gray-300" />
        <h3 className="font-semibold text-gray-800 dark:text-gray-200">
          Select Page(s) to Process
        </h3>
      </div>
      
      <div className="flex items-center gap-4">
        <label className="text-sm text-gray-600 dark:text-gray-300">
          Page(s):
        </label>
        <input
          type="text"
          value={pageInput}
          onChange={(e) => handlePageInputChange(e.target.value)}
          placeholder="e.g., 1 or 1,3,5"
          className="flex-1 px-3 py-2 border rounded dark:bg-gray-700 dark:border-gray-600 dark:text-white"
        />
        <span className="text-sm text-gray-500 dark:text-gray-400">
          of {totalPages} (comma-separated)
        </span>
      </div>
    </div>
  );
}

