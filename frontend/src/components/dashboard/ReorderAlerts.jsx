import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { StockStatusBadge } from '../ui/StockStatusBadge';

/** A whole-unit quantity, or a dash when there is no Inventory Policy yet. */
const quantity = (value) => (value == null ? '—' : value.toLocaleString());

const ReorderAlertCard = ({ product }) => (
  <div className="bg-white p-4 rounded-lg border border-red-100 shadow-sm flex flex-col justify-between hover:shadow-md transition-shadow">
    <div>
      <div className="flex justify-between items-start mb-2 gap-2">
        <span className="inline-block px-2 py-1 rounded text-xs font-semibold bg-gray-100 text-gray-600">
          {product.code}
        </span>
        <div className="flex items-center gap-2">
          <StockStatusBadge status={product.stock_status} />
          <span className="text-xs font-bold text-red-600 bg-red-50 px-2 py-1 rounded-full">
            เหลือ {product.current_stock.toLocaleString()} {product.unit}
          </span>
        </div>
      </div>
      <h4 className="font-bold text-gray-900 mb-1">{product.name}</h4>
    </div>

    <div className="mt-4 pt-3 border-t border-gray-50">
      <div className="flex justify-between items-center text-sm">
        <span className="text-gray-600">จุดสั่งซื้อ (ROP):</span>
        <span className="font-mono font-medium">{quantity(product.reorder_point)}</span>
      </div>
      <div className="flex justify-between items-center mt-1">
        <span className="text-gray-800 font-semibold">แนะนำสั่งซื้อ (EOQ):</span>
        <span className="font-bold text-lg text-emerald-600">
          {quantity(product.eoq)} <span className="text-xs font-normal text-gray-500">{product.unit}</span>
        </span>
      </div>
    </div>
  </div>
);

/** Red panel listing every product that is Out of Stock or at/below its Reorder Point. Renders nothing when there are none. */
export const ReorderAlerts = ({ products }) => {
  if (!products?.length) return null;
  return (
    <div className="bg-red-50 border border-red-200 rounded-xl p-6 animate-in slide-in-from-top-4 duration-500">
      <div className="flex items-center gap-2 mb-4">
        <AlertTriangle className="w-6 h-6 text-red-600" />
        <h3 className="text-lg font-bold text-red-900">สินค้าต้องสั่งซื้อด่วน ({products.length})</h3>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {products.map((product) => <ReorderAlertCard key={product.id} product={product} />)}
      </div>
    </div>
  );
};
