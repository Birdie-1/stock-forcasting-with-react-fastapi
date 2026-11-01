import React from 'react';
import { TrendingUp } from 'lucide-react';
import { Field, Input, ProductOptions, Select } from '../ui/FormControls';
import { Spinner } from '../ui/Spinner';

const HISTORY_RANGES = [
  { days: 90, label: 'ย้อนหลัง 90 วัน' },
  { days: 180, label: 'ย้อนหลัง 180 วัน' },
  { days: 365, label: 'ย้อนหลัง 365 วัน' },
  { days: 0, label: 'ทั้งหมด' },
];

/** Product picker, chart settings, and the "forecast" button. */
export const ForecastControls = ({ products, settings, onChange, onSubmit, loading }) => {
  const set = (key, parse = (value) => value) => (e) => onChange({ ...settings, [key]: parse(e.target.value) });

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
        <Field label="เลือกสินค้า" className="lg:col-span-2">
          <Select value={settings.productId} onChange={set('productId')}>
            <option value="">-- เลือกสินค้า --</option>
            <ProductOptions products={products} />
          </Select>
        </Field>

        <Field label="ระยะพยากรณ์ (วัน)">
          <Input type="number" min="7" max="90" value={settings.periods} onChange={set('periods', parseInt)} />
        </Field>

        <Field label="ช่วงยอดขายจริง">
          <Select value={settings.historyRangeDays} onChange={set('historyRangeDays', parseInt)}>
            {HISTORY_RANGES.map(({ days, label }) => <option key={days} value={days}>{label}</option>)}
          </Select>
        </Field>

        <Field label="ความละเอียดกราฟ">
          <Select value={settings.granularity} onChange={set('granularity')}>
            <option value="weekly">รายสัปดาห์</option>
            <option value="daily">รายวัน</option>
          </Select>
        </Field>
      </div>

      <button
        onClick={onSubmit}
        disabled={!settings.productId || loading}
        className="w-full bg-amber-600 hover:bg-amber-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white px-4 py-3 rounded-lg font-medium transition-colors flex items-center justify-center gap-2"
      >
        {loading ? (
          <>
            <Spinner className="h-5 w-5 border-white" />
            กำลังคำนวณ...
          </>
        ) : (
          <>
            <TrendingUp className="w-5 h-5" />
            พยากรณ์
          </>
        )}
      </button>
    </div>
  );
};
