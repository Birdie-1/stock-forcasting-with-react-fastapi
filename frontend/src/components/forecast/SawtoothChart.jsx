import React from 'react';
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Card } from '../ui/Card';

/** Simulated stock level over time, with Safety Stock and Reorder Point lines. */
export const SawtoothChart = ({ data, safetyStock, reorderPoint }) => (
  <Card title="Sawtooth Inventory Model" subtitle="แบบจำลองพฤติกรรมสต๊อกที่แสดงรอบการสั่งซื้อและของมาส่ง">
    <div className="w-full h-[350px]">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f3f4f6" />
          <XAxis
            dataKey="day"
            label={{ value: 'เวลา (วัน)', position: 'insideBottom', offset: -5, fontSize: 12 }}
            tick={{ fontSize: 12 }}
            type="number"
            domain={[0, 'auto']}
            allowDecimals={false}
          />
          <YAxis tick={{ fontSize: 12 }} />
          <Tooltip contentStyle={{ borderRadius: '8px' }} />
          <Legend />

          <Line type="linear" dataKey="stock" name="ระดับสต๊อก" stroke="#8b5cf6" strokeWidth={2} dot={false} isAnimationActive={false} />

          <ReferenceLine y={safetyStock} stroke="#ef4444" strokeDasharray="3 3" label={{ position: 'right', value: 'Safety Stock', fill: '#ef4444', fontSize: 12 }} />
          <ReferenceLine y={reorderPoint} stroke="#f59e0b" strokeDasharray="3 3" label={{ position: 'right', value: 'ROP', fill: '#f59e0b', fontSize: 12 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  </Card>
);
