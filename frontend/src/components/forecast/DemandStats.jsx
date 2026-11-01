import React from 'react';
import { Card } from '../ui/Card';

const Stat = ({ label, children }) => (
  <div>
    <p className="text-sm font-medium text-gray-800">{label}</p>
    <p className="text-2xl font-bold text-gray-900 mt-1">{children}</p>
  </div>
);

/** Average daily demand, yearly demand, and its standard deviation. */
export const DemandStats = ({ metrics, unit }) => (
  <Card title="สถิติและตัวชี้วัด">
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      <Stat label="ความต้องการเฉลี่ยต่อวัน">{metrics.avg_daily_demand.toFixed(2)} {unit}</Stat>
      <Stat label="ความต้องการต่อปี (ประมาณ)">{Math.round(metrics.annual_demand).toLocaleString()} {unit}</Stat>
      <Stat label="ส่วนเบี่ยงเบนมาตรฐาน">{metrics.demand_std.toFixed(2)}</Stat>
    </div>
  </Card>
);
