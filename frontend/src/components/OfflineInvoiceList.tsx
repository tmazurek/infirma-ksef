import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { 
  DocumentTextIcon, 
  CloudArrowUpIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ClockIcon
} from '@heroicons/react/24/outline';
import { api, handleApiError } from '../lib/api';

interface OfflineInvoice {
  id: string;
  invoice_number: string;
  issue_date: string;
  seller_name: string;
  buyer_name: string;
  total_amount: number;
  currency: string;
  invoice_type: string;
  status: string;
  created_at: string;
  sync_status?: {
    is_offline: boolean;
    is_synced: boolean;
    pending_operations: number;
    sync_operations: Array<{
      id: string;
      operation: string;
      status: string;
      priority: string;
    }>;
  };
}

export function OfflineInvoiceList() {
  const [selectedInvoices, setSelectedInvoices] = useState<string[]>([]);
  const queryClient = useQueryClient();

  // Fetch offline invoices
  const { data: invoices, isLoading, error } = useQuery({
    queryKey: ['offline-invoices'],
    queryFn: async () => {
      const response = await api.get<OfflineInvoice[]>('/api/invoices/offline');
      return response.data;
    },
    refetchInterval: 10000, // Refresh every 10 seconds
  });

  // Queue invoice for sync
  const queueSyncMutation = useMutation({
    mutationFn: async (invoiceId: string) => {
      const response = await api.post(`/api/invoices/${invoiceId}/queue-sync`, {
        priority: 'high'
      });
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['offline-invoices'] });
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });
    },
    onError: (error) => {
      console.error('Failed to queue invoice:', handleApiError(error));
    },
  });

  // Bulk queue for sync
  const bulkQueueMutation = useMutation({
    mutationFn: async (invoiceIds: string[]) => {
      const promises = invoiceIds.map(id => 
        api.post(`/api/invoices/${id}/queue-sync`, { priority: 'normal' })
      );
      await Promise.all(promises);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['offline-invoices'] });
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });
      setSelectedInvoices([]);
    },
    onError: (error) => {
      console.error('Failed to queue invoices:', handleApiError(error));
    },
  });

  const handleSelectInvoice = (invoiceId: string) => {
    setSelectedInvoices(prev => 
      prev.includes(invoiceId) 
        ? prev.filter(id => id !== invoiceId)
        : [...prev, invoiceId]
    );
  };

  const handleSelectAll = () => {
    if (selectedInvoices.length === invoices?.length) {
      setSelectedInvoices([]);
    } else {
      setSelectedInvoices(invoices?.map(inv => inv.id) || []);
    }
  };

  const getSyncStatusIcon = (invoice: OfflineInvoice) => {
    if (!invoice.sync_status?.is_offline) {
      return <CheckCircleIcon className="h-4 w-4 text-green-500" />;
    }
    if (invoice.sync_status.pending_operations > 0) {
      return <ClockIcon className="h-4 w-4 text-yellow-500" />;
    }
    return <ExclamationTriangleIcon className="h-4 w-4 text-gray-400" />;
  };

  const getSyncStatusText = (invoice: OfflineInvoice) => {
    if (!invoice.sync_status?.is_offline) return 'Synced';
    if (invoice.sync_status.pending_operations > 0) return 'Queued';
    return 'Local only';
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <div className="text-gray-500">Loading offline invoices...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-md p-4">
        <div className="text-red-700">Failed to load offline invoices</div>
      </div>
    );
  }

  if (!invoices || invoices.length === 0) {
    return (
      <div className="text-center py-8">
        <DocumentTextIcon className="mx-auto h-12 w-12 text-gray-400" />
        <h3 className="mt-2 text-sm font-medium text-gray-900">No offline invoices</h3>
        <p className="mt-1 text-sm text-gray-500">
          Create your first offline invoice to get started.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      <div className="px-6 py-4 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-medium text-gray-900">
            Offline Invoices ({invoices.length})
          </h3>
          
          {selectedInvoices.length > 0 && (
            <button
              onClick={() => bulkQueueMutation.mutate(selectedInvoices)}
              disabled={bulkQueueMutation.isPending}
              className="btn btn-primary btn-sm"
            >
              <CloudArrowUpIcon className="h-4 w-4 mr-2" />
              Queue {selectedInvoices.length} for Sync
            </button>
          )}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-6 py-3 text-left">
                <input
                  type="checkbox"
                  checked={selectedInvoices.length === invoices.length}
                  onChange={handleSelectAll}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Invoice
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Date
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Seller
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Buyer
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Amount
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Sync Status
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Actions
              </th>
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {invoices.map((invoice) => (
              <tr key={invoice.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 whitespace-nowrap">
                  <input
                    type="checkbox"
                    checked={selectedInvoices.includes(invoice.id)}
                    onChange={() => handleSelectInvoice(invoice.id)}
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                  />
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center">
                    <DocumentTextIcon className="h-5 w-5 text-gray-400 mr-3" />
                    <div>
                      <div className="text-sm font-medium text-gray-900">
                        {invoice.invoice_number}
                      </div>
                      <div className="text-sm text-gray-500">
                        {invoice.invoice_type}
                      </div>
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                  {new Date(invoice.issue_date).toLocaleDateString()}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                  {invoice.seller_name}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                  {invoice.buyer_name}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                  {invoice.total_amount.toFixed(2)} {invoice.currency}
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center space-x-2">
                    {getSyncStatusIcon(invoice)}
                    <span className="text-sm text-gray-600">
                      {getSyncStatusText(invoice)}
                    </span>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                  {invoice.sync_status?.is_offline && invoice.sync_status.pending_operations === 0 && (
                    <button
                      onClick={() => queueSyncMutation.mutate(invoice.id)}
                      disabled={queueSyncMutation.isPending}
                      className="text-blue-600 hover:text-blue-900"
                    >
                      Queue for Sync
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
