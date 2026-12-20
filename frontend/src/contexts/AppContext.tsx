import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../services/api';
import type { HealthStatus } from '../types';

export type Theme = 'dark' | 'light';
export type ToastKind = 'success' | 'warning' | 'error' | 'info';

interface Toast {
  id: number;
  message: string;
  kind: ToastKind;
}

interface AppContextValue {
  theme: Theme;
  toggleTheme: () => void;
  familyMode: boolean;
  toggleFamilyMode: () => void;
  language: 'en' | 'kn' | 'hi';
  setLanguage: (lang: 'en' | 'kn' | 'hi') => void;
  health: HealthStatus | null;
  refreshHealth: () => Promise<void>;
  notify: (message: string, kind?: ToastKind) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { i18n } = useTranslation();

  const [theme, setTheme] = useState<Theme>(() => {
    try {
      const s = localStorage.getItem('cybershield_theme');
      return s === 'light' ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  });

  const [familyMode, setFamilyMode] = useState<boolean>(() => {
    try {
      return localStorage.getItem('cybershield_family_mode') === 'true';
    } catch {
      return false;
    }
  });

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const language = (['en', 'kn', 'hi'].includes(i18n.language) ? i18n.language : 'en') as 'en' | 'kn' | 'hi';

  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove('dark', 'light');
    root.classList.add(theme);
    try {
      localStorage.setItem('cybershield_theme', theme);
    } catch {
      /* ignore */
    }
  }, [theme]);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('family-mode', familyMode);
    try {
      localStorage.setItem('cybershield_family_mode', String(familyMode));
    } catch {
      /* ignore */
    }
  }, [familyMode]);

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const refreshHealth = useCallback(async () => {
    try {
      const data = await api.health();
      setHealth(data);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const toggleFamilyMode = useCallback(() => {
    setFamilyMode((prev) => !prev);
  }, []);

  const setLanguage = useCallback(
    (lang: 'en' | 'kn' | 'hi') => {
      i18n.changeLanguage(lang);
      try {
        localStorage.setItem('cybershield_lang', lang);
      } catch {
        /* ignore */
      }
    },
    [i18n],
  );

  const notify = useCallback((message: string, kind: ToastKind = 'info') => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-3), { id, message, kind }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const toastStyles: Record<ToastKind, string> = {
    success: 'border-cs-success/40 bg-cs-card text-cs-text',
    warning: 'border-cs-warning/40 bg-cs-card text-cs-text',
    error: 'border-cs-danger/40 bg-cs-card text-cs-text',
    info: 'border-cs-accent/40 bg-cs-card text-cs-text',
  };

  return (
    <AppContext.Provider
      value={{
        theme,
        toggleTheme,
        familyMode,
        toggleFamilyMode,
        language,
        setLanguage,
        health,
        refreshHealth,
        notify,
      }}
    >
      {children}
      {/* Accessible Toast Stack */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-20 left-4 right-4 z-50 flex flex-col items-end gap-2 sm:left-auto sm:right-6 sm:w-96"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto w-full rounded-xl border px-4 py-3 text-sm font-medium shadow-card ${toastStyles[toast.kind]}`}
          >
            {toast.message}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
};

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
