import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, clearAuthTokens, getRefreshToken, getToken, setRefreshToken, setToken } from '../lib/api';
import { NotificationItem, User, Workspace } from '../types';

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  notifications: NotificationItem[];
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    company_name: string;
    industry: string;
    job_title: string;
    load_demo_data: boolean;
  }) => Promise<void>;
  logout: () => void;
  selectWorkspace: (id: number) => void;
  refreshSession: () => Promise<void>;
  refreshNotifications: () => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<number | null>(() => {
    const raw = localStorage.getItem('marketmind_ws_id');
    return raw ? Number(raw) : null;
  });
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);

  const activeWorkspace =
    workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  const refreshNotifications = useCallback(async (wsIdOverride?: number) => {
    const targetId = wsIdOverride ?? activeWorkspace?.id;
    if (!targetId || !getToken()) return;
    try {
      const list = await apiRequest<NotificationItem[]>(
        `/api/workspace/notifications?workspace_id=${targetId}`
      );
      setNotifications(list);
    } catch {
      // ignore silent poll failure
    }
  }, [activeWorkspace?.id]);

  const refreshSession = useCallback(async () => {
    if (!getToken()) {
      setUser(null);
      setWorkspaces([]);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: User; workspaces: Workspace[] }>('/api/auth/me');
      setUser(data.user);
      setWorkspaces(data.workspaces);
      if (data.workspaces.length > 0) {
        setActiveWorkspaceId((prev) => {
          const valid = data.workspaces.some((w) => w.id === prev);
          const next = valid ? prev! : data.workspaces[0].id;
          localStorage.setItem('marketmind_ws_id', String(next));
          return next;
        });
      }
    } catch {
      clearAuthTokens();
      setUser(null);
      setWorkspaces([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  useEffect(() => {
    if (activeWorkspace?.id) {
      refreshNotifications(activeWorkspace.id);
    }
  }, [activeWorkspace?.id, refreshNotifications]);

  const login = async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token?: string;
      user: User;
      workspaces: Workspace[];
    }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(data.access_token);
    if (data.refresh_token) setRefreshToken(data.refresh_token);
    setUser(data.user);
    setWorkspaces(data.workspaces);
    const wsId = data.workspaces[0]?.id ?? null;
    setActiveWorkspaceId(wsId);
    if (wsId) localStorage.setItem('marketmind_ws_id', String(wsId));
  };

  const register = async (payload: {
    full_name: string;
    email: string;
    password: string;
    company_name: string;
    industry: string;
    job_title: string;
    load_demo_data: boolean;
  }) => {
    const data = await apiRequest<{
      access_token: string;
      refresh_token?: string;
      user: User;
      workspaces: Workspace[];
    }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setToken(data.access_token);
    if (data.refresh_token) setRefreshToken(data.refresh_token);
    setUser(data.user);
    setWorkspaces(data.workspaces);
    const wsId = data.workspaces[0]?.id ?? null;
    setActiveWorkspaceId(wsId);
    if (wsId) localStorage.setItem('marketmind_ws_id', String(wsId));
  };

  const logout = () => {
    const tok = getToken();
    const refresh = getRefreshToken();
    if (tok || refresh) {
      fetch('/api/auth/logout', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
        },
        body: JSON.stringify({ refresh_token: refresh }),
      }).catch(() => {});
    }
    clearAuthTokens();
    setUser(null);
    setWorkspaces([]);
    setNotifications([]);
    localStorage.removeItem('marketmind_ws_id');
  };

  const selectWorkspace = (id: number) => {
    setActiveWorkspaceId(id);
    localStorage.setItem('marketmind_ws_id', String(id));
  };

  const markAllNotificationsRead = async () => {
    if (!activeWorkspace) return;
    await apiRequest(`/api/workspace/notifications/read-all?workspace_id=${activeWorkspace.id}`, {
      method: 'POST',
    });
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        notifications,
        loading,
        login,
        register,
        logout,
        selectWorkspace,
        refreshSession,
        refreshNotifications,
        markAllNotificationsRead,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
