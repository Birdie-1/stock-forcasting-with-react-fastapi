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

export const PRODUCT_CATEGORIES = ['Whiskey', 'Vodka', 'Rum', 'Beer', 'Wine', 'Gin', 'Liqueur'];
