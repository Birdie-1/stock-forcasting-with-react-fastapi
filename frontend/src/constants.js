export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

/** Categorical palette for charts with one color per series or slice. */
export const CHART_COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899'];

/** Tooltip box used by most Recharts charts. */
export const TOOLTIP_STYLE = {
  borderRadius: '8px',
  border: 'none',
  boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
};

export const TRANSACTION_TYPE_LABELS = {
  in: 'รับเข้า',
  out: 'จ่ายออก',
};

export const PRODUCT_CATEGORIES = ['เครื่องดื่ม', 'ขนมขบเคี้ยว', 'อาหารแห้ง', 'ของใช้ส่วนตัว', 'ของใช้ในบ้าน', 'ของใช้ตามฤดูกาล'];

/**
 * Stock Status as the API reports it, in precedence order (see GLOSSARY.md).
 * Class names are spelled out in full so Tailwind can find them.
 */
export const STOCK_STATUS = {
  out_of_stock: { label: 'หมดสต๊อก', badge: 'bg-red-100 text-red-700', color: '#ef4444' },
  reorder: { label: 'ต้องสั่งซื้อ', badge: 'bg-amber-100 text-amber-700', color: '#f59e0b' },
  healthy: { label: 'ปกติ', badge: 'bg-green-100 text-green-700', color: '#10b981' },
};
export const STOCK_STATUS_ORDER = ['out_of_stock', 'reorder', 'healthy'];

/** Policy Basis: which evidence the Reorder Point, Safety Stock and EOQ came from. */
export const POLICY_BASIS_LABELS = {
  forecast: 'พยากรณ์ ARIMA',
  history: 'ค่าเฉลี่ยยอดขายในอดีต',
};
