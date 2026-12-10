import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Navigate, useLocation } from 'react-router-dom';
import { api, setAccessToken } from './api';
import type { User } from './types';
import { useToast } from '../components/UI';

interface Auth { user: User | null; login: (username: string, password: string) => Promise<void>; logout: () => void }
const AuthContext = createContext<Auth | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null); const client = useQueryClient(); const toast = useToast();
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const logout = useCallback(() => { if (timer.current) clearTimeout(timer.current); setAccessToken(null); setUser(null); client.clear(); }, [client]);
  useEffect(() => { function expired() { logout(); toast('Сессия аяқталды. Қайта кіріңіз.', 'error'); } window.addEventListener('cinematch:expired', expired); return () => window.removeEventListener('cinematch:expired', expired); }, [logout, toast]);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  async function login(username: string, password: string) {
    const token = await api.login(username, password); setAccessToken(token.access_token);
    try { const me = await api.me(); client.clear(); setUser(me); if (timer.current) clearTimeout(timer.current); timer.current = setTimeout(() => window.dispatchEvent(new Event('cinematch:expired')), token.expires_in * 1000); }
    catch (error) { setAccessToken(null); throw error; }
  }
  // JWT exists only in memory; refresh/reopening the tab requires login, no fake refresh flow.
  return <AuthContext.Provider value={{ user, login, logout }}>{children}</AuthContext.Provider>;
}
export function useAuth() { const value = useContext(AuthContext); if (!value) throw new Error('AuthProvider missing'); return value; }
export function Protected({ children }: { children: ReactNode }) { const { user } = useAuth(); const location = useLocation(); return user ? children : <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />; }
