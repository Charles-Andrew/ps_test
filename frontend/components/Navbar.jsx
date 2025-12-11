'use client'

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { FileText } from 'lucide-react';

export default function Navbar() {
  const pathname = usePathname();

  return (
    <nav className="bg-white dark:bg-gray-800 shadow-md">
      <div className="container mx-auto px-4">
        <div className="flex items-center justify-between h-16">
          <Link href="/" className="flex items-center gap-2">
            <FileText className="h-6 w-6 text-blue-600 dark:text-blue-400" />
            <span className="text-xl font-bold text-gray-900 dark:text-white">
              AI Document Services
            </span>
          </Link>
          
          <div className="flex items-center gap-4">
            <Link
              href="/pdf-form-filler"
              className={`px-4 py-2 rounded transition-colors ${
                pathname === '/pdf-form-filler'
                  ? 'bg-blue-500 text-white'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700'
              }`}
            >
              PDF Form Filler
            </Link>
            <Link
              href="/rag"
              className={`px-4 py-2 rounded transition-colors ${
                pathname === '/rag' || pathname?.startsWith('/rag/')
                  ? 'bg-blue-500 text-white'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700'
              }`}
            >
              RAG Assistant
            </Link>
            <Link
              href="/document-evaluator"
              className={`px-4 py-2 rounded transition-colors ${
                pathname === '/document-evaluator' || pathname?.startsWith('/document-evaluator/')
                  ? 'bg-blue-500 text-white'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700'
              }`}
            >
              Document Evaluator
            </Link>
          </div>
        </div>
      </div>
    </nav>
  );
}

