import React from 'react';
import { AlertCircle, X } from 'lucide-react';

export function ErrorAlert({ message, error, onDismiss, className = '' }) {
  const displayMessage =
    message || error?.message || (typeof error === 'string' ? error : 'An error occurred');

  if (!displayMessage) return null;

  return (
    <div
      role="alert"
      className={`rounded-lg bg-rose-50 border border-rose-200 p-4 text-sm text-rose-800 flex items-start gap-3 ${className}`}
    >
      <AlertCircle className="h-5 w-5 text-rose-600 flex-shrink-0 mt-0.5" />
      <div className="flex-1">
        <p className="font-medium">{displayMessage}</p>
        {error?.code && (
          <p className="mt-0.5 text-xs text-rose-600 font-mono">Code: {error.code}</p>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-rose-600 hover:text-rose-800 p-1 -mr-1 -mt-1 rounded transition-colors"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

export default ErrorAlert;

