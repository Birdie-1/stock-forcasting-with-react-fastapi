import React from 'react';

// Full class names so Tailwind can find them at build time.
const TONES = {
  blue: { box: 'from-blue-50 to-indigo-50 border-blue-200', label: 'text-blue-800', value: 'text-blue-900', note: 'text-blue-700' },
  purple: { box: 'from-purple-50 to-pink-50 border-purple-200', label: 'text-purple-800', value: 'text-purple-900', note: 'text-purple-700' },
  orange: { box: 'from-orange-50 to-red-50 border-orange-200', label: 'text-orange-800', value: 'text-orange-900', note: 'text-orange-700' },
  red: { box: 'from-red-50 to-rose-50 border-red-200', label: 'text-red-800', value: 'text-red-900', note: 'text-red-700' },
  green: { box: 'from-green-50 to-emerald-50 border-green-200', label: 'text-green-800', value: 'text-green-900', note: 'text-green-700' },
};

/** Gradient tile showing one big number, a small note under it, and an optional badge. */
export const MetricCard = ({ label, value, note, badge, tone = 'blue', pulse = false }) => {
  const colors = TONES[tone];
  return (
    <div className={`bg-gradient-to-br ${colors.box} rounded-xl p-6 border shadow-sm ${pulse ? 'animate-pulse' : ''}`}>
      <p className={`text-sm font-medium ${colors.label}`}>{label}</p>
      <p className={`text-3xl font-bold ${colors.value} mt-2`}>{value}</p>
      {badge ? (
        <div className="flex justify-between items-end mt-1">
          <p className={`text-xs ${colors.note}`}>{note}</p>
          {badge}
        </div>
      ) : (
        <p className={`text-xs ${colors.note} mt-1`}>{note}</p>
      )}
    </div>
  );
};
