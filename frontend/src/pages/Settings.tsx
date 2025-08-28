import { CogIcon } from '@heroicons/react/24/outline';

export function Settings() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Settings</h1>

      <div className="card p-6">
        <div className="text-center py-12">
          <CogIcon className="mx-auto h-16 w-16 text-gray-400" />
          <h3 className="mt-4 text-lg font-medium text-gray-900">Settings</h3>
          <p className="mt-2 text-gray-600">
            Configuration options will be available here
          </p>
        </div>
      </div>
    </div>
  );
}
