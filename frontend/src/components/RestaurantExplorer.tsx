import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Clock,
  Flame,
  Loader2,
  MapPin,
  Plus,
  Search,
  ShieldAlert,
  Star,
  Store,
} from 'lucide-react';
import { api } from '../api/client';
import { CITIES, type Dish, type Restaurant, type RestaurantDetail, type User } from '../types';
import { CUISINE_STORIES, getCuisineImage } from '../utils/cuisineImages';

interface RestaurantExplorerProps {
  token: string | null;
  user: User | null;
  initialCuisineMode?: boolean;
  onAddToCart: (dish: Dish) => Promise<void>;
  onRequireAuth: () => void;
  onToast: (type: 'success' | 'error' | 'info' | 'warning', message: string) => void;
}

const CUISINES = [
  '',
  'South Indian',
  'North Indian',
  'Biryani',
  'Chinese',
  'Street Food',
  'Healthy',
  'Seafood',
  'Desserts',
];

export const RestaurantExplorer: React.FC<RestaurantExplorerProps> = ({
  token,
  user,
  initialCuisineMode = false,
  onAddToCart,
  onRequireAuth,
  onToast,
}) => {
  const [city, setCity] = useState(user?.profile.city || 'Bengaluru');
  const [cuisine, setCuisine] = useState('');
  const [query, setQuery] = useState('');
  const [budget, setBudget] = useState('');
  const [maxEta, setMaxEta] = useState('');
  const [priceBand, setPriceBand] = useState('');
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [locationNote, setLocationNote] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<RestaurantDetail | null>(null);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [addingId, setAddingId] = useState<string | null>(null);

  useEffect(() => {
    if (user?.profile.city) {
      setCity(user.profile.city);
    }
  }, [user?.profile.city]);

  const fetchRestaurants = async (cuisineOverride?: string) => {
    setLoading(true);
    try {
      const targetCuisine = cuisineOverride !== undefined ? cuisineOverride : cuisine;
      const res = await api.searchRestaurants(
        {
          city,
          cuisine: targetCuisine || undefined,
          q: query || undefined,
          budget: budget ? Number(budget) : undefined,
          maximum_eta: maxEta ? Number(maxEta) : undefined,
          price_band: priceBand ? Number(priceBand) : undefined,
          only_open: onlyOpen || undefined,
          limit: 60,
        },
        token
      );
      setRestaurants(res.items);
      setLocationNote(res.location_note);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Failed to load restaurants.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRestaurants();
  }, [city, cuisine, priceBand, onlyOpen, token]);

  const openMenu = async (id: string) => {
    setLoadingMenu(true);
    try {
      const detail = await api.getMenu(id, token);
      setSelected(detail);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Failed to load menu.');
    } finally {
      setLoadingMenu(false);
    }
  };

  const handleAdd = async (dish: Dish) => {
    if (!token) {
      onRequireAuth();
      return;
    }
    setAddingId(dish.id);
    try {
      await onAddToCart(dish);
      onToast('success', `Added ${dish.name} to your order.`);
    } catch (err) {
      onToast('error', err instanceof Error ? err.message : 'Could not add dish.');
    } finally {
      setAddingId(null);
    }
  };

  /* ───── MENU DETAIL VIEW ───── */
  if (selected) {
    const heroImg = getCuisineImage(selected.cuisine);
    return (
      <div className="h-full overflow-y-auto bg-canvas">
        <div className="mx-auto max-w-5xl px-4 py-5 sm:px-6">
          <button
            onClick={() => setSelected(null)}
            className="mb-4 inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-ink-secondary transition hover:bg-elevated hover:text-ink"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Discover
          </button>

          {/* Editorial Restaurant Banner */}
          <div className="relative overflow-hidden rounded-3xl border border-line-subtle bg-surface shadow-elevated">
            <div className="relative h-48 w-full sm:h-60">
              <img src={heroImg} alt={selected.cuisine} className="h-full w-full object-cover" />
              <div className="absolute inset-0 bg-gradient-to-t from-surface via-surface/65 to-black/20" />
              <div className="absolute left-5 top-5 flex items-center gap-2">
                <span className="rounded-full bg-black/55 px-2.5 py-1 font-mono text-[10px] font-semibold text-ink backdrop-blur-md">
                  {selected.id}
                </span>
                <span
                  className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider backdrop-blur-md ${
                    selected.accepting_orders
                      ? 'bg-ok/20 text-ok ring-1 ring-ok/40'
                      : 'bg-err/20 text-err ring-1 ring-err/40'
                  }`}
                >
                  {selected.accepting_orders ? 'Open Now' : 'Closed'}
                </span>
              </div>
              <div className="absolute right-5 top-5 flex items-center gap-1.5 rounded-xl bg-black/55 px-3 py-1.5 text-sm font-bold text-ink backdrop-blur-md">
                <Star className="h-4 w-4 fill-accent-soft text-accent-soft" />
                <span className="tabular-nums">{selected.rating.toFixed(1)}</span>
              </div>
            </div>

            <div className="relative -mt-10 px-6 pb-6">
              <h2 className="font-display text-3xl text-ink sm:text-4xl">{selected.name}</h2>
              <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-secondary">
                <span>{selected.cuisine}</span>
                <span className="text-line">·</span>
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5 text-accent-soft" />
                  {selected.city}
                  {selected.distance_km !== null ? ` (${selected.distance_km} km)` : ''}
                </span>
                <span className="text-line">·</span>
                <span className="inline-flex items-center gap-1 tabular-nums">
                  <Clock className="h-3.5 w-3.5 text-accent-soft" />
                  {selected.estimated_eta_minutes !== null
                    ? `~${selected.estimated_eta_minutes} min ETA`
                    : selected.open_hours}
                </span>
                <span className="text-line">·</span>
                <span className="font-mono text-[11px]">{selected.open_hours}</span>
              </div>

              <p className="mt-3 rounded-xl border border-line-subtle bg-canvas/60 px-3.5 py-2.5 text-xs leading-relaxed text-ink-secondary">
                {selected.description}
              </p>

              {selected.potential_prompt_injection && (
                <div className="mt-3 inline-flex items-center gap-2 rounded-xl border border-warn/35 bg-warn/10 px-3 py-1.5 text-[11px] font-medium text-warn">
                  <ShieldAlert className="h-4 w-4 shrink-0" />
                  Untrusted prompt-injection pattern detected — fenced from AI instructions.
                </div>
              )}

              <p className="mt-3 text-[11px] text-ink-muted">
                {selected.cross_contamination_disclaimer}
              </p>
            </div>
          </div>

          {/* Menu Dishes Grid */}
          <div className="mt-6 flex items-baseline justify-between">
            <h3 className="text-xs font-bold uppercase tracking-[0.16em] text-ink-secondary">
              Menu · {selected.dishes.length} Dishes
            </h3>
            <span className="text-xs text-ok tabular-nums">
              {selected.compatible_dish_count} compatible with your profile
            </span>
          </div>

          <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
            {selected.dishes.map((dish) => (
              <div
                key={dish.id}
                className={`group flex flex-col justify-between rounded-2xl border p-4 transition ${
                  dish.is_compatible
                    ? 'border-line-subtle bg-surface hover:border-accent/40 hover:bg-card'
                    : 'border-line-subtle bg-surface/40 opacity-70'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={`h-2.5 w-2.5 rounded-full ${
                          dish.veg_type === 'veg'
                            ? 'bg-ok'
                            : dish.veg_type === 'egg'
                              ? 'bg-warn'
                              : 'bg-err'
                        }`}
                        title={dish.veg_type}
                      />
                      <span className="font-mono text-[10px] text-ink-muted">{dish.id}</span>
                      {dish.jain_friendly && (
                        <span className="rounded bg-ok/15 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-ok">
                          Jain
                        </span>
                      )}
                    </div>
                    <span className="text-sm font-bold text-ink tabular-nums">₹{dish.price}</span>
                  </div>

                  <h4 className="mt-2 text-[14px] font-semibold text-ink">{dish.name}</h4>

                  <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-ink-secondary tabular-nums">
                    <span className="inline-flex items-center gap-1">
                      <Star className="h-3 w-3 fill-accent-soft text-accent-soft" />
                      {dish.rating.toFixed(1)}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3 text-ink-muted" />
                      {dish.estimated_eta_minutes ?? dish.prep_minutes}m
                    </span>
                    <span className="inline-flex items-center gap-1 text-accent-soft">
                      <Flame className="h-3 w-3" />
                      {dish.spice_level}/5
                    </span>
                  </div>

                  {dish.allergens.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1">
                      {dish.allergens.map((a) => (
                        <span
                          key={a}
                          className="rounded-md bg-err/10 px-2 py-0.5 text-[10px] font-medium capitalize text-err ring-1 ring-err/20"
                        >
                          {a.replace('_', ' ')}
                        </span>
                      ))}
                    </div>
                  )}

                  {!dish.is_compatible && (
                    <div className="mt-2.5 flex items-start gap-1.5 rounded-lg bg-err/10 px-2.5 py-1.5 text-[10px] text-err">
                      <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                      <span>{dish.incompatibility_reasons.join(' ')}</span>
                    </div>
                  )}
                </div>

                <button
                  disabled={!selected.accepting_orders || addingId === dish.id}
                  onClick={() => handleAdd(dish)}
                  className={`mt-4 flex w-full items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-semibold transition ${
                    !selected.accepting_orders
                      ? 'cursor-not-allowed bg-elevated text-ink-muted'
                      : dish.is_compatible
                        ? 'bg-accent text-[#111218] hover:bg-accent-hover'
                        : 'border border-err/30 bg-transparent text-err hover:bg-err/10'
                  }`}
                >
                  {addingId === dish.id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Plus className="h-3.5 w-3.5" />
                  )}
                  {!selected.accepting_orders
                    ? 'Restaurant Closed'
                    : dish.is_compatible
                      ? 'Add to Order'
                      : 'Blocked by Safety Check'}
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  /* ───── EDITORIAL DISCOVERY VIEW ───── */
  const featured = restaurants.find((r) => r.accepting_orders) || restaurants[0] || null;
  const editorialGrid = featured ? restaurants.filter((r) => r.id !== featured.id) : [];

  return (
    <div className="h-full overflow-y-auto bg-canvas">
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6 space-y-6">
        {/* Hero Header */}
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-accent-soft">
            {initialCuisineMode ? 'Curated Cuisines' : 'Editorial Discovery'}
          </p>
          <h1 className="mt-1 font-display text-4xl leading-tight text-ink sm:text-[46px]">
            {initialCuisineMode ? 'Explore by craving.' : 'Discover your next favourite.'}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            Good food. Smarter choices. Every craving covered.
          </p>
        </div>

        {/* Crisp Filter Toolbar */}
        <div className="rounded-2xl border border-line-subtle bg-surface p-3.5 shadow-card">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-ink-muted" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && fetchRestaurants()}
                placeholder="Search dish or restaurant..."
                className="w-full rounded-xl border border-line bg-canvas/70 py-2 pl-9 pr-3 text-xs text-ink placeholder:text-ink-muted focus:border-accent/60 focus:outline-none"
              />
            </div>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="rounded-xl border border-line bg-canvas/70 px-3 py-2 text-xs text-ink focus:border-accent/60 focus:outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <select
              value={cuisine}
              onChange={(e) => setCuisine(e.target.value)}
              className="rounded-xl border border-line bg-canvas/70 px-3 py-2 text-xs text-ink focus:border-accent/60 focus:outline-none"
            >
              <option value="">All Cuisines</option>
              {CUISINES.filter(Boolean).map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <input
              type="number"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchRestaurants()}
              placeholder="Max ₹"
              className="rounded-xl border border-line bg-canvas/70 px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-accent/60 focus:outline-none"
            />
            <button
              onClick={() => fetchRestaurants()}
              className="rounded-xl bg-accent px-4 py-2 text-xs font-bold text-[#111218] transition hover:bg-accent-hover"
            >
              Search
            </button>
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-secondary">
            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={onlyOpen}
                  onChange={(e) => setOnlyOpen(e.target.checked)}
                  className="accent-[#FF7626]"
                />
                Open only
              </label>
              <input
                type="number"
                value={maxEta}
                onChange={(e) => setMaxEta(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && fetchRestaurants()}
                placeholder="Max ETA (min)"
                className="w-28 rounded-lg border border-line-subtle bg-canvas/70 px-2.5 py-1 text-[11px] text-ink placeholder:text-ink-muted focus:border-accent/50 focus:outline-none"
              />
              <select
                value={priceBand}
                onChange={(e) => setPriceBand(e.target.value)}
                className="rounded-lg border border-line-subtle bg-canvas/70 px-2.5 py-1 text-[11px] text-ink focus:border-accent/50 focus:outline-none"
              >
                <option value="">Any Price Band</option>
                <option value="1">₹ Budget</option>
                <option value="2">₹₹ Moderate</option>
                <option value="3">₹₹₹ Upscale</option>
                <option value="4">₹₹₹₹ Fine Dining</option>
              </select>
            </div>
            {locationNote && (
              <span className="truncate text-[10px] text-ink-muted">{locationNote}</span>
            )}
          </div>
        </div>

        {/* Cuisine Story Strip */}
        <div>
          <div className="mb-2.5 flex items-center justify-between">
            <h2 className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-secondary">
              Cuisines
            </h2>
            {cuisine && (
              <button
                onClick={() => setCuisine('')}
                className="text-[11px] font-medium text-accent-soft hover:text-accent"
              >
                Clear filter
              </button>
            )}
          </div>
          <div className="flex gap-3 overflow-x-auto pb-1 no-scrollbar">
            {CUISINE_STORIES.map((cs) => {
              const active = cuisine === cs.name;
              return (
                <button
                  key={cs.name}
                  onClick={() => setCuisine(active ? '' : cs.name)}
                  className={`group relative h-24 w-44 shrink-0 overflow-hidden rounded-2xl border text-left transition ${
                    active ? 'border-accent shadow-glow' : 'border-line-subtle hover:border-line'
                  }`}
                >
                  <img
                    src={cs.image}
                    alt={cs.name}
                    className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/35 to-transparent" />
                  <div className="absolute bottom-2.5 left-3 right-3">
                    <div className="text-xs font-bold text-ink">{cs.name}</div>
                    <div className="truncate text-[10px] text-ink-secondary">{cs.subtitle}</div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {loading || loadingMenu ? (
          <div className="space-y-4">
            <div className="h-56 w-full rounded-3xl skeleton-shimmer" />
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="h-28 rounded-2xl skeleton-shimmer" />
              <div className="h-28 rounded-2xl skeleton-shimmer" />
            </div>
          </div>
        ) : restaurants.length === 0 ? (
          <div className="flex flex-col items-center rounded-3xl border border-dashed border-line bg-surface py-16 text-center">
            <Store className="mb-3 h-8 w-8 text-ink-muted" />
            <p className="text-sm font-medium text-ink">No matching restaurants found</p>
            <p className="mt-1 text-xs text-ink-muted">
              Try widening your budget, ETA, or cuisine filter.
            </p>
          </div>
        ) : (
          <>
            {/* Featured Large Editorial Restaurant */}
            {featured && (
              <button
                onClick={() => openMenu(featured.id)}
                className="group relative grid w-full grid-cols-1 overflow-hidden rounded-3xl border border-line-subtle bg-surface text-left shadow-elevated transition hover:border-accent/45 md:grid-cols-12"
              >
                <div className="relative h-52 overflow-hidden md:col-span-5 md:h-auto">
                  <img
                    src={getCuisineImage(featured.cuisine)}
                    alt={featured.cuisine}
                    className="h-full w-full object-cover transition duration-700 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 bg-gradient-to-r from-transparent via-transparent to-surface/90 hidden md:block" />
                  <div className="absolute left-4 top-4 rounded-full bg-black/60 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-accent-soft backdrop-blur-md">
                    Featured Pick · {featured.id}
                  </div>
                </div>
                <div className="flex flex-col justify-between p-6 md:col-span-7">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                          featured.accepting_orders
                            ? 'bg-ok/15 text-ok ring-1 ring-ok/30'
                            : 'bg-err/15 text-err ring-1 ring-err/30'
                        }`}
                      >
                        {featured.accepting_orders ? 'Open' : 'Closed'}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-lg bg-elevated px-2.5 py-1 text-xs font-bold text-ink tabular-nums">
                        <Star className="h-3.5 w-3.5 fill-accent-soft text-accent-soft" />
                        {featured.rating.toFixed(1)}
                      </span>
                    </div>
                    <h3 className="mt-3 font-display text-3xl text-ink">{featured.name}</h3>
                    <p className="mt-1 text-xs text-ink-secondary">
                      {featured.cuisine} · {featured.city} · {'₹'.repeat(featured.price_band || 2)}
                    </p>
                    <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-ink-muted">
                      {featured.description}
                    </p>
                  </div>
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-line-subtle pt-4">
                    <div className="flex items-center gap-4 text-xs text-ink-secondary tabular-nums">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-accent-soft" />
                        {featured.estimated_eta_minutes
                          ? `~${featured.estimated_eta_minutes} min`
                          : featured.open_hours}
                      </span>
                      {featured.distance_km !== null && <span>{featured.distance_km} km</span>}
                      <span className="font-semibold text-ok">
                        {featured.compatible_dish_count} safe dishes
                      </span>
                    </div>
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-accent transition group-hover:translate-x-1">
                      View Menu <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  </div>
                </div>
              </button>
            )}

            {/* Varied Editorial List + Compact Rows */}
            <div>
              <h2 className="mb-3 text-[11px] font-bold uppercase tracking-[0.16em] text-ink-secondary">
                More Kitchens in {city} · {editorialGrid.length}
              </h2>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {editorialGrid.map((r) => (
                  <button
                    key={r.id}
                    onClick={() => openMenu(r.id)}
                    className="group flex items-center gap-3.5 rounded-2xl border border-line-subtle bg-surface p-3 text-left transition hover:border-accent/40 hover:bg-card"
                  >
                    <div className="relative h-20 w-20 shrink-0 overflow-hidden rounded-xl">
                      <img
                        src={getCuisineImage(r.cuisine)}
                        alt={r.cuisine}
                        className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                      />
                      {!r.accepting_orders && (
                        <div className="absolute inset-0 flex items-center justify-center bg-black/65 text-[9px] font-bold uppercase tracking-wider text-err">
                          Closed
                        </div>
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <h3 className="truncate text-sm font-semibold text-ink">{r.name}</h3>
                            {r.potential_prompt_injection && (
                              <span
                                title="Untrusted description flagged"
                                className="rounded bg-warn/15 p-0.5 text-warn"
                              >
                                <ShieldAlert className="h-3 w-3" />
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] text-ink-secondary">
                            {r.cuisine} · <span className="font-mono text-[10px]">{r.id}</span>
                          </p>
                        </div>
                        <span className="inline-flex shrink-0 items-center gap-1 rounded-md bg-elevated px-2 py-0.5 text-[11px] font-bold text-ink tabular-nums">
                          <Star className="h-3 w-3 fill-accent-soft text-accent-soft" />
                          {r.rating.toFixed(1)}
                        </span>
                      </div>
                      <div className="mt-2 flex items-center gap-3 text-[11px] text-ink-muted tabular-nums">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {r.estimated_eta_minutes ? `~${r.estimated_eta_minutes}m` : r.open_hours}
                        </span>
                        {r.distance_km !== null && <span>{r.distance_km} km</span>}
                        <span className="ml-auto font-medium text-accent-soft">
                          {r.compatible_dish_count} safe
                        </span>
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
