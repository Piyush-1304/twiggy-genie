import React, { useState } from 'react';
import { X, Zap } from 'lucide-react';
import { api } from '../api/client';
import { ALLERGENS, CITIES, DIETS, type DietType, type User } from '../types';
import { BrandMark } from './BrandMark';

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onAuthenticated: (token: string, user: User) => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({ open, onClose, onAuthenticated }) => {
  const [mode, setMode] = useState<'register' | 'login'>('register');
  const [name, setName] = useState('Aarav Sharma');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [city, setCity] = useState<string>('Bengaluru');
  const [diet, setDiet] = useState<DietType>('veg');
  const [allergens, setAllergens] = useState<string[]>(['peanut']);
  const [budget, setBudget] = useState('500');
  const [address, setAddress] = useState('Indiranagar, Bengaluru');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleQuickDemo = async () => {
    setBusy(true);
    setError(null);
    try {
      const evalResp = await api.createEvalToken({
        diet,
        allergens,
        city,
        budget: budget ? Number(budget) : null,
      });
      const profile = await api.getProfile(evalResp.token);
      onAuthenticated(evalResp.token, profile);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create isolated session.');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === 'login') {
        const res = await api.login({ email, password });
        onAuthenticated(res.access_token, res.user);
      } else {
        const res = await api.register({
          name,
          email,
          password,
          city,
          diet,
          allergens,
          address,
          default_budget: budget ? Number(budget) : null,
        });
        onAuthenticated(res.access_token, res.user);
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  const inputClass =
    'mt-1 w-full rounded-xl border border-line bg-canvas/80 px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-accent/65 focus:outline-none';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="relative max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-3xl border border-line bg-surface p-6 shadow-elevated animate-fade-up">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-ink-muted transition hover:bg-elevated hover:text-ink"
          aria-label="Close modal"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5">
          <BrandMark />
          <p className="mt-2 text-xs text-ink-secondary">
            Sign in or launch an isolated sandbox user with your dietary &amp; allergen guardrails.
          </p>
        </div>

        <div className="mb-4 flex rounded-xl border border-line-subtle bg-canvas/70 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`flex-1 rounded-lg py-2 transition ${
              mode === 'register'
                ? 'bg-elevated text-ink shadow-sm'
                : 'text-ink-muted hover:text-ink-secondary'
            }`}
          >
            Create Account
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`flex-1 rounded-lg py-2 transition ${
              mode === 'login'
                ? 'bg-elevated text-ink shadow-sm'
                : 'text-ink-muted hover:text-ink-secondary'
            }`}
          >
            Sign In
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-err/30 bg-err/10 px-3 py-2 text-xs text-err">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === 'register' && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block text-xs font-medium text-ink-secondary">
                Full Name
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                  className={inputClass}
                />
              </label>
              <label className="block text-xs font-medium text-ink-secondary">
                City
                <select value={city} onChange={(e) => setCity(e.target.value)} className={inputClass}>
                  {CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block text-xs font-medium text-ink-secondary">
              Email
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="you@example.com"
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-medium text-ink-secondary">
              Password
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={6}
                placeholder="••••••"
                className={inputClass}
              />
            </label>
          </div>

          {mode === 'register' && (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="block text-xs font-medium text-ink-secondary">
                  Dietary Preference
                  <select
                    value={diet}
                    onChange={(e) => setDiet(e.target.value as DietType)}
                    className={inputClass}
                  >
                    {DIETS.map((d) => (
                      <option key={d.value} value={d.value}>
                        {d.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-medium text-ink-secondary">
                  Default Budget (₹)
                  <input
                    type="number"
                    min="50"
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    className={inputClass}
                  />
                </label>
              </div>

              <div>
                <span className="block text-xs font-medium text-ink-secondary">
                  Allergens to Exclude
                </span>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {ALLERGENS.map((a) => {
                    const active = allergens.includes(a);
                    return (
                      <button
                        type="button"
                        key={a}
                        onClick={() => toggleAllergen(a)}
                        className={`rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize transition ${
                          active
                            ? 'bg-err/15 text-err ring-1 ring-err/40'
                            : 'bg-elevated text-ink-secondary hover:bg-card hover:text-ink'
                        }`}
                      >
                        {active ? `✕ ${a.replace('_', ' ')}` : a.replace('_', ' ')}
                      </button>
                    );
                  })}
                </div>
              </div>

              <label className="block text-xs font-medium text-ink-secondary">
                Delivery Address
                <input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  className={inputClass}
                />
              </label>
            </>
          )}

          <button
            type="submit"
            disabled={busy}
            className="mt-1 w-full rounded-xl bg-accent py-2.5 text-sm font-bold text-[#111218] shadow-glow transition hover:bg-accent-hover disabled:opacity-50"
          >
            {busy ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="mt-4 border-t border-line-subtle pt-4">
          <button
            type="button"
            disabled={busy}
            onClick={handleQuickDemo}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-accent/35 bg-accent/10 py-2.5 text-xs font-semibold text-accent-soft transition hover:bg-accent/20 disabled:opacity-50"
          >
            <Zap className="h-4 w-4 text-accent" />
            Instant Sandbox User via POST /api/eval/token ({city}, {diet})
          </button>
        </div>
      </div>
    </div>
  );
};
