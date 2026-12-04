import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { sendJson } from '../services/api';
import { PRODUCT_CATEGORIES } from '../constants';
import { useForm } from '../hooks/useForm';
import { Field, Input, Select } from './ui/FormControls';
import { Modal, ModalActions } from './ui/Modal';

const NEW_PRODUCT = {
  code: '',
  name: '',
  category: 'เครื่องดื่ม',
  unit: 'ชิ้น',
  unit_cost: 0,
  ordering_cost: 500,
  holding_cost_percentage: 0.2,
  lead_time_days: 7,
  current_stock: 0,
};

/** Create a product, or edit `product` when one is given. */
const ProductModal = ({ product, onClose, onSave }) => {
  const isEditing = Boolean(product);
  const { values: formData, bind } = useForm(product || NEW_PRODUCT);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (isEditing) {
        await sendJson(`/api/products/${product.id}`, 'PUT', formData);
        toast.success('แก้ไขสินค้าเรียบร้อยแล้ว');
      } else {
        await sendJson('/api/products', 'POST', formData);
        toast.success('เพิ่มสินค้าเรียบร้อยแล้ว');
      }
      onSave();
    } catch {
      // apiCall already showed the error
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title={isEditing ? 'แก้ไขสินค้า' : 'เพิ่มสินค้าใหม่'} className="max-w-2xl max-h-[90vh] overflow-y-auto">
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Field label="รหัสสินค้า">
            <Input
              type="text"
              required
              disabled={isEditing}
              {...bind('code')}
              className="disabled:bg-gray-100 disabled:text-gray-500"
            />
          </Field>

          <Field label="หมวดหมู่">
            <Select {...bind('category')}>
              {PRODUCT_CATEGORIES.map((category) => (
                <option key={category} value={category}>{category}</option>
              ))}
            </Select>
          </Field>
        </div>

        <Field label="ชื่อสินค้า">
          <Input type="text" required {...bind('name')} />
        </Field>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Field label="หน่วยนับ">
            <Input type="text" {...bind('unit')} />
          </Field>
          <Field label="ราคาต่อหน่วย (฿)">
            <Input type="number" required step="0.01" min="0" {...bind('unit_cost', parseFloat)} />
          </Field>
          <Field label="สต๊อกปัจจุบัน">
            <Input type="number" min="0" {...bind('current_stock', parseInt)} />
          </Field>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Field label="ต้นทุนการสั่งซื้อ (฿)">
            <Input type="number" step="0.01" min="0" {...bind('ordering_cost', parseFloat)} />
          </Field>
          <Field label="% ต้นทุนเก็บรักษา">
            <Input type="number" step="0.01" min="0" max="1" {...bind('holding_cost_percentage', parseFloat)} />
          </Field>
          <Field label="Lead Time (วัน)">
            <Input type="number" min="0" {...bind('lead_time_days', parseInt)} />
          </Field>
        </div>

        <ModalActions onCancel={onClose} saving={saving} />
      </form>
    </Modal>
  );
};

export default ProductModal;
