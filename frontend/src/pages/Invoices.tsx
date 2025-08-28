import { useState } from 'react';
import { DocumentTextIcon, PlusIcon, CloudIcon } from '@heroicons/react/24/outline';
import { OfflineInvoiceForm } from '../components/OfflineInvoiceForm';
import { OfflineInvoiceList } from '../components/OfflineInvoiceList';

export function Invoices() {
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [activeTab, setActiveTab] = useState<'offline' | 'ksef'>('offline');

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Invoices</h1>
        <div className="flex space-x-3">
          <button
            onClick={() => setShowCreateForm(true)}
            className="btn btn-primary btn-md"
          >
            <PlusIcon className="h-4 w-4 mr-2" />
            Create Offline Invoice
          </button>
          <button className="btn btn-outline btn-md">
            <CloudIcon className="h-4 w-4 mr-2" />
            Query from KSeF
          </button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          <button
            onClick={() => setActiveTab('offline')}
            className={`py-2 px-1 border-b-2 font-medium text-sm ${
              activeTab === 'offline'
                ? 'border-blue-500 text-blue-600'
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            Offline Invoices
          </button>
          <button
            onClick={() => setActiveTab('ksef')}
            className={`py-2 px-1 border-b-2 font-medium text-sm ${
              activeTab === 'ksef'
                ? 'border-blue-500 text-blue-600'
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            KSeF Invoices
          </button>
        </nav>
      </div>

      {/* Create Invoice Form */}
      {showCreateForm && (
        <OfflineInvoiceForm
          onSuccess={() => setShowCreateForm(false)}
          onCancel={() => setShowCreateForm(false)}
        />
      )}

      {/* Tab Content */}
      {activeTab === 'offline' && !showCreateForm && (
        <OfflineInvoiceList />
      )}

      {activeTab === 'ksef' && (
        <div className="card p-6">
          <div className="text-center py-12">
            <DocumentTextIcon className="mx-auto h-16 w-16 text-gray-400" />
            <h3 className="mt-4 text-lg font-medium text-gray-900">No KSeF invoices found</h3>
            <p className="mt-2 text-gray-600">
              Start by querying invoices from the KSeF system
            </p>
            <button className="mt-4 btn btn-primary btn-md">
              <CloudIcon className="h-4 w-4 mr-2" />
              Query Invoices
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
