import {
  DocumentTextIcon,
  CalculatorIcon,
  CloudIcon,
  CurrencyDollarIcon,
  PlusIcon
} from '@heroicons/react/24/outline';
import { useNavigate } from 'react-router-dom';
import { SyncStatus } from '../components/SyncStatus';

const stats = [
  {
    name: 'Total Invoices',
    value: '0',
    icon: DocumentTextIcon,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100',
  },
  {
    name: 'Monthly VAT',
    value: '0 PLN',
    icon: CurrencyDollarIcon,
    color: 'text-green-600',
    bgColor: 'bg-green-100',
  },
  {
    name: 'Tax Calculations',
    value: '0',
    icon: CalculatorIcon,
    color: 'text-purple-600',
    bgColor: 'bg-purple-100',
  },
  {
    name: 'Active Sessions',
    value: '0',
    icon: CloudIcon,
    color: 'text-orange-600',
    bgColor: 'bg-orange-100',
  },
];

export function Dashboard() {
  const navigate = useNavigate();

  return (
    <div className="space-y-6">
      {/* Welcome section */}
      <div className="bg-white rounded-lg shadow p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">
          Welcome to Infirma KSeF
        </h1>
        <p className="text-gray-600">
          Your comprehensive accounting solution integrated with Poland's KSeF system.
        </p>
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <div key={stat.name} className="card p-6">
            <div className="flex items-center">
              <div className={`rounded-md p-3 ${stat.bgColor}`}>
                <stat.icon className={`h-6 w-6 ${stat.color}`} />
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">{stat.name}</p>
                <p className="text-2xl font-semibold text-gray-900">{stat.value}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Quick Actions</h3>
          <div className="space-y-3">
            <button
              onClick={() => navigate('/invoices')}
              className="btn btn-primary btn-md w-full"
            >
              <PlusIcon className="h-4 w-4 mr-2" />
              Create Offline Invoice
            </button>
            <button className="btn btn-outline btn-md w-full">
              <CloudIcon className="h-4 w-4 mr-2" />
              Query Invoices from KSeF
            </button>
            <button
              onClick={() => navigate('/tax')}
              className="btn btn-outline btn-md w-full"
            >
              <CalculatorIcon className="h-4 w-4 mr-2" />
              Calculate Monthly VAT
            </button>
            <button
              onClick={() => navigate('/sessions')}
              className="btn btn-outline btn-md w-full"
            >
              <CloudIcon className="h-4 w-4 mr-2" />
              Open Interactive Session
            </button>
          </div>
        </div>

        <div className="card p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Recent Activity</h3>
          <div className="text-center py-8 text-gray-500">
            <DocumentTextIcon className="mx-auto h-12 w-12 text-gray-400" />
            <p className="mt-2">No recent activity</p>
            <p className="text-sm">Start by authenticating with KSeF</p>
          </div>
        </div>
      </div>

      {/* Sync Status */}
      <SyncStatus />

      {/* System status */}
      <div className="card p-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">System Status</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="flex items-center">
            <div className="h-3 w-3 rounded-full bg-green-400 mr-3"></div>
            <span className="text-sm text-gray-600">API Server: Online</span>
          </div>
          <div className="flex items-center">
            <div className="h-3 w-3 rounded-full bg-yellow-400 mr-3"></div>
            <span className="text-sm text-gray-600">KSeF Connection: Not authenticated</span>
          </div>
          <div className="flex items-center">
            <div className="h-3 w-3 rounded-full bg-green-400 mr-3"></div>
            <span className="text-sm text-gray-600">Database: Connected</span>
          </div>
        </div>
      </div>
    </div>
  );
}
