import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import type { User } from '../types';

export interface SystemHealth {
  backendOnline: boolean;
  mcpEndpoint: string | null;
  llmConfigured: boolean;
  llmProvider: string;
  restaurantsCount: number;
  dishesCount: number;
  lastChecked: Date | null;
}

interface AuthContextValue {
  token: string | null;
  user: User | null;
  loading: boolean;
  llmConfigured: boolean;
  health: SystemHealth;
  setSession: (token: string, user: User) => void;
  refreshUser: () => Promise<void>;
  refreshHealth: () => Promise<void>;
  logout: () => void;
}

const TOKEN_KEY = 'twiggy_genie_token';
const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [health, setHealth] = useState<SystemHealth>({
    backendOnline: false,
    mcpEndpoint: null,
    llmConfigured: false,
    llmProvider: 'gemini',
    restaurantsCount: 0,
    dishesCount: 0,
    lastChecked: null,
  });

  const setSession = useCallback((newToken: string, newUser: User) => {
    localStorage.setItem(TOKEN_KEY, newToken);
    setToken(newToken);
    setUser(newUser);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth({
        backendOnline: h.status === 'ok',
        mcpEndpoint: h.mcp_endpoint || '/mcp',
        llmConfigured: Boolean(h.llm_configured),
        llmProvider: h.llm_provider || 'gemini',
        restaurantsCount: h.dataset?.restaurants || 0,
        dishesCount: h.dataset?.dishes || 0,
        lastChecked: new Date(),
      });
    } catch {
      setHealth((prev) => ({
        ...prev,
        backendOnline: false,
        llmConfigured: false,
        lastChecked: new Date(),
      }));
    }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!token) return;
    try {
      const profile = await api.getProfile(token);
      setUser(profile);
    } catch {
      logout();
    }
  }, [token, logout]);

  useEffect(() => {
    let active = true;
    (async () => {
      await refreshHealth();
      if (token) {
        try {
          const u = await api.getProfile(token);
          if (active) setUser(u);
        } catch {
          if (active) logout();
        }
      }
      if (active) setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [token, logout, refreshHealth]);

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        loading,
        llmConfigured: health.llmConfigured,
        health,
        setSession,
        refreshUser,
        refreshHealth,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
