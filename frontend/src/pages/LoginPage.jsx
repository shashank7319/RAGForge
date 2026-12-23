import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import Input from '../components/common/Input';
import Button from '../components/common/Button';
import ErrorAlert from '../components/common/ErrorAlert';
import { Layers, ArrowRight, ShieldCheck, Database, Zap } from 'lucide-react';

export function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const from = location.state?.from?.pathname || '/dashboard';

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password) return;

    setLoading(true);
    setError(null);

    try {
      await login(email, password);
      navigate(from, { replace: true });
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
          <div>
            <span className="text-xl font-bold tracking-tight">RAGForge</span>
            <span className="ml-2 rounded bg-indigo-500/20 px-2 py-0.5 text-xs font-semibold text-indigo-400">
              Enterprise RAG
            </span>
          </div>
        </div>

        <div className="max-w-md space-y-6">
          <h2 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            Intelligent Multi-Tenant RAG-as-a-Service
          </h2>
          <p className="text-base text-slate-300 leading-relaxed">
            Transform large document collections into evidence-backed knowledge bases with query-based adaptive retrieval, hybrid search, and deterministic multi-tenant isolation.
          </p>

          <div className="space-y-3 pt-4 border-t border-slate-800">
            <div className="flex items-center gap-3 text-sm text-slate-300">
              <ShieldCheck className="h-5 w-5 text-emerald-400" />
              <span>Strict server-side organization boundary enforcement</span>
            </div>
            <div className="flex items-center gap-3 text-sm text-slate-300">
              <Database className="h-5 w-5 text-indigo-400" />
              <span>Hybrid retrieval: BGE embeddings + BM25 + Qdrant</span>
            </div>
            <div className="flex items-center gap-3 text-sm text-slate-300">
              <Zap className="h-5 w-5 text-amber-400" />
              <span>TenderLens: Government tender & compliance intelligence</span>
            </div>
          </div>
        </div>

        <div className="text-xs text-slate-400">
          RAGForge Architecture v0.1 • Fast, Scalable & Auditable
        </div>
      </div>

      {/* Right Login Form */}
      <div className="flex flex-1 flex-col justify-center px-4 py-12 sm:px-6 lg:px-20 xl:px-24">
        <div className="mx-auto w-full max-w-sm">
          <div className="mb-8">
            <div className="flex items-center gap-2.5 lg:hidden mb-6">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
                <Layers className="h-5 w-5" />
              </div>
              <span className="text-lg font-bold text-slate-900">RAGForge</span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Sign in to your account
            </h1>
            <p className="mt-2 text-sm text-slate-600">
              Enter your credentials to access your organization workspaces.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && <ErrorAlert error={error} onDismiss={() => setError(null)} />}

            <Input
              label="Email Address"
              name="email"
              type="email"
              autoComplete="email"
              required
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />

            <Input
              label="Password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              placeholder="••••••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />

            <div className="pt-2">
              <Button
                type="submit"
                loading={loading}
                className="w-full"
                size="lg"
                icon={ArrowRight}
              >
                Sign In
              </Button>
            </div>
          </form>

          <div className="mt-6 text-center text-sm text-slate-500">
            Don't have an account yet?{' '}
            <Link
              to="/register"
              className="font-medium text-indigo-600 hover:text-indigo-500 hover:underline"
            >
              Create workspace
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export default LoginPage;

