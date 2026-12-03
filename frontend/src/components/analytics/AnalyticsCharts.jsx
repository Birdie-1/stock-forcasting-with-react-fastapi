// The four charts the Analytics page can switch between. Each takes the /api/analytics response.
import React from 'react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { CHART_COLORS, STOCK_STATUS, STOCK_STATUS_ORDER, TOOLTIP_STYLE } from '../../constants';
import { formatBaht, formatShortDate } from '../../lib/format';

const ChartFrame = ({ children }) => (
  <div className="h-[500px]">
    <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
  </div>
);

const colorByIndex = (index) => CHART_COLORS[index % CHART_COLORS.length];

export const SalesTrendChart = ({ data }) => (
  <ChartFrame>
    <AreaChart data={data.sales_trends}>
      <defs>
        <linearGradient id="colorQty" x1="0" y1="0" x2="0" y2="1">
          <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.1} />
          <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
        </linearGradient>
      </defs>
      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f3f4f6" />
      <XAxis dataKey="sale_date" tick={{ fontSize: 12 }} tickFormatter={formatShortDate} />
      <YAxis tick={{ fontSize: 12 }} />
      <Tooltip contentStyle={TOOLTIP_STYLE} />
      <Area type="monotone" dataKey="total_qty" name="ยอดขาย" stroke="#3b82f6" fillOpacity={1} fill="url(#colorQty)" strokeWidth={3} />
    </AreaChart>
  </ChartFrame>
);

export const TopProductsChart = ({ data }) => (
  <ChartFrame>
    <BarChart data={data.top_products} layout="vertical" margin={{ left: 40, right: 40 }}>
      <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f3f4f6" />
      <XAxis type="number" />
      <YAxis dataKey="name" type="category" width={150} tick={{ fontSize: 14, fontWeight: 500 }} />
      <Tooltip cursor={{ fill: '#f9fafb' }} contentStyle={TOOLTIP_STYLE} />
      <Bar dataKey="total_qty" name="จำนวนที่ขาย" fill="#10b981" radius={[0, 4, 4, 0]} barSize={30}>
        {data.top_products.map((entry, index) => <Cell key={entry.name} fill={colorByIndex(index)} />)}
      </Bar>
    </BarChart>
  </ChartFrame>
);

export const CategoryValueChart = ({ data }) => (
  <ChartFrame>
    <PieChart>
      <Pie
        data={data.category_value}
        cx="50%"
        cy="50%"
        innerRadius={80}
        outerRadius={160}
        paddingAngle={2}
        dataKey="value"
        nameKey="category"
        label={({ category, percent }) => `${category} ${(percent * 100).toFixed(0)}%`}
      >
        {data.category_value.map((entry, index) => <Cell key={entry.category} fill={colorByIndex(index)} />)}
      </Pie>
      <Tooltip formatter={formatBaht} contentStyle={TOOLTIP_STYLE} />
      <Legend />
    </PieChart>
  </ChartFrame>
);

export const StockStatusChart = ({ data }) => {
  const slices = STOCK_STATUS_ORDER
    .map((status) => ({ key: status, ...STOCK_STATUS[status], name: STOCK_STATUS[status].label, value: data.stock_status_counts[status] }))
    .filter((slice) => slice.value > 0);

  return (
    <ChartFrame>
      <PieChart>
        <Pie
          data={slices}
          cx="50%"
          cy="50%"
          innerRadius={0}
          outerRadius={160}
          paddingAngle={0}
          dataKey="value"
          nameKey="name"
          label={({ name, value }) => `${name}: ${value}`}
        >
          {slices.map((slice) => <Cell key={slice.key} fill={slice.color} />)}
        </Pie>
        <Tooltip contentStyle={TOOLTIP_STYLE} />
        <Legend />
      </PieChart>
    </ChartFrame>
  );
};
