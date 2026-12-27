export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg';

export interface UserProfile {
  user_id: string;
  address: string;
  city: string;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
  address_lat: number | null;
  address_lng: number | null;
  updated_at?: string;
}

export interface User {
  id: string;
  name: string;
  email: string;
  is_eval_user: boolean;
  profile: UserProfile;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  estimated_eta_minutes: number | null;
  is_compatible: boolean;
  incompatibility_reasons: string[];
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  potential_prompt_injection: boolean;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  within_open_hours: boolean;
  accepting_orders: boolean;
  price_band: number;
  distance_km: number | null;
  estimated_eta_minutes: number | null;
  used_default_city_coords: boolean;
  min_dish_price: number | null;
  max_dish_price: number | null;
  compatible_dish_count: number;
  matching_dishes: Dish[];
}

export interface RestaurantDetail extends Restaurant {
  dishes: Dish[];
  data_trust_notice: string;
  cross_contamination_disclaimer: string;
}

export interface CartRestaurantInfo {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  is_open: boolean;
  open_hours: string;
  within_open_hours: boolean;
  accepting_orders: boolean;
  rating: number;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  quantity: number;
  unit_price: number;
  price_snapshot: number;
  price_changed: boolean;
  line_total: number;
  prep_minutes: number;
}

export interface Cart {
  cart_id: string;
  user_id: string;
  restaurant: CartRestaurantInfo | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  total: number;
  distance_km: number | null;
  estimated_eta_minutes: number | null;
  used_default_city_coords: boolean;
  location_note: string | null;
  warnings: string[];
  cross_contamination_disclaimer: string;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant: CartRestaurantInfo;
  items: CartItem[];
  subtotal: number;
  total: number;
  currency: string;
  distance_km: number;
  eta_minutes: number;
  delivery_address: string;
  delivery_city: string;
  used_default_city_coords: boolean;
  location_note: string | null;
  budget: number | null;
  exceeds_budget: boolean;
  overage_amount: number;
  requires_high_value_reconfirm: boolean;
  high_value_threshold: number;
  high_value_warning: string | null;
  constraints_verified: string[];
  cross_contamination_disclaimer: string;
  status: string;
  message: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
}

export interface OrderStatusEvent {
  status: string;
  at: string;
  note: string;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  confirmation_id: string | null;
  status: 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED';
  subtotal_amount: number;
  total_amount: number;
  currency: string;
  eta_minutes: number;
  distance_km: number;
  delivery_address: string;
  delivery_city: string;
  used_default_city_coords: boolean;
  can_cancel: boolean;
  next_status: string | null;
  items: OrderItem[];
  status_history: OrderStatusEvent[];
  placed_at: string;
  updated_at: string;
  cancelled_at: string | null;
  cross_contamination_disclaimer: string;
}

export interface ToolTraceItem {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: 'ok' | 'error' | 'running';
  duration_ms: number;
  result_summary: unknown;
  error?: string | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  tool_traces?: ToolTraceItem[] | null;
  metadata_json?: {
    preview?: OrderPreview;
    order?: Order;
    llm_configured?: boolean;
  } | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  selected_restaurant_id: string | null;
  selected_dish_id: string | null;
  pending_confirmation_id: string | null;
  active_budget_limit: number | null;
  updated_at: string;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'] as const;
export const ALLERGENS = ['dairy', 'gluten', 'soy', 'peanut', 'tree_nut', 'egg', 'shellfish'] as const;
export const DIETS: { value: DietType; label: string }[] = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'nonveg', label: 'Non-Veg' },
];
