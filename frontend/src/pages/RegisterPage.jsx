import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import Input from '../components/common/Input';
import Button from '../components/common/Button';
import ErrorAlert from '../components/common/ErrorAlert';
import { Layers, ArrowRight, Check } from 'lucide-react';

export function RegisterPage() {
  const [formData, setFormData] = useState({
    full_name: '',
    email: '',
    password: '',
    organization_name: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const { register } = useAuth();
  const navigate = useNavigate();

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await register({
        full_name: formData.full_name.trim() || undefined,
        email: formData.email.trim(),
        password: formData.password,
        organization_name: formData.organization_name.trim() || undefined,
      });
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Left Brand Panel (Desktop) */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between bg-slate-900 p-12 text-white">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-lg shadow-indigo-500/30">
            <Layers className="h-6 w-6" />
          </div>
          <span className="text-xl font-bold tracking-tight">RAGForge</span>
        </div>

        <div className="max-w-md space-y-5">
          <h2 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Get started with your enterprise workspace
          </h2>
          <p className="text-base text-slate-300 leading-relaxed">
            Register your administrator account to create isolated knowledge bases, invite team members, and prepare document collections for RAG search.
          </p>

          <div className="space-y-3 pt-3 border-t border-slate-800">
            {[
              'Automatic workspace setup with Owner permissions',
              'Isolated PostgreSQL & Qdrant tenant boundaries',
              'Role-based access control (Owner, Admin, Member)',
              'Independent RAG engine ready for Phase 4 ingestion',
            ].map((feature) => (
              <div key={feature} className="flex items-center gap-3 text-sm text-slate-300">
                <div className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400 flex-shrink-0">
                  <Check className="h-3.5 w-3.5" />
                </div>
                <span>{feature}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="text-xs text-slate-400">
          RAGForge Architecture v0.1 • Fast, Scalable & Auditable
        </div>
      </div>

      {/* Right Register Form */}
      <div className="flex flex-1 flex-col justify-center px-4 py-12 sm:px-6 lg:px-20 xl:px-24">
        <div className="mx-auto w-full max-w-sm">
          <div className="mb-6">
            <div className="flex items-center gap-2.5 lg:hidden mb-6">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
                <Layers className="h-5 w-5" />
              </div>
              <span className="text-lg font-bold text-slate-900">RAGForge</span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Create your account
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Start with an admin account and your company workspace.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && <ErrorAlert error={error} onDismiss={() => setError(null)} />}

            <Input
              label="Full Name"
              name="full_name"
              placeholder="Alice Johnson"
              value={formData.full_name}
              onChange={handleChange}
            />

            <Input
              label="Company / Workspace Name"
              name="organization_name"
              placeholder="Acme Analytics"
              helperText="Optional. A default workspace will be generated if empty."
              value={formData.organization_name}
              onChange={handleChange}
            />

            <Input
              label="Email Address"
              name="email"
              type="email"
              autoComplete="email"
              required
              placeholder="alice@acme.com"
              value={formData.email}
              onChange={handleChange}
            />

            <Input
              label="Password"
              name="password"
              type="password"
              autoComplete="new-password"
              required
              placeholder="At least 8 characters"
              value={formData.password}
              onChange={handleChange}
            />

            <div className="pt-2">
              <Button
                type="submit"
                loading={loading}
                className="w-full"
                size="lg"
                icon={ArrowRight}
              >
                Create Account
              </Button>
            </div>
          </form>

          <div className="mt-6 text-center text-sm text-slate-500">
            Already have an account?{' '}
            <Link
              to="/login"
              className="font-medium text-indigo-600 hover:text-indigo-500 hover:underline"
            >
              Sign in
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export default RegisterPage;

