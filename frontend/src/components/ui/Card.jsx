import React from 'react';

/**
 * White panel with an optional title. A string subtitle gets the default muted
 * style; pass a node for custom markup.
 */
export const Card = ({ title, subtitle, children }) => (
  <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    {title && (
      <div className="mb-4">
        <h3 className="text-lg font-bold text-gray-900">{title}</h3>
        {typeof subtitle === 'string' ? <p className="text-sm text-gray-500">{subtitle}</p> : subtitle}
      </div>
    )}
    {children}
  </div>
);
