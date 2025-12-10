// src/components/PageSelector.jsx

import { useState } from 'react';
import { FileText } from 'lucide-react';

export default function PageSelector({ totalPages, selectedPage, onPageSelect }) {
  const [page, setPage] = useState(selectedPage || 0);

  const handlePageChange = (newPage) => {
    if (newPage >= 0 && newPage < totalPages) {
      setPage(newPage);
      onPageSelect?.(newPage);
    }
  };

  return (
    <div className="border rounded-lg p-4 bg-white dark:bg-gray-800">
      <div className="flex items-center gap-2 mb-4">
        <FileText className="h-5 w-5 text-gray-600 dark:text-gray-300" />
        <h3 className="font-semibold text-gray-800 dark:text-gray-200">
          Select Page to Process
        </h3>
      </div>
      
      <div className="flex items-center gap-4">
        <label className="text-sm text-gray-600 dark:text-gray-300">
          Page:
        </label>
        <input
          type="number"
          min="0"
          max={totalPages - 1}
          value={page}
          onChange={(e) => handlePageChange(parseInt(e.target.value) || 0)}
          className="w-20 px-3 py-2 border rounded dark:bg-gray-700 dark:border-gray-600 dark:text-white"
        />
        <span className="text-sm text-gray-500 dark:text-gray-400">
          of {totalPages} (0-indexed)
        </span>
      </div>

      <div className="mt-4 flex gap-2">
        <button
          onClick={() => handlePageChange(0)}
          className="px-4 py-2 text-sm bg-blue-500 text-white rounded hover:bg-blue-600"
        >
          First Page
        </button>
        <button
          onClick={() => handlePageChange(totalPages - 1)}
          className="px-4 py-2 text-sm bg-blue-500 text-white rounded hover:bg-blue-600"
        >
          Last Page
        </button>
      </div>
    </div>
  );
}

