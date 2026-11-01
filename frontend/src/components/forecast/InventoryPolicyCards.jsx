import React from 'react';
import { MetricCard } from '../ui/MetricCard';

const wholeUnits = (value) => Math.round(value).toLocaleString();

/** EOQ, Safety Stock, Reorder Point, and On-hand Stock with its status. */
export const InventoryPolicyCards = ({ metrics, unit }) => {
  const needsReorder = metrics.stock_status === 'ต้องสั่งซื้อ';

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <MetricCard tone="blue" label="EOQ (ปริมาณสั่งซื้อที่เหมาะสม)" value={wholeUnits(metrics.eoq)} note={unit} />
      <MetricCard tone="purple" label="Safety Stock" value={wholeUnits(metrics.safety_stock)} note={unit} />
      <MetricCard tone="orange" label="Reorder Point" value={wholeUnits(metrics.reorder_point)} note={unit} />
      {needsReorder ? (
        <MetricCard
          tone="red"
          pulse
          label="สต๊อกคงเหลือ"
          value={metrics.current_stock.toLocaleString()}
          note={unit}
          badge={(
            <span className="text-xs font-semibold bg-red-100 text-red-700 px-2 py-0.5 rounded-full">
              ต่ำกว่าจุดสั่งซื้อ
            </span>
          )}
        />
      ) : (
        <MetricCard
          tone="green"
          label="สต๊อกคงเหลือ"
          value={metrics.current_stock.toLocaleString()}
          note={`ปกติ (เหลือ ${metrics.current_stock - metrics.reorder_point} ก่อนสั่งซื้อ)`}
        />
      )}
    </div>
  );
};
