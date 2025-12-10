// src/components/Navbar.jsx

import { Link, useLocation } from 'react-router-dom';
import { FileText } from 'lucide-react';

function Navbar() {
  const location = useLocation();

  return (
    <nav className="bg-white dark:bg-gray-800 shadow-md">
      <div className="container mx-auto px-4">
        <div className="flex items-center justify-between h-16">
          <Link to="/" className="flex items-center gap-2">
            <FileText className="h-6 w-6 text-blue-600 dark:text-blue-400" />
            <span className="text-xl font-bold text-gray-900 dark:text-white">
              AI Document Services
            </span>
          </Link>
          
          <div className="flex items-center gap-4">
            <Link
              to="/ai-doc-filler"
              className={`px-4 py-2 rounded transition-colors ${
                location.pathname === '/ai-doc-filler'
                  ? 'bg-blue-500 text-white'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700'
              }`}
            >
              AI Doc Filler
            </Link>
          </div>
        </div>
      </div>
    </nav>
  );
}

export default Navbar;

