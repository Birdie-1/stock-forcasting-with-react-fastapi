import React, { useEffect, useMemo, useState } from 'react';
import { apiCall } from '../services/api';
import {
  combineSeries, costCurve, dailySalesSeries, forecastSeries, historySeries, sawtoothSeries,
} from '../lib/forecastChart';
import { ForecastControls } from '../components/forecast/ForecastControls';
import { InventoryPolicyCards } from '../components/forecast/InventoryPolicyCards';
import { ForecastChart } from '../components/forecast/ForecastChart';
import { CostCurveChart } from '../components/forecast/CostCurveChart';
import { SawtoothChart } from '../components/forecast/SawtoothChart';
import { DemandStats } from '../components/forecast/DemandStats';

const DEFAULT_SETTINGS = {
  productId: '',
  periods: 30,           // days to forecast
  historyRangeDays: 180, // 90 / 180 / 365, or 0 for all history
  granularity: 'weekly', // 'daily' | 'weekly'
};

const Forecasting = () => {
  const [products, setProducts] = useState([]);
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [forecastData, setForecastData] = useState(null);
  const [dailySales, setDailySales] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiCall('/api/products').then(setProducts).catch(console.error);
  }, []);

  const loadForecast = async () => {
    if (!settings.productId) return;
    setLoading(true);
    try {
      const [forecast, sales] = await Promise.all([
        apiCall(`/api/forecast/${settings.productId}?periods=${settings.periods}`),
        apiCall(`/api/sales/${settings.productId}`),
      ]);
      setForecastData(forecast);
      setDailySales(dailySalesSeries(sales));
    } catch {
      // apiCall already showed the error
    } finally {
      setLoading(false);
    }
  };

  const chartData = useMemo(() => {
    const history = historySeries(dailySales, settings.historyRangeDays, settings.granularity);
    const forecast = forecastData?.forecast ? forecastSeries(forecastData.forecast, settings.granularity) : [];
    return combineSeries(history, forecast);
  }, [dailySales, forecastData, settings.historyRangeDays, settings.granularity]);

  const costCurveData = useMemo(
    () => (forecastData ? costCurve(forecastData.inventory_policy, forecastData.product) : []),
    [forecastData],
  );

  const sawtoothData = useMemo(
    () => (forecastData ? sawtoothSeries(forecastData.inventory_policy, forecastData.product) : []),
    [forecastData],
  );

  const policy = forecastData?.inventory_policy;

  return (
    <div className="space-y-6 animate-in fade-in duration-500 pb-10">
      <h2 className="text-2xl font-bold text-gray-900">การพยากรณ์ความต้องการ</h2>

      <ForecastControls
        products={products}
        settings={settings}
        onChange={setSettings}
        onSubmit={loadForecast}
        loading={loading}
      />

      {forecastData && (
        <div className="space-y-6 animate-in slide-in-from-bottom-5 duration-500">
          <InventoryPolicyCards
            policy={policy}
            status={forecastData.stock_status}
            currentStock={forecastData.product.current_stock}
            unit={forecastData.product.unit}
          />

          <ForecastChart data={chartData} arimaOrder={forecastData.forecast?.arima_params ?? null} />

          {costCurveData.length > 0 && sawtoothData.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <CostCurveChart data={costCurveData} eoq={policy.eoq} />
              <SawtoothChart data={sawtoothData} safetyStock={policy.safety_stock} reorderPoint={policy.reorder_point} />
            </div>
          )}

          <DemandStats policy={policy} unit={forecastData.product.unit} />
        </div>
      )}
    </div>
  );
};

export default Forecasting;
