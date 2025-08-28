import { CloudIcon } from '@heroicons/react/24/outline';

export function InteractiveSessions() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Interactive Sessions</h1>
        <button className="btn btn-primary btn-md">
          Open New Session
        </button>
      </div>

      <div className="card p-6">
        <div className="text-center py-12">
          <CloudIcon className="mx-auto h-16 w-16 text-gray-400" />
          <h3 className="mt-4 text-lg font-medium text-gray-900">No active sessions</h3>
          <p className="mt-2 text-gray-600">
            Open an interactive session to submit invoices to KSeF
          </p>
          <button className="mt-4 btn btn-primary btn-md">
            Open Session
          </button>
        </div>
      </div>
    </div>
  );
}
