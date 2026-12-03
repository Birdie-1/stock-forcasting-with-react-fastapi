import React, { useEffect, useState } from 'react';
import { AlertTriangle, DollarSign, Package } from 'lucide-react';
import { apiCall } from '../services/api';
import { formatBaht } from '../lib/format';
import { Skeleton } from '../components/ui/Skeleton';
import { StatCard } from '../components/ui/StatCard';
import { ReorderAlerts } from '../components/dashboard/ReorderAlerts';
import { RecentTransactions } from '../components/dashboard/RecentTransactions';
import { StockStatusChart } from '../components/dashboard/StockStatusChart';

const DashboardSkeleton = () => (
  <div className="space-y-6">
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      {[1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}
    </div>
    <Skeleton className="h-96" />
  </div>
);

const Dashboard = () => {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiCall('/api/dashboard')
      .then(setStats)
      .catch((error) => console.error('Error loading dashboard:', error))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <DashboardSkeleton />;

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <StatCard label="สินค้าทั้งหมด" value={stats?.total_products || 0} icon={Package} accent="amber" />
        <StatCard label="ต้องสั่งซื้อ" value={stats?.low_stock_count || 0} icon={AlertTriangle} accent="red" />
        <StatCard label="มูลค่าสต๊อก" value={formatBaht(stats?.total_stock_value || 0)} icon={DollarSign} accent="emerald" />
      </div>

      <ReorderAlerts products={stats?.low_stock_products} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <RecentTransactions transactions={stats?.recent_transactions} />
        <StockStatusChart totalProducts={stats?.total_products || 0} reorderCount={stats?.low_stock_count || 0} />
      </div>
    </div>
  );
};

export default Dashboard;
