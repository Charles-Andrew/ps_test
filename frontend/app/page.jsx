'use client'

import Link from 'next/link';
import { FileText, Sparkles, MessageSquare } from 'lucide-react';

export default function Home() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-white to-gray-50 dark:from-gray-900 dark:via-gray-800 dark:to-gray-900">
      <div className="container mx-auto px-4 py-20 md:py-28">
        {/* Hero Section */}
        <div className="text-center mb-20 md:mb-24">
          <div className="flex justify-center mb-8">
            <div className="relative">
              <div className="absolute inset-0 bg-blue-500/20 blur-2xl rounded-full"></div>
              <div className="relative p-5 bg-gradient-to-br from-blue-500 to-blue-600 dark:from-blue-600 dark:to-blue-700 rounded-2xl shadow-lg shadow-blue-500/25">
                <FileText className="h-20 w-20 text-white" />
              </div>
            </div>
          </div>
          <h1 className="text-4xl md:text-6xl font-extrabold text-gray-900 dark:text-white mb-6 leading-tight">
            Welcome to{' '}
            <span className="bg-gradient-to-r from-blue-600 to-purple-600 dark:from-blue-400 dark:to-purple-400 bg-clip-text text-transparent">
              AI Document Services
            </span>
          </h1>
          <p className="text-lg md:text-xl text-gray-600 dark:text-gray-300 max-w-3xl mx-auto mb-10 leading-relaxed">
            Transform your document workflow with intelligent AI-powered tools. 
            Upload, process, and manage your documents effortlessly.
          </p>
          <div className="flex flex-wrap gap-4 justify-center">
            <Link
              href="/pdf-form-filler"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-600 hover:to-blue-700 text-white rounded-xl shadow-lg shadow-blue-500/30 hover:shadow-xl hover:shadow-blue-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              <Sparkles className="h-5 w-5" />
              PDF Form Filler
            </Link>
            <Link
              href="/rag"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-green-500 to-green-600 hover:from-green-600 hover:to-green-700 text-white rounded-xl shadow-lg shadow-green-500/30 hover:shadow-xl hover:shadow-green-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              <MessageSquare className="h-5 w-5" />
              RAG Assistant
            </Link>
            <Link
              href="/document-evaluator"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-purple-500 to-purple-600 hover:from-purple-600 hover:to-purple-700 text-white rounded-xl shadow-lg shadow-purple-500/30 hover:shadow-xl hover:shadow-purple-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              <FileText className="h-5 w-5" />
              Document Evaluator
            </Link>
          </div>
        </div>

        {/* Features Section */}
        <div className="mb-20">
          <h2 className="text-3xl md:text-4xl font-bold text-center text-gray-900 dark:text-white mb-12">
            Our Features
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 md:gap-8 max-w-6xl mx-auto">
            {/* PDF Form Filler Feature */}
            <Link
              href="/pdf-form-filler"
              className="group bg-white dark:bg-gray-800 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 p-8 border border-gray-100 dark:border-gray-700 hover:border-blue-200 dark:hover:border-blue-800 transform hover:-translate-y-1 cursor-pointer"
            >
              <div className="flex items-center justify-center w-14 h-14 bg-gradient-to-br from-blue-100 to-blue-200 dark:from-blue-900/40 dark:to-blue-800/40 rounded-xl mb-5 group-hover:scale-110 transition-transform duration-300">
                <Sparkles className="h-7 w-7 text-blue-600 dark:text-blue-400" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-3">
                PDF Form Filler
              </h3>
              <p className="text-gray-600 dark:text-gray-400 leading-relaxed mb-4">
                Automatically analyze and fill PDF forms with intelligent AI-powered data extraction. Upload your forms and let AI do the work.
              </p>
              <div className="text-blue-600 dark:text-blue-400 font-semibold group-hover:translate-x-2 transition-transform duration-300">
                Try it now →
              </div>
            </Link>

            {/* RAG Assistant Feature */}
            <Link
              href="/rag"
              className="group bg-white dark:bg-gray-800 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 p-8 border border-gray-100 dark:border-gray-700 hover:border-green-200 dark:hover:border-green-800 transform hover:-translate-y-1 cursor-pointer"
            >
              <div className="flex items-center justify-center w-14 h-14 bg-gradient-to-br from-green-100 to-green-200 dark:from-green-900/40 dark:to-green-800/40 rounded-xl mb-5 group-hover:scale-110 transition-transform duration-300">
                <MessageSquare className="h-7 w-7 text-green-600 dark:text-green-400" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-3">
                RAG Assistant
              </h3>
              <p className="text-gray-600 dark:text-gray-400 leading-relaxed mb-4">
                Upload documents to knowledge bases and chat with them using AI. Get instant answers from your document collection.
              </p>
              <div className="text-green-600 dark:text-green-400 font-semibold group-hover:translate-x-2 transition-transform duration-300">
                Try it now →
              </div>
            </Link>

            {/* Document Evaluator Feature */}
            <Link
              href="/document-evaluator"
              className="group bg-white dark:bg-gray-800 rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 p-8 border border-gray-100 dark:border-gray-700 hover:border-purple-200 dark:hover:border-purple-800 transform hover:-translate-y-1 cursor-pointer"
            >
              <div className="flex items-center justify-center w-14 h-14 bg-gradient-to-br from-purple-100 to-purple-200 dark:from-purple-900/40 dark:to-purple-800/40 rounded-xl mb-5 group-hover:scale-110 transition-transform duration-300">
                <FileText className="h-7 w-7 text-purple-600 dark:text-purple-400" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-3">
                Document Evaluator
              </h3>
              <p className="text-gray-600 dark:text-gray-400 leading-relaxed mb-4">
                Evaluate documents against specific criteria using advanced AI analysis. Get detailed assessments and insights.
              </p>
              <div className="text-purple-600 dark:text-purple-400 font-semibold group-hover:translate-x-2 transition-transform duration-300">
                Try it now →
              </div>
            </Link>
          </div>
        </div>

        {/* CTA Section */}
        <div className="mt-20 text-center bg-gradient-to-r from-blue-50 to-purple-50 dark:from-gray-800 dark:to-gray-800 rounded-3xl p-12 md:p-16 border border-gray-200 dark:border-gray-700">
          <h2 className="text-3xl md:text-4xl font-bold text-gray-900 dark:text-white mb-4">
            Ready to Get Started?
          </h2>
          <p className="text-lg md:text-xl text-gray-600 dark:text-gray-300 mb-8">
            Start processing your documents with AI today.
          </p>
          <div className="flex flex-wrap gap-4 justify-center">
            <Link
              href="/pdf-form-filler"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-blue-500 to-blue-600 hover:from-blue-600 hover:to-blue-700 text-white rounded-xl shadow-lg shadow-blue-500/30 hover:shadow-xl hover:shadow-blue-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              Try PDF Form Filler
              <Sparkles className="h-5 w-5" />
            </Link>
            <Link
              href="/rag"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-green-500 to-green-600 hover:from-green-600 hover:to-green-700 text-white rounded-xl shadow-lg shadow-green-500/30 hover:shadow-xl hover:shadow-green-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              Try RAG Assistant
              <MessageSquare className="h-5 w-5" />
            </Link>
            <Link
              href="/document-evaluator"
              className="inline-flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-purple-500 to-purple-600 hover:from-purple-600 hover:to-purple-700 text-white rounded-xl shadow-lg shadow-purple-500/30 hover:shadow-xl hover:shadow-purple-500/40 transition-all duration-300 text-lg font-semibold transform hover:scale-105"
            >
              Try Document Evaluator
              <FileText className="h-5 w-5" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

