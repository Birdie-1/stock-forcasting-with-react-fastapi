import React from 'react';
import { Package, PieChart as PieIcon } from 'lucide-react';
import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { STOCK_STATUS, STOCK_STATUS_ORDER } from '../../constants';

/** Donut of products by Stock Status. */
export const StockStatusChart = ({ counts }) => {
  const slices = STOCK_STATUS_ORDER
    .map((status) => ({ status, name: STOCK_STATUS[status].label, value: counts?.[status] || 0 }))
    .filter((slice) => slice.value > 0);

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 flex flex-col">
      <h3 className="text-lg font-bold text-gray-900 mb-6 flex items-center gap-2">
        <PieIcon className="w-5 h-5 text-amber-600" />
        สถานะสินค้า
      </h3>
      <div className="flex-1 min-h-[300px] flex items-center justify-center">
        {slices.length > 0 ? (
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie data={slices} cx="50%" cy="50%" innerRadius={60} outerRadius={100} paddingAngle={5} dataKey="value">
                {slices.map((slice) => <Cell key={slice.status} fill={STOCK_STATUS[slice.status].color} strokeWidth={0} />)}
              </Pie>
              <Tooltip contentStyle={{ borderRadius: '0.5rem', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }} />
              <Legend verticalAlign="bottom" height={36} />
            </PieChart>
          </ResponsiveContainer>
        ) : (
          <div className="text-center text-gray-400">
            <Package className="w-12 h-12 mx-auto mb-2 opacity-20" />
            <p>ไม่มีข้อมูลสินค้า</p>
          </div>
        )}
      </div>
    </div>
  );
};
