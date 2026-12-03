import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { sendJson } from '../services/api';
import { TRANSACTION_TYPE_LABELS } from '../constants';
import { useForm } from '../hooks/useForm';
import { Field, Input, ProductOptions, Select, Textarea } from './ui/FormControls';
import { Modal, ModalActions } from './ui/Modal';

/** Record a Stock-in or Stock-out. */
const TransactionModal = ({ products, onClose, onSave }) => {
  const { values: formData, bind } = useForm({
    product_id: '',
    transaction_type: 'in',
    quantity: 0,
    note: '',
  });
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await sendJson('/api/transactions', 'POST', formData);
      toast.success('บันทึกธุรกรรมเรียบร้อยแล้ว');
      onSave();
    } catch {
      // apiCall already showed the error
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title="บันทึกธุรกรรม" className="max-w-md">
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        <Field label="เลือกสินค้า">
          <Select required {...bind('product_id')}>
            <option value="">-- เลือกสินค้า --</option>
            <ProductOptions products={products} />
          </Select>
        </Field>

        <Field label="ประเภท">
          <Select {...bind('transaction_type')}>
            {Object.entries(TRANSACTION_TYPE_LABELS).map(([type, label]) => (
              <option key={type} value={type}>{label}</option>
            ))}
          </Select>
        </Field>

        <Field label="จำนวน">
          <Input type="number" required min="1" {...bind('quantity', parseInt)} />
        </Field>

        <Field label="หมายเหตุ">
          <Textarea rows={3} {...bind('note')} />
        </Field>

        <ModalActions onCancel={onClose} saving={saving} />
      </form>
    </Modal>
  );
};

export default TransactionModal;
