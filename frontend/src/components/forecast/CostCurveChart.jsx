import React from 'react';
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Card } from '../ui/Card';
import { formatBaht } from '../../lib/format';

/** Holding vs ordering cost trade-off, with the EOQ marked. */
export const CostCurveChart = ({ data, eoq }) => (
  <Card
    title="Total Cost Curve (กราฟต้นทุนรวม)"
    subtitle="แสดงจุดสมดุล (Trade-off) ระหว่างต้นทุนการเก็บรักษาและต้นทุนการสั่งซื้อ"
  >
    <div className="w-full h-[350px]">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f3f4f6" />
          <XAxis
            dataKey="qty"
            label={{ value: 'ปริมาณสั่งซื้อ (Q)', position: 'insideBottom', offset: -5, fontSize: 12 }}
            tick={{ fontSize: 12 }}
            type="number"
            domain={['dataMin', 'dataMax']}
          />
          <YAxis tickFormatter={(value) => `฿${value}`} tick={{ fontSize: 12 }} />
          <Tooltip formatter={formatBaht} contentStyle={{ borderRadius: '8px' }} />
          <Legend />

          <Line type="monotone" dataKey="holding" name="Holding Cost" stroke="#10b981" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="ordering" name="Ordering Cost" stroke="#ef4444" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="total" name="Total Cost" stroke="#3b82f6" strokeWidth={3} dot={false} />

          <ReferenceLine x={Math.round(eoq)} stroke="black" strokeDasharray="3 3" label={{ position: 'top', value: 'EOQ', fontSize: 12 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  </Card>
);
