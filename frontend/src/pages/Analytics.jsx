import React, { useEffect, useState } from 'react';
import { Activity, BarChart3, ChevronDown, Package, PieChart as PieIcon, TrendingUp } from 'lucide-react';
import { apiCall } from '../services/api';
import { Skeleton } from '../components/ui/Skeleton';
import {
  CategoryValueChart, SalesTrendChart, StockStatusChart, TopProductsChart,
} from '../components/analytics/AnalyticsCharts';

const CHARTS = [
  { value: 'sales', label: 'ยอดขายรายวัน (30 วันล่าสุด)', icon: TrendingUp, Chart: SalesTrendChart },
  { value: 'top_products', label: '10 อันดับสินค้าขายดี', icon: BarChart3, Chart: TopProductsChart },
  { value: 'category', label: 'สัดส่วนมูลค่าสินค้าตามหมวดหมู่', icon: PieIcon, Chart: CategoryValueChart },
  { value: 'status', label: 'สถานะสต๊อก (Stock Status)', icon: Package, Chart: StockStatusChart },
];

const LoadError = ({ onRetry }) => (
  <div className="p-6 text-center">
    <p className="text-red-500">ไม่สามารถโหลดข้อมูลได้ กรุณาลองใหม่อีกครั้ง หรือตรวจสอบว่า Server ทำงานอยู่หรือไม่</p>
    <button onClick={onRetry} className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
      ลองใหม่
    </button>
  </div>
);

const InventoryTurnoverCard = ({ turnover }) => (
  <div className="bg-white rounded-xl p-6 border border-gray-100 shadow-sm flex items-center justify-between max-w-sm">
    <div>
      <p className="text-sm font-medium text-gray-500">อัตราการหมุนเวียนสินค้า (Inventory Turnover)</p>
      <p className="text-4xl font-bold text-gray-900 mt-2">{turnover}x <span className="text-base font-medium text-gray-500">ต่อปี</span></p>
      <p className="text-xs text-gray-400 mt-1">ต้นทุนขาย 365 วันล่าสุด ÷ มูลค่าสต๊อกปัจจุบัน · ยิ่งมากยิ่งขายออกเร็ว</p>
    </div>
    <div className="bg-blue-100 p-4 rounded-xl">
      <Activity className="w-8 h-8 text-blue-600" />
    </div>
  </div>
);

const Analytics = () => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedChart, setSelectedChart] = useState('sales');

  const loadAnalytics = async () => {
    try {
      setData(await apiCall('/api/analytics'));
    } catch (error) {
      console.error('Error loading analytics:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  if (loading) {
    return (
      <div className="p-6 space-y-6">
        <Skeleton className="h-12 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }
  if (!data) return <LoadError onRetry={loadAnalytics} />;

  const { label, icon: Icon, Chart } = CHARTS.find((chart) => chart.value === selectedChart);

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-6xl mx-auto">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <h2 className="text-2xl font-bold text-gray-900">ตัวชี้วัดและรายงานวิเคราะห์</h2>

        <div className="relative">
          <select
            value={selectedChart}
            onChange={(e) => setSelectedChart(e.target.value)}
            className="appearance-none bg-white border border-gray-300 text-gray-900 text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block w-full p-2.5 pr-8 shadow-sm font-medium"
          >
            {CHARTS.map((chart) => (
              <option key={chart.value} value={chart.value}>{chart.label}</option>
            ))}
          </select>
          <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-gray-700">
            <ChevronDown className="h-4 w-4" />
          </div>
        </div>
      </div>

      <InventoryTurnoverCard turnover={data.inventory_turnover} />

      <div className="bg-white rounded-xl shadow-lg border border-gray-200 p-8">
        <div className="mb-6">
          <h3 className="text-xl font-bold text-gray-900 flex items-center gap-2">
            <Icon className="w-6 h-6 text-blue-600" />
            {label}
          </h3>
        </div>
        <Chart data={data} />
      </div>
    </div>
  );
};

export default Analytics;
