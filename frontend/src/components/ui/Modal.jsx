import React from 'react';
import { Spinner } from './Spinner';

/** Centered dialog over a dimmed backdrop. Width and scrolling come from `className`. */
export const Modal = ({ title, className = 'max-w-md', children }) => (
  <div className="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-in fade-in duration-200">
    <div className={`bg-white rounded-xl w-full shadow-xl animate-in zoom-in-95 duration-200 ${className}`}>
      <div className="p-6 border-b border-gray-200">
        <h3 className="text-xl font-bold text-gray-900">{title}</h3>
      </div>
      {children}
    </div>
  </div>
);

/** Cancel / Save buttons for the bottom of a modal form. */
export const ModalActions = ({ onCancel, saving }) => (
  <div className="flex gap-3 pt-4 border-t border-gray-100 mt-4">
    <button
      type="button"
      onClick={onCancel}
      disabled={saving}
      className="flex-1 bg-white border border-gray-300 text-gray-700 hover:bg-gray-50 px-4 py-2 rounded-lg font-medium transition-colors"
    >
      ยกเลิก
    </button>
    <button
      type="submit"
      disabled={saving}
      className="flex-1 bg-amber-600 hover:bg-amber-700 disabled:bg-amber-400 text-white px-4 py-2 rounded-lg font-medium transition-colors flex justify-center items-center gap-2"
    >
      {saving && <Spinner className="h-4 w-4 border-white" />}
      บันทึก
    </button>
  </div>
);
