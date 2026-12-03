import React from 'react';

const CONTROL_CLASS = 'w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500';

/** A label above a form control. */
export const Field = ({ label, className, children }) => (
  <div className={className}>
    <label className="block text-sm font-medium text-gray-700 mb-2">{label}</label>
    {children}
  </div>
);

export const Input = ({ className = '', ...props }) => (
  <input className={`${CONTROL_CLASS} ${className}`} {...props} />
);

export const Select = ({ className = '', children, ...props }) => (
  <select className={`${CONTROL_CLASS} ${className}`} {...props}>
    {children}
  </select>
);

export const Textarea = ({ className = '', ...props }) => (
  <textarea className={`${CONTROL_CLASS} ${className}`} {...props} />
);

/** "<code> - <name>" options for every product. */
export const ProductOptions = ({ products }) =>
  products.map((p) => (
    <option key={p.id} value={p.id}>{p.code} - {p.name}</option>
  ));
