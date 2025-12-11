'use client'

import { CheckCircle2, XCircle, AlertCircle, TrendingUp } from 'lucide-react';

export default function EvaluationResults({ evaluation }) {
  if (!evaluation || evaluation.status !== 'completed') {
    return null;
  }

  const getScoreColor = (score) => {
    if (score >= 80) return 'text-green-600 dark:text-green-400';
    if (score >= 60) return 'text-yellow-600 dark:text-yellow-400';
    return 'text-red-600 dark:text-red-400';
  };

  const getScoreBgColor = (score) => {
    if (score >= 80) return 'bg-green-100 dark:bg-green-900/20';
    if (score >= 60) return 'bg-yellow-100 dark:bg-yellow-900/20';
    return 'bg-red-100 dark:bg-red-900/20';
  };

  return (
    <div className="space-y-6">
      {/* Overall Score */}
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">
            Overall Score
          </h2>
          <div className={`flex items-center gap-2 px-4 py-2 rounded-lg ${getScoreBgColor(evaluation.overall_score || 0)}`}>
            <TrendingUp className={`h-6 w-6 ${getScoreColor(evaluation.overall_score || 0)}`} />
            <span className={`text-2xl font-bold ${getScoreColor(evaluation.overall_score || 0)}`}>
              {evaluation.overall_score?.toFixed(1) || 'N/A'}
            </span>
            <span className="text-gray-600 dark:text-gray-400">/ 100</span>
          </div>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
          A weighted average of all criterion scores, indicating how well Document B (service offerings) meets the requirements from Document A.
        </p>
      </div>

      {/* Service Needs */}
      {evaluation.service_needs && evaluation.service_needs.length > 0 && (
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
          <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-4">
            Service Needs (Extracted from Document A)
          </h3>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
            The following requirements and needs were identified in Document A:
          </p>
          <div className="max-h-96 overflow-y-auto pr-2 space-y-2">
            {(() => {
              // Handle case where service_needs might be stored incorrectly
              let needsList = evaluation.service_needs;
              
              // If it's a string, try to parse it as JSON
              if (typeof needsList === 'string') {
                try {
                  needsList = JSON.parse(needsList);
                } catch (e) {
                  // If parsing fails, treat as single string
                  needsList = [needsList];
                }
              }
              
              // Ensure it's an array
              if (!Array.isArray(needsList)) {
                needsList = [needsList];
              }
              
              // Handle case where first element is a string containing a JSON array
              // e.g., ["[ \"need1\", \"need2\" ]"] -> ["need1", "need2"]
              if (needsList.length > 0 && typeof needsList[0] === 'string') {
                const firstItem = needsList[0].trim();
                // Check if it looks like a JSON array (starts with [ and ends with ])
                if (firstItem.startsWith('[') && firstItem.endsWith(']')) {
                  try {
                    const parsed = JSON.parse(firstItem);
                    if (Array.isArray(parsed)) {
                      needsList = parsed;
                    }
                  } catch (e) {
                    // If parsing fails, try to extract strings manually
                    // Extract all quoted strings from the array representation
                    const stringMatches = firstItem.match(/"([^"\\]*(\\.[^"\\]*)*)"/g);
                    if (stringMatches && stringMatches.length > 0) {
                      needsList = stringMatches.map(s => 
                        s.replace(/^"|"$/g, '')
                         .replace(/\\n/g, ' ')
                         .replace(/\\"/g, '"')
                         .trim()
                      );
                    }
                  }
                }
              }
              
              // Handle nested arrays (if first element is an array)
              if (Array.isArray(needsList) && needsList.length > 0 && Array.isArray(needsList[0])) {
                needsList = needsList[0];
              }
              
              // Filter out empty strings and ensure all items are strings
              needsList = needsList
                .map(need => {
                  if (typeof need === 'string') {
                    return need.trim();
                  }
                  return String(need).trim();
                })
                .filter(need => need.length > 0);
              
              return (
                <>
                  <div className="text-xs text-gray-500 dark:text-gray-400 mb-2 font-medium">
                    {needsList.length} service need{needsList.length !== 1 ? 's' : ''} identified
                  </div>
                  {needsList.map((need, index) => (
                    <div
                      key={index}
                      className="flex items-start gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
                    >
                      <span className="text-blue-500 dark:text-blue-400 font-bold mt-0.5 flex-shrink-0">•</span>
                      <span className="text-sm text-gray-700 dark:text-gray-300 flex-1">{need}</span>
                    </div>
                  ))}
                </>
              );
            })()}
          </div>
        </div>
      )}

      {/* Detailed Criterion Results */}
      {evaluation.results && evaluation.results.length > 0 && (
        <div className="space-y-4">
          <div className="border-t border-gray-200 dark:border-gray-700 pt-6">
            <h3 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
              Detailed Criterion Analysis
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-4">
              Detailed evaluation of how Document B performs against each specific requirement criterion from Document A. Each criterion is scored independently (0-100) with detailed explanations, matches, mismatches, and gaps.
            </p>
          </div>
          {evaluation.results.map((result) => (
            <div
              key={result.id}
              className="bg-white dark:bg-gray-800 rounded-lg shadow p-6"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1">
                  <h4 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">
                    {result.criterion_name}
                  </h4>
                  {result.criterion_description && (
                    <p className="text-sm text-gray-600 dark:text-gray-400">
                      {result.criterion_description}
                    </p>
                  )}
                </div>
                <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg ${getScoreBgColor(result.score)}`}>
                  <span className={`text-xl font-bold ${getScoreColor(result.score)}`}>
                    {result.score.toFixed(1)}
                  </span>
                  <span className="text-gray-600 dark:text-gray-400">/ 100</span>
                </div>
              </div>

              {/* Explanation */}
              {result.explanation && (
                <div className="mb-4 p-4 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
                  <p className="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap">
                    {result.explanation}
                  </p>
                </div>
              )}

              {/* Highlights */}
              {result.highlights && (
                <div className="space-y-3">
                  {/* Matches */}
                  {result.highlights.matches && result.highlights.matches.length > 0 && (
                    <div className="border-l-4 border-green-500 dark:border-green-400 pl-4">
                      <div className="flex items-center gap-2 mb-2">
                        <CheckCircle2 className="h-4 w-4 text-green-500 dark:text-green-400" />
                        <h5 className="text-sm font-semibold text-gray-900 dark:text-white">
                          Matches
                        </h5>
                      </div>
                      <div className="mb-3 p-2 bg-green-50 dark:bg-green-900/10 rounded">
                        <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
                          <span className="font-semibold">What this means:</span> Areas where Document B successfully meets the requirements from Document A.
                        </p>
                      </div>
                      <ul className="space-y-1">
                        {result.highlights.matches.map((match, index) => (
                          <li key={index} className="text-sm text-gray-700 dark:text-gray-300">
                            • {match}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Mismatches */}
                  {result.highlights.mismatches && result.highlights.mismatches.length > 0 && (
                    <div className="border-l-4 border-red-500 dark:border-red-400 pl-4">
                      <div className="flex items-center gap-2 mb-2">
                        <XCircle className="h-4 w-4 text-red-500 dark:text-red-400" />
                        <h5 className="text-sm font-semibold text-gray-900 dark:text-white">
                          Mismatches
                        </h5>
                      </div>
                      <div className="mb-3 p-2 bg-red-50 dark:bg-red-900/10 rounded">
                        <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
                          <span className="font-semibold">What this means:</span> Areas where Document B contradicts or doesn't align with the requirements from Document A.
                        </p>
                      </div>
                      <ul className="space-y-1">
                        {result.highlights.mismatches.map((mismatch, index) => (
                          <li key={index} className="text-sm text-gray-700 dark:text-gray-300">
                            • {mismatch}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Gaps */}
                  {result.highlights.gaps && result.highlights.gaps.length > 0 && (
                    <div className="border-l-4 border-yellow-500 dark:border-yellow-400 pl-4">
                      <div className="flex items-center gap-2 mb-2">
                        <AlertCircle className="h-4 w-4 text-yellow-500 dark:text-yellow-400" />
                        <h5 className="text-sm font-semibold text-gray-900 dark:text-white">
                          Gaps
                        </h5>
                      </div>
                      <div className="mb-3 p-2 bg-yellow-50 dark:bg-yellow-900/10 rounded">
                        <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
                          <span className="font-semibold">What this means:</span> Required elements from Document A that are missing or not addressed in Document B.
                        </p>
                      </div>
                      <ul className="space-y-1">
                        {result.highlights.gaps.map((gap, index) => (
                          <li key={index} className="text-sm text-gray-700 dark:text-gray-300">
                            • {gap}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

