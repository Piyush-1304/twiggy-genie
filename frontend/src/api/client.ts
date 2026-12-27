import type {
  Cart,
  ConversationDetail,
  ConversationSummary,
  Order,
  OrderPreview,
  Restaurant,
  RestaurantDetail,
  User,
} from '../types';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
export const MCP_ENDPOINT_URL = `${API_BASE_URL || window.location.origin}/mcp`;

class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, status: number, code = 'API_ERROR') {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  if (resp.status === 204) {
    return undefined as unknown as T;
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const errMsg = data?.error?.message || data?.detail || `Request failed (${resp.status})`;
    const errCode = data?.error?.code || 'API_ERROR';
    throw new ApiError(errMsg, resp.status, errCode);
  }
  return data as T;
}

export const api = {
  health: () =>
    request<{
      status: string;
      llm_configured: boolean;
      llm_provider: string;
      mcp_endpoint: string;
      dataset: { restaurants: number; dishes: number };
    }>('/health'),

  register: (payload: {
    name: string;
    email: string;
    password: string;
    city: string;
    diet: string;
    allergens: string[];
    address?: string;
    default_budget?: number | null;
  }) =>
    request<{ access_token: string; token_type: string; user: User }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<{ access_token: string; token_type: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  createEvalToken: (payload: {
    diet: string;
    allergens: string[];
    city: string;
    budget?: number | null;
  }) =>
    request<{ token: string; user_id: string; mcp_endpoint: string }>('/api/eval/token', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getProfile: (token: string) => request<User>('/api/profile', {}, token),

  updateProfile: (
    token: string,
    payload: Partial<{
      name: string;
      address: string;
      city: string;
      diet: string;
      allergens: string[];
      default_budget: number | null;
      address_lat: number | null;
      address_lng: number | null;
    }>
  ) =>
    request<User>(
      '/api/profile',
      {
        method: 'PUT',
        body: JSON.stringify(payload),
      },
      token
    ),

  searchRestaurants: (
    params: Record<string, string | number | boolean | undefined | null>,
    token?: string | null
  ) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        qs.set(k, String(v));
      }
    });
    return request<{
      total: number;
      items: Restaurant[];
      used_default_city_coords: boolean;
      location_note: string | null;
    }>(`/api/restaurants?${qs.toString()}`, {}, token);
  },

  getMenu: (restaurantId: string, token?: string | null) =>
    request<RestaurantDetail>(`/api/restaurants/${restaurantId}/menu`, {}, token),

  getCart: (token: string) => request<Cart>('/api/cart', {}, token),

  addToCart: (
    token: string,
    payload: {
      dish_id: string;
      quantity: number;
      mode?: 'increment' | 'set';
      clear_previous_restaurant?: boolean;
    }
  ) =>
    request<Cart>(
      '/api/cart/items',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      token
    ),

  updateCartItem: (token: string, itemId: string, quantity: number) =>
    request<Cart>(
      `/api/cart/items/${itemId}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ quantity }),
      },
      token
    ),

  removeCartItem: (token: string, itemId: string) =>
    request<Cart>(`/api/cart/items/${itemId}`, { method: 'DELETE' }, token),

  clearCart: (token: string) => request<Cart>('/api/cart', { method: 'DELETE' }, token),

  previewOrder: (token: string) =>
    request<OrderPreview>('/api/orders/preview', { method: 'POST' }, token),

  placeOrder: (token: string, confirmationId: string, confirmHighValue = false) =>
    request<Order>(
      '/api/orders',
      {
        method: 'POST',
        body: JSON.stringify({
          confirmation_id: confirmationId,
          confirm_high_value: confirmHighValue,
        }),
      },
      token
    ),

  listOrders: (token: string) =>
    request<{ total: number; items: Order[] }>('/api/orders', {}, token),

  cancelOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${orderId}/cancel`, { method: 'POST' }, token),

  advanceOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${orderId}/advance`, { method: 'POST' }, token),

  listConversations: (token: string) =>
    request<ConversationSummary[]>('/api/genie/conversations', {}, token),

  getConversation: (token: string, conversationId: string) =>
    request<ConversationDetail>(`/api/genie/conversations/${conversationId}`, {}, token),

  deleteConversation: (token: string, conversationId: string) =>
    request<void>(`/api/genie/conversations/${conversationId}`, { method: 'DELETE' }, token),

  async streamChat(
    token: string,
    payload: { message: string; conversation_id?: string | null },
    onEvent: (event: string, data: Record<string, unknown>) => void
  ): Promise<void> {
    const resp = await fetch(`${API_BASE_URL}/api/genie/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    if (!resp.ok || !resp.body) {
      const errData = await resp.json().catch(() => ({}));
      throw new ApiError(
        errData?.error?.message || `Streaming chat failed (${resp.status})`,
        resp.status
      );
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const chunks = buffer.split('\n\n');
      buffer = chunks.pop() || '';

      for (const chunk of chunks) {
        const lines = chunk.split('\n');
        let eventName = 'message';
        const dataLines: string[] = [];
        for (const line of lines) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (dataLines.length > 0) {
          try {
            const parsed = JSON.parse(dataLines.join('\n'));
            onEvent(eventName, parsed);
          } catch {
            // ignore malformed event chunk
          }
        }
      }
    }
  },
};

export { ApiError };
