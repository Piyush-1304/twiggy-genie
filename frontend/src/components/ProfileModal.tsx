import React, { useEffect, useState } from 'react';
import { Check, Copy, ShieldCheck, Terminal, X } from 'lucide-react';
import { MCP_ENDPOINT_URL, api } from '../api/client';
import { ALLERGENS, CITIES, DIETS, type DietType, type User } from '../types';

interface ProfileModalProps {
  open: boolean;
  onClose: () => void;
  token: string;
  user: User;
  onUpdated: (user: User) => void;
  onToast: (type: 'success' | 'error' | 'info' | 'warning', message: string) => void;
}

export const ProfileModal: React.FC<ProfileModalProps> = ({
  open,
  onClose,
  token,
  user,
  onUpdated,
  onToast,
}) => {
  const [name, setName] = useState(user.name);
  const [address, setAddress] = useState(user.profile.address);
  const [city, setCity] = useState(user.profile.city);
  const [diet, setDiet] = useState<DietType>(user.profile.diet);
  const [allergens, setAllergens] = useState<string[]>(user.profile.allergens);
  const [budget, setBudget] = useState(user.profile.default_budget?.toString() || '');
  const [lat, setLat] = useState(user.profile.address_lat?.toString() || '');
  const [lng, setLng] = useState(user.profile.address_lng?.toString() || '');
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    setName(user.name);
    setAddress(user.profile.address);
    setCity(user.profile.city);
    setDiet(user.profile.diet);
    setAllergens(user.profile.allergens);
    setBudget(user.profile.default_budget?.toString() || '');
    setLat(user.profile.address_lat?.toString() || '');
    setLng(user.profile.address_lng?.toString() || '');
  }, [user, open]);

  if (!open) return null;

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const copyText = (key: string, value: string, label: string) => {
    navigator.clipboard.writeText(value);
    setCopied(key);
    onToast('success', `${label} copied to clipboard.`);
    setTimeout(() => setCopied(null), 1800);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setErr(null);
    try {
      const updated = await api.updateProfile(token, {
        name,
        address,
        city,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
        address_lat: lat ? Number(lat) : null,
        address_lng: lng ? Number(lng) : null,
      });
      onUpdated(updated);
      onToast('success', 'Safety preferences updated.');
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  const claudeSnippet = JSON.stringify(
    {
      mcpServers: {
        'twiggy-genie': {
          url: MCP_ENDPOINT_URL,
          headers: {
            Authorization: `Bearer ${token}`,
          },
        },
      },
    },
    null,
    2
  );

  const inputClass =
    'mt-1 w-full rounded-xl border border-line bg-canvas/80 px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-accent/65 focus:outline-none';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="relative max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-line bg-surface p-6 shadow-elevated animate-fade-up">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-ink-muted transition hover:bg-elevated hover:text-ink"
          aria-label="Close profile modal"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-ok/15 text-ok ring-1 ring-ok/30">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-ink">Safety Profile &amp; MCP Key</h2>
            <p className="text-xs text-ink-muted">
              {user.email} {user.is_eval_user ? '· Isolated Sandbox User' : ''}
            </p>
          </div>
        </div>

        {err && (
          <div className="mb-3 rounded-xl border border-err/30 bg-err/10 px-3 py-2 text-xs text-err">
            {err}
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="text-xs font-medium text-ink-secondary">
              Name
              <input value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
            </label>
            <label className="text-xs font-medium text-ink-secondary">
              City
              <select value={city} onChange={(e) => setCity(e.target.value)} className={inputClass}>
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs font-medium text-ink-secondary">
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
            <label className="text-xs font-medium text-ink-secondary">
              Default Budget (₹)
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="No default limit"
                className={inputClass}
              />
            </label>
          </div>

          <label className="block text-xs font-medium text-ink-secondary">
            Delivery Address
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className={inputClass}
            />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-ink-secondary">
              Address Lat (optional)
              <input
                type="number"
                step="any"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                placeholder="12.9716"
                className={inputClass}
              />
            </label>
            <label className="text-xs font-medium text-ink-secondary">
              Address Lng (optional)
              <input
                type="number"
                step="any"
                value={lng}
                onChange={(e) => setLng(e.target.value)}
                placeholder="77.5946"
                className={inputClass}
              />
            </label>
          </div>

          <div>
            <span className="text-xs font-medium text-ink-secondary">
              Allergens to Strictly Exclude
            </span>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {ALLERGENS.map((a) => {
                const active = allergens.includes(a);
                return (
                  <button
                    type="button"
                    key={a}
                    onClick={() => toggleAllergen(a)}
                    className={`rounded-full px-3 py-1 text-xs font-semibold capitalize transition ${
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

          <button
            type="submit"
            disabled={saving}
            className="rounded-xl bg-accent px-5 py-2.5 text-xs font-bold text-[#111218] shadow-glow transition hover:bg-accent-hover disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </form>

        <div className="mt-6 space-y-3 border-t border-line-subtle pt-5">
          <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.14em] text-accent-soft">
            <Terminal className="h-4 w-4 text-accent" />
            External MCP Client Config (Cursor / Claude / Inspector)
          </div>

          <div className="rounded-2xl border border-line-subtle bg-elevated p-3.5 text-xs">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-semibold text-ink-secondary">Streamable HTTP URL</span>
              <button
                type="button"
                onClick={() => copyText('url', MCP_ENDPOINT_URL, 'MCP URL')}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-accent-soft hover:text-accent"
              >
                {copied === 'url' ? (
                  <Check className="h-3.5 w-3.5" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                {copied === 'url' ? 'Copied' : 'Copy'}
              </button>
            </div>
            <code className="block break-all rounded-lg bg-canvas px-2.5 py-1.5 font-mono text-[11px] text-ink">
              {MCP_ENDPOINT_URL}
            </code>
          </div>

          <div className="rounded-2xl border border-line-subtle bg-elevated p-3.5 text-xs">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-semibold text-ink-secondary">Client JSON Snippet</span>
              <button
                type="button"
                onClick={() => copyText('json', claudeSnippet, 'MCP config JSON')}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-accent-soft hover:text-accent"
              >
                {copied === 'json' ? (
                  <Check className="h-3.5 w-3.5" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                {copied === 'json' ? 'Copied' : 'Copy JSON'}
              </button>
            </div>
            <pre className="max-h-40 overflow-auto rounded-lg bg-[#0B0C10] p-3 font-mono text-[10px] text-[#D5D7E0]">
              {claudeSnippet}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
};
