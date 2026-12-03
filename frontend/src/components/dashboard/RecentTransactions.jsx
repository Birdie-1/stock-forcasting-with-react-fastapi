import React from 'react';
import { Activity, ArrowDownCircle, ArrowUpCircle } from 'lucide-react';
import { EmptyState } from '../ui/EmptyState';
import { TRANSACTION_TYPE_LABELS } from '../../constants';
import { formatShortDateTime } from '../../lib/format';

const ROWS_SHOWN = 8;
const HEADER_CELL = 'py-3 px-4 text-xs font-semibold text-gray-500 uppercase tracking-wider';

const TypeBadge = ({ type }) => {
  const isIn = type === 'in';
  const Icon = isIn ? ArrowUpCircle : ArrowDownCircle;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
      isIn ? 'bg-green-50 text-green-700 border-green-200' : 'bg-red-50 text-red-700 border-red-200'
    }`}>
      <Icon className="w-3.5 h-3.5" />
      {TRANSACTION_TYPE_LABELS[isIn ? 'in' : 'out']}
    </span>
  );
};

export const RecentTransactions = ({ transactions }) => (
  <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <h3 className="text-lg font-bold text-gray-900 mb-6 flex items-center gap-2">
      <Activity className="w-5 h-5 text-amber-600" />
      ธุรกรรมล่าสุด
    </h3>

    {!transactions?.length ? (
      <EmptyState title="ไม่มีข้อมูลธุรกรรม" description="ยังไม่มีการเคลื่อนไหวของสินค้าในขณะนี้" />
    ) : (
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-100">
              <th className={`text-left ${HEADER_CELL}`}>วันที่</th>
              <th className={`text-left ${HEADER_CELL}`}>สินค้า</th>
              <th className={`text-left ${HEADER_CELL}`}>ประเภท</th>
              <th className={`text-right ${HEADER_CELL}`}>จำนวน</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {transactions.slice(0, ROWS_SHOWN).map((t) => (
              <tr key={t.id} className="hover:bg-gray-50/50 transition-colors">
                <td className="py-3 px-4 text-sm text-gray-600 font-mono">{formatShortDateTime(t.transaction_date)}</td>
                <td className="py-3 px-4 text-sm font-medium text-gray-900">{t.product_name}</td>
                <td className="py-3 px-4"><TypeBadge type={t.transaction_type} /></td>
                <td className="py-3 px-4 text-right text-sm font-bold text-gray-900 font-mono">{t.quantity.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )}
  </div>
);
