import React from 'react';
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Card } from '../ui/Card';

const AXIS_PROPS = { stroke: '#374151', tick: { fill: '#1f2937', fontSize: 12, fontWeight: 500 } };

const TOOLTIP_STYLE = {
  backgroundColor: 'white',
  border: '1px solid #e5e7eb',
  borderRadius: '8px',
  boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
  color: '#1f2937',
  fontWeight: '500',
};

const Subtitle = ({ arimaOrder }) => (
  arimaOrder ? (
    <p className="text-sm font-medium text-gray-800">
      ARIMA({arimaOrder.p}, {arimaOrder.d}, {arimaOrder.q}) ·
      <span className="ml-1 text-gray-500 font-normal">แถบสีเทาแสดงช่วงความเชื่อมั่น (Confidence Interval) ของการพยากรณ์</span>
    </p>
  ) : (
    <p className="text-sm text-gray-500">ยอดขายยังไม่พอสำหรับการพยากรณ์ (ต้องมีอย่างน้อย 10 รายการ) จึงแสดงเฉพาะยอดขายจริง</p>
  )
);

/** Actual sales (left) running into the forecast and its confidence band (right). arimaOrder is null without a forecast. */
export const ForecastChart = ({ data, arimaOrder }) => (
  <Card title="กราฟการพยากรณ์จริง vs คาดการณ์" subtitle={<Subtitle arimaOrder={arimaOrder} />}>
    <div className="w-full h-[400px]">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
          <XAxis dataKey="date" {...AXIS_PROPS} />
          <YAxis {...AXIS_PROPS} />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend wrapperStyle={{ color: '#1f2937', fontWeight: '500' }} />

          <Area type="monotone" dataKey="ci_range" stroke="none" fill="#9ca3af" fillOpacity={0.2} name="ช่วงความเชื่อมั่น (95% CI)" />
          <Line type="monotone" dataKey="actual" name="ยอดขายจริง" stroke="#3b82f6" strokeWidth={2.5} dot={false} activeDot={{ r: 5 }} />
          <Line
            type="monotone"
            dataKey="forecast"
            name="พยากรณ์"
            stroke="#f97316"
            strokeWidth={3}
            dot={false}
            activeDot={{ r: 5 }}
            strokeDasharray="4 2"
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  </Card>
);
