import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { DocumentPlusIcon } from '@heroicons/react/24/outline';
import { api, handleApiError } from '../lib/api';

const invoiceSchema = z.object({
  invoice_number: z.string().min(1, 'Invoice number is required'),
  issue_date: z.string().min(1, 'Issue date is required'),
  seller_name: z.string().min(1, 'Seller name is required'),
  seller_nip: z.string().min(10, 'Valid NIP is required'),
  buyer_name: z.string().min(1, 'Buyer name is required'),
  buyer_nip: z.string().optional(),
  total_amount: z.number().min(0, 'Amount must be positive'),
  currency: z.string().default('PLN'),
  invoice_type: z.enum(['sales', 'purchase']),
  description: z.string().optional(),
});

type InvoiceForm = z.infer<typeof invoiceSchema>;

interface OfflineInvoiceFormProps {
  onSuccess?: () => void;
  onCancel?: () => void;
}

export function OfflineInvoiceForm({ onSuccess, onCancel }: OfflineInvoiceFormProps) {
  const [autoSync, setAutoSync] = useState(false);
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<InvoiceForm>({
    resolver: zodResolver(invoiceSchema),
    defaultValues: {
      currency: 'PLN',
      invoice_type: 'sales',
      issue_date: new Date().toISOString().split('T')[0],
    },
  });

  const createInvoiceMutation = useMutation({
    mutationFn: async (data: InvoiceForm & { auto_sync: boolean }) => {
      // Create invoice offline
      const response = await api.post('/api/invoices/offline', {
        user_id: 'current-user', // In real app, get from auth context
        invoice_data: data,
        auto_sync: data.auto_sync,
      });
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['offline-invoices'] });
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });
      reset();
      onSuccess?.();
    },
    onError: (error) => {
      console.error('Failed to create invoice:', handleApiError(error));
    },
  });

  const onSubmit = (data: InvoiceForm) => {
    createInvoiceMutation.mutate({
      ...data,
      auto_sync: autoSync,
    });
  };

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      <div className="px-6 py-4 border-b border-gray-200">
        <div className="flex items-center space-x-3">
          <DocumentPlusIcon className="h-5 w-5 text-blue-600" />
          <h3 className="text-lg font-medium text-gray-900">Create Invoice (Offline)</h3>
        </div>
        <p className="mt-1 text-sm text-gray-600">
          Create an invoice that works offline. It will be stored locally and can be synced with KSeF later.
        </p>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="p-6 space-y-6">
        {/* Invoice Details */}
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
          <div>
            <label htmlFor="invoice_number" className="form-label">
              Invoice Number *
            </label>
            <input
              {...register('invoice_number')}
              type="text"
              className="form-input"
              placeholder="INV-2025-001"
            />
            {errors.invoice_number && (
              <p className="form-error">{errors.invoice_number.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="issue_date" className="form-label">
              Issue Date *
            </label>
            <input
              {...register('issue_date')}
              type="date"
              className="form-input"
            />
            {errors.issue_date && (
              <p className="form-error">{errors.issue_date.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="invoice_type" className="form-label">
              Invoice Type *
            </label>
            <select {...register('invoice_type')} className="form-input">
              <option value="sales">Sales Invoice</option>
              <option value="purchase">Purchase Invoice</option>
            </select>
            {errors.invoice_type && (
              <p className="form-error">{errors.invoice_type.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="currency" className="form-label">
              Currency
            </label>
            <select {...register('currency')} className="form-input">
              <option value="PLN">PLN</option>
              <option value="EUR">EUR</option>
              <option value="USD">USD</option>
            </select>
          </div>
        </div>

        {/* Seller Information */}
        <div className="border-t border-gray-200 pt-6">
          <h4 className="text-md font-medium text-gray-900 mb-4">Seller Information</h4>
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
            <div>
              <label htmlFor="seller_name" className="form-label">
                Seller Name *
              </label>
              <input
                {...register('seller_name')}
                type="text"
                className="form-input"
                placeholder="Company Name"
              />
              {errors.seller_name && (
                <p className="form-error">{errors.seller_name.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="seller_nip" className="form-label">
                Seller NIP *
              </label>
              <input
                {...register('seller_nip')}
                type="text"
                className="form-input"
                placeholder="1234567890"
              />
              {errors.seller_nip && (
                <p className="form-error">{errors.seller_nip.message}</p>
              )}
            </div>
          </div>
        </div>

        {/* Buyer Information */}
        <div className="border-t border-gray-200 pt-6">
          <h4 className="text-md font-medium text-gray-900 mb-4">Buyer Information</h4>
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
            <div>
              <label htmlFor="buyer_name" className="form-label">
                Buyer Name *
              </label>
              <input
                {...register('buyer_name')}
                type="text"
                className="form-input"
                placeholder="Customer Name"
              />
              {errors.buyer_name && (
                <p className="form-error">{errors.buyer_name.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="buyer_nip" className="form-label">
                Buyer NIP
              </label>
              <input
                {...register('buyer_nip')}
                type="text"
                className="form-input"
                placeholder="Optional"
              />
              {errors.buyer_nip && (
                <p className="form-error">{errors.buyer_nip.message}</p>
              )}
            </div>
          </div>
        </div>

        {/* Amount */}
        <div className="border-t border-gray-200 pt-6">
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
            <div>
              <label htmlFor="total_amount" className="form-label">
                Total Amount *
              </label>
              <input
                {...register('total_amount', { valueAsNumber: true })}
                type="number"
                step="0.01"
                className="form-input"
                placeholder="0.00"
              />
              {errors.total_amount && (
                <p className="form-error">{errors.total_amount.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="description" className="form-label">
                Description
              </label>
              <input
                {...register('description')}
                type="text"
                className="form-input"
                placeholder="Optional description"
              />
            </div>
          </div>
        </div>

        {/* Sync Options */}
        <div className="border-t border-gray-200 pt-6">
          <div className="flex items-center">
            <input
              id="auto_sync"
              type="checkbox"
              checked={autoSync}
              onChange={(e) => setAutoSync(e.target.checked)}
              className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
            />
            <label htmlFor="auto_sync" className="ml-2 block text-sm text-gray-900">
              Queue for automatic sync with KSeF
            </label>
          </div>
          <p className="mt-1 text-sm text-gray-500">
            If checked, this invoice will be automatically queued for synchronization with KSeF when you sync.
          </p>
        </div>

        {/* Actions */}
        <div className="flex justify-end space-x-3 pt-6 border-t border-gray-200">
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="btn btn-secondary btn-md"
            >
              Cancel
            </button>
          )}
          <button
            type="submit"
            disabled={createInvoiceMutation.isPending}
            className="btn btn-primary btn-md"
          >
            {createInvoiceMutation.isPending ? 'Creating...' : 'Create Invoice'}
          </button>
        </div>
      </form>
    </div>
  );
}
