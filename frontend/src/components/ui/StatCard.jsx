import React from 'react';

// Full class names so Tailwind can find them at build time.
const ACCENTS = {
  amber: { bar: 'bg-amber-500', iconBox: 'bg-amber-100', icon: 'text-amber-600' },
  red: { bar: 'bg-red-500', iconBox: 'bg-red-100', icon: 'text-red-600' },
  emerald: { bar: 'bg-emerald-500', iconBox: 'bg-emerald-100', icon: 'text-emerald-600' },
};

/** KPI tile with a colored edge and icon. */
export const StatCard = ({ label, value, icon: Icon, accent = 'amber' }) => {
  const colors = ACCENTS[accent];
  return (
    <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm hover:shadow-md transition-shadow relative overflow-hidden group">
      <div className={`absolute right-0 top-0 h-full w-1 ${colors.bar}`} />
      <div className="flex items-center justify-between relative z-10">
        <div>
          <p className="text-sm font-medium text-gray-500">{label}</p>
          <p className="text-3xl font-bold text-gray-900 mt-2 font-mono">{value}</p>
        </div>
        <div className={`${colors.iconBox} p-3 rounded-xl group-hover:scale-110 transition-transform`}>
          <Icon className={`w-6 h-6 ${colors.icon}`} />
        </div>
      </div>
    </div>
  );
};
