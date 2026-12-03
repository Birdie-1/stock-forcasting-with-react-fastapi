import React from 'react';

/** Spinning ring; size and color come from `className` (e.g. "h-5 w-5 border-white"). */
export const Spinner = ({ className = '' }) => (
  <div className={`animate-spin rounded-full border-b-2 ${className}`}></div>
);
