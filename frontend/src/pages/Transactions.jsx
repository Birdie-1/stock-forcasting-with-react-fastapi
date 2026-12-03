import React, { useEffect, useState } from 'react';
import { ArrowDownCircle, ArrowUpCircle, Plus } from 'lucide-react';
import { apiCall } from '../services/api';
import { TRANSACTION_TYPE_LABELS } from '../constants';
import { formatDateTime } from '../lib/format';
import TransactionModal from '../components/TransactionModal';
import { TableSkeleton } from '../components/ui/Skeleton';
import { EmptyState } from '../components/ui/EmptyState';
import { Field, ProductOptions, Select } from '../components/ui/FormControls';

const HEADER_CELL = 'py-4 px-6 text-sm font-semibold text-gray-700';

const TypeBadge = ({ type }) => {
  const isIn = type === 'in';
  const Icon = isIn ? ArrowUpCircle : ArrowDownCircle;
  return (
    <span className={`inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium ${
      isIn ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
    }`}>
      <Icon className="w-3 h-3" />
      {TRANSACTION_TYPE_LABELS[isIn ? 'in' : 'out']}
    </span>
  );
};

const Transactions = () => {
  const [products, setProducts] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [productFilter, setProductFilter] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadProducts = async () => {
    setProducts(await apiCall('/api/products'));
  };

  const loadTransactions = async () => {
    setLoading(true);
    try {
      const query = productFilter ? `?product_id=${productFilter}` : '';
      setTransactions(await apiCall(`/api/transactions${query}`));
    } catch (error) {
      console.error('Failed to load transactions', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProducts();
    loadTransactions();
  }, [productFilter]);

  const openModal = () => setShowAddModal(true);

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <h2 className="text-2xl font-bold text-gray-900">ธุรกรรมสินค้า</h2>
        <button
          onClick={openModal}
          className="flex items-center gap-2 bg-amber-600 hover:bg-amber-700 text-white px-4 py-2 rounded-lg font-medium transition-colors shadow-sm"
        >
          <Plus className="w-5 h-5" />
          บันทึกธุรกรรม
        </button>
      </div>

      <Field label="กรองตามสินค้า" className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
        <Select value={productFilter} onChange={(e) => setProductFilter(e.target.value)} className="md:w-96">
          <option value="">ทั้งหมด</option>
          <ProductOptions products={products} />
        </Select>
      </Field>

      <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        {loading ? (
          <div className="p-6">
            <TableSkeleton rows={5} cols={5} />
          </div>
        ) : transactions.length === 0 ? (
          <EmptyState
            title="ไม่มีประวัติธุรกรรม"
            description={productFilter ? 'ไม่พบธุรกรรมสำหรับสินค้านี้' : 'ยังไม่มีการบันทึกธุรกรรม'}
            action={
              <button onClick={openModal} className="mt-4 text-amber-600 font-medium hover:text-amber-700 hover:underline">
                บันทึกธุรกรรมแรก
              </button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className={`text-left ${HEADER_CELL}`}>วันที่/เวลา</th>
                  <th className={`text-left ${HEADER_CELL}`}>สินค้า</th>
                  <th className={`text-left ${HEADER_CELL}`}>ประเภท</th>
                  <th className={`text-right ${HEADER_CELL}`}>จำนวน</th>
                  <th className={`text-left ${HEADER_CELL}`}>หมายเหตุ</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {transactions.map((t) => (
                  <tr key={t.id} className="hover:bg-gray-50 transition-colors">
                    <td className="py-4 px-6 text-sm text-gray-800 font-medium">{formatDateTime(t.transaction_date)}</td>
                    <td className="py-4 px-6 text-sm text-gray-900">{t.product_code} - {t.product_name}</td>
                    <td className="py-4 px-6"><TypeBadge type={t.transaction_type} /></td>
                    <td className="py-4 px-6 text-right text-sm font-semibold text-gray-900">{t.quantity.toLocaleString()}</td>
                    <td className="py-4 px-6 text-sm text-gray-800 font-medium">{t.note || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showAddModal && (
        <TransactionModal
          products={products}
          onClose={() => setShowAddModal(false)}
          onSave={() => { loadTransactions(); loadProducts(); setShowAddModal(false); }}
        />
      )}
    </div>
  );
};

export default Transactions;
