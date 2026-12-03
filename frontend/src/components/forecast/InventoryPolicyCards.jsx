import React from 'react';
import { MetricCard } from '../ui/MetricCard';
import { POLICY_BASIS_LABELS } from '../../constants';

/** A whole-unit quantity from the API, or a dash when there is no Inventory Policy yet. */
const quantity = (value) => (value == null ? '—' : value.toLocaleString());

const OnHandCard = ({ status, currentStock, reorderPoint, unit }) => {
  const value = currentStock.toLocaleString();
  if (status === 'out_of_stock') {
    return <MetricCard tone="red" pulse label="สต๊อกคงเหลือ" value={value} note={`หมดสต๊อก · ${unit}`} />;
  }
  if (status === 'reorder') {
    return (
      <MetricCard
        tone="red"
        pulse
        label="สต๊อกคงเหลือ"
        value={value}
        note={unit}
        badge={(
          <span className="text-xs font-semibold bg-red-100 text-red-700 px-2 py-0.5 rounded-full">
            ถึงจุดสั่งซื้อ
          </span>
        )}
      />
    );
  }
  const note = reorderPoint == null
    ? 'ปกติ (ยังไม่มีจุดสั่งซื้อ)'
    : `ปกติ (เหลือ ${(currentStock - reorderPoint).toLocaleString()} ${unit} ก่อนถึงจุดสั่งซื้อ)`;
  return <MetricCard tone="green" label="สต๊อกคงเหลือ" value={value} note={note} />;
};

const BasisNote = ({ policy }) => {
  if (!policy.basis) {
    return 'ยอดขายยังไม่พอคำนวณจุดสั่งซื้อ (ต้องมีอย่างน้อย 2 รายการ)';
  }
  const { arima_params: order } = policy;
  const source = policy.basis === 'forecast'
    ? `${POLICY_BASIS_LABELS.forecast} (${order.p}, ${order.d}, ${order.q}) ช่วงวางแผน ${policy.planning_horizon_days} วัน`
    : `${POLICY_BASIS_LABELS.history} (ยอดขายน้อยกว่า 10 รายการ จึงยังพยากรณ์ไม่ได้)`;
  return `คำนวณจาก: ${source}`;
};

/** EOQ, Safety Stock, Reorder Point, and On-hand Stock with its Stock Status. */
export const InventoryPolicyCards = ({ policy, status, currentStock, unit }) => (
  <div className="space-y-2">
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <MetricCard tone="blue" label="EOQ (ปริมาณสั่งซื้อที่เหมาะสม)" value={quantity(policy.eoq)} note={unit} />
      <MetricCard tone="purple" label="Safety Stock" value={quantity(policy.safety_stock)} note={unit} />
      <MetricCard tone="orange" label="Reorder Point" value={quantity(policy.reorder_point)} note={unit} />
      <OnHandCard status={status} currentStock={currentStock} reorderPoint={policy.reorder_point} unit={unit} />
    </div>
    <p className="text-sm text-gray-600"><BasisNote policy={policy} /></p>
  </div>
);
