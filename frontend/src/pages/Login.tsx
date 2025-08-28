import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { api, endpoints, handleApiError } from '../lib/api';
import type { AuthenticationResponse } from '../types/api';

const loginSchema = z.object({
  ksef_token: z.string().min(1, 'KSeF token is required'),
  context_identifier_type: z.enum(['nip', 'pesel', 'regon']),
  context_identifier_value: z.string().min(1, 'Identifier value is required'),
  user_id: z.string().min(1, 'User ID is required'),
});

type LoginForm = z.infer<typeof loginSchema>;

export function Login() {
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      context_identifier_type: 'nip',
    },
  });

  const onSubmit = async (data: LoginForm) => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await api.post<AuthenticationResponse>(
        endpoints.auth.authenticate,
        data
      );

      // Store session info temporarily
      localStorage.setItem('auth_session_id', response.data.session_id);
      localStorage.setItem('auth_reference_number', response.data.reference_number);

      // Redirect to dashboard (in a real app, you'd wait for authentication to complete)
      navigate('/');
    } catch (err) {
      setError(handleApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-md w-full space-y-8">
        <div>
          <h2 className="mt-6 text-center text-3xl font-extrabold text-gray-900">
            Sign in to Infirma KSeF
          </h2>
          <p className="mt-2 text-center text-sm text-gray-600">
            Authenticate with your KSeF token to access the accounting system
          </p>
        </div>

        <form className="mt-8 space-y-6" onSubmit={handleSubmit(onSubmit)}>
          {error && (
            <div className="rounded-md bg-red-50 p-4">
              <div className="text-sm text-red-700">{error}</div>
            </div>
          )}

          <div className="space-y-4">
            <div>
              <label htmlFor="ksef_token" className="form-label">
                KSeF Token
              </label>
              <input
                {...register('ksef_token')}
                type="password"
                className="form-input"
                placeholder="Enter your KSeF token"
              />
              {errors.ksef_token && (
                <p className="form-error">{errors.ksef_token.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="context_identifier_type" className="form-label">
                Identifier Type
              </label>
              <select {...register('context_identifier_type')} className="form-input">
                <option value="nip">NIP</option>
                <option value="pesel">PESEL</option>
                <option value="regon">REGON</option>
              </select>
              {errors.context_identifier_type && (
                <p className="form-error">{errors.context_identifier_type.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="context_identifier_value" className="form-label">
                Identifier Value
              </label>
              <input
                {...register('context_identifier_value')}
                type="text"
                className="form-input"
                placeholder="Enter your NIP/PESEL/REGON"
              />
              {errors.context_identifier_value && (
                <p className="form-error">{errors.context_identifier_value.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="user_id" className="form-label">
                User ID
              </label>
              <input
                {...register('user_id')}
                type="text"
                className="form-input"
                placeholder="Enter your user ID"
              />
              {errors.user_id && (
                <p className="form-error">{errors.user_id.message}</p>
              )}
            </div>
          </div>

          <div>
            <button
              type="submit"
              disabled={isLoading}
              className="btn btn-primary btn-lg w-full"
            >
              {isLoading ? 'Authenticating...' : 'Sign in'}
            </button>
          </div>

          <div className="text-center">
            <p className="text-sm text-gray-600">
              Need help? Check the{' '}
              <a href="#" className="text-blue-600 hover:text-blue-500">
                documentation
              </a>
            </p>
          </div>
        </form>
      </div>
    </div>
  );
}
