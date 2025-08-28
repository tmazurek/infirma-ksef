import { CalculatorIcon } from '@heroicons/react/24/outline';

export function TaxCalculations() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Tax Calculations</h1>
        <button className="btn btn-primary btn-md">
          New Calculation
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">VAT Calculation</h3>
          <p className="text-gray-600 mb-4">Calculate monthly VAT obligations</p>
          <button className="btn btn-outline btn-md w-full">
            Calculate VAT
          </button>
        </div>

        <div className="card p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">PIT Calculation</h3>
          <p className="text-gray-600 mb-4">Calculate income tax (PIT)</p>
          <button className="btn btn-outline btn-md w-full">
            Calculate PIT
          </button>
        </div>

        <div className="card p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">ZUS Calculation</h3>
          <p className="text-gray-600 mb-4">Calculate social security contributions</p>
          <button className="btn btn-outline btn-md w-full">
            Calculate ZUS
          </button>
        </div>
      </div>

      <div className="card p-6">
        <div className="text-center py-12">
          <CalculatorIcon className="mx-auto h-16 w-16 text-gray-400" />
          <h3 className="mt-4 text-lg font-medium text-gray-900">No calculations yet</h3>
          <p className="mt-2 text-gray-600">
            Start by calculating your monthly taxes
          </p>
        </div>
      </div>
    </div>
  );
}
