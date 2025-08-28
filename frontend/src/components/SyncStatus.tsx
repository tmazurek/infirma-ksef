import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { 
  CloudIcon, 
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline';
import { api, endpoints, handleApiError } from '../lib/api';

interface SyncStatus {
  is_syncing: boolean;
  pending_total: number;
  pending_by_priority: Record<string, number>;
  failed_count: number;
  conflicts_count: number;
  last_sync: string | null;
  offline_mode: boolean;
}

interface SyncRequest {
  ksef_session_id: string;
  max_items: number;
  entity_types?: string[];
}

export function SyncStatus() {
  const [showDetails, setShowDetails] = useState(false);
  const queryClient = useQueryClient();

  // Fetch sync status
  const { data: syncStatus, isLoading, error } = useQuery({
    queryKey: ['sync-status'],
    queryFn: async () => {
      const response = await api.get<SyncStatus>(endpoints.sync.status);
      return response.data;
    },
    refetchInterval: 5000, // Refresh every 5 seconds
  });

  // Start sync mutation
  const syncMutation = useMutation({
    mutationFn: async (request: SyncRequest) => {
      const response = await api.post(endpoints.sync.sync, request);
      return response.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });
      queryClient.invalidateQueries({ queryKey: ['sync-queue'] });
    },
    onError: (error) => {
      console.error('Sync failed:', handleApiError(error));
    },
  });

  const handleStartSync = () => {
    // In a real app, you'd get the session ID from context/state
    const ksef_session_id = localStorage.getItem('auth_session_id');
    if (!ksef_session_id) {
      alert('Please authenticate with KSeF first');
      return;
    }

    syncMutation.mutate({
      ksef_session_id,
      max_items: 10,
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center space-x-2 text-gray-500">
        <ArrowPathIcon className="h-4 w-4 animate-spin" />
        <span className="text-sm">Loading sync status...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center space-x-2 text-red-600">
        <ExclamationTriangleIcon className="h-4 w-4" />
        <span className="text-sm">Failed to load sync status</span>
      </div>
    );
  }

  const getStatusColor = () => {
    if (syncStatus?.is_syncing) return 'text-blue-600';
    if (syncStatus?.failed_count > 0 || syncStatus?.conflicts_count > 0) return 'text-red-600';
    if (syncStatus?.pending_total > 0) return 'text-yellow-600';
    return 'text-green-600';
  };

  const getStatusIcon = () => {
    if (syncStatus?.is_syncing) return <ArrowPathIcon className="h-4 w-4 animate-spin" />;
    if (syncStatus?.failed_count > 0 || syncStatus?.conflicts_count > 0) return <ExclamationTriangleIcon className="h-4 w-4" />;
    if (syncStatus?.pending_total > 0) return <ClockIcon className="h-4 w-4" />;
    return <CheckCircleIcon className="h-4 w-4" />;
  };

  const getStatusText = () => {
    if (syncStatus?.is_syncing) return 'Syncing...';
    if (syncStatus?.failed_count > 0) return `${syncStatus.failed_count} failed`;
    if (syncStatus?.conflicts_count > 0) return `${syncStatus.conflicts_count} conflicts`;
    if (syncStatus?.pending_total > 0) return `${syncStatus.pending_total} pending`;
    return 'Up to date';
  };

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm">
      <div className="p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <CloudIcon className="h-5 w-5 text-gray-400" />
            <div>
              <h3 className="text-sm font-medium text-gray-900">Sync Status</h3>
              <div className={`flex items-center space-x-2 ${getStatusColor()}`}>
                {getStatusIcon()}
                <span className="text-sm">{getStatusText()}</span>
              </div>
            </div>
          </div>
          
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setShowDetails(!showDetails)}
              className="text-sm text-gray-500 hover:text-gray-700"
            >
              {showDetails ? 'Hide' : 'Details'}
            </button>
            
            <button
              onClick={handleStartSync}
              disabled={syncStatus?.is_syncing || syncMutation.isPending}
              className="btn btn-primary btn-sm"
            >
              {syncMutation.isPending ? 'Starting...' : 'Sync Now'}
            </button>
          </div>
        </div>

        {showDetails && syncStatus && (
          <div className="mt-4 pt-4 border-t border-gray-200">
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-500">Mode:</span>
                <span className="ml-2 font-medium">
                  {syncStatus.offline_mode ? 'Offline' : 'Online'}
                </span>
              </div>
              
              <div>
                <span className="text-gray-500">Last Sync:</span>
                <span className="ml-2 font-medium">
                  {syncStatus.last_sync 
                    ? new Date(syncStatus.last_sync).toLocaleString()
                    : 'Never'
                  }
                </span>
              </div>
              
              <div>
                <span className="text-gray-500">Pending:</span>
                <span className="ml-2 font-medium">{syncStatus.pending_total}</span>
              </div>
              
              <div>
                <span className="text-gray-500">Failed:</span>
                <span className="ml-2 font-medium text-red-600">{syncStatus.failed_count}</span>
              </div>
              
              <div>
                <span className="text-gray-500">Conflicts:</span>
                <span className="ml-2 font-medium text-yellow-600">{syncStatus.conflicts_count}</span>
              </div>
            </div>

            {Object.keys(syncStatus.pending_by_priority).length > 0 && (
              <div className="mt-3">
                <span className="text-gray-500 text-sm">Pending by priority:</span>
                <div className="mt-1 flex space-x-4">
                  {Object.entries(syncStatus.pending_by_priority).map(([priority, count]) => (
                    <span key={priority} className="text-xs bg-gray-100 px-2 py-1 rounded">
                      {priority}: {count}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
