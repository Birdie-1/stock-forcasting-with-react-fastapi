import React from 'react';
import { STOCK_STATUS } from '../../constants';

/** Pill showing a Product's Stock Status (out_of_stock / reorder / healthy). */
export const StockStatusBadge = ({ status }) => {
  const { label, badge } = STOCK_STATUS[status] ?? STOCK_STATUS.healthy;
  return <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${badge}`}>{label}</span>;
};
