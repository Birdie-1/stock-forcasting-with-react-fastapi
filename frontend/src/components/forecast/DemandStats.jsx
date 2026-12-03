import React from 'react';
import { Card } from '../ui/Card';

const Stat = ({ label, children }) => (
  <div>
    <p className="text-sm font-medium text-gray-800">{label}</p>
    <p className="text-2xl font-bold text-gray-900 mt-1">{children}</p>
  </div>
);

/** The Demand figures behind the Inventory Policy; their meaning depends on the Policy Basis. */
export const DemandStats = ({ policy, unit }) => {
  const fromForecast = policy.basis === 'forecast';
  return (
    <Card title="สถิติและตัวชี้วัด">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Stat label={fromForecast ? `ความต้องการเฉลี่ยต่อวัน (พยากรณ์ ${policy.planning_horizon_days} วัน)` : 'ความต้องการเฉลี่ยต่อวัน (ย้อนหลัง)'}>
          {policy.avg_daily_demand.toFixed(2)} {unit}
        </Stat>
        <Stat label="ความต้องการต่อปี (ประมาณ)">{Math.round(policy.annual_demand).toLocaleString()} {unit}</Stat>
        <Stat label={fromForecast ? 'ความคลาดเคลื่อนของพยากรณ์ต่อวัน (SD)' : 'ส่วนเบี่ยงเบนมาตรฐานต่อวัน'}>
          {policy.demand_std.toFixed(2)}
        </Stat>
      </div>
    </Card>
  );
};
