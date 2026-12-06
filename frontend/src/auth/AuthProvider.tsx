import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import type { Session } from '@supabase/supabase-js';
import { isSupabaseConfigured, SUPABASE_CONFIG_ERROR, supabase } from '../lib/supabase';
import { AuthContext } from './AuthContext';

function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'An unexpected authentication error occurred.';
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    if (!supabase) {
      setIsLoading(false);
      return;
    }

    let isMounted = true;
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (isMounted) {
        setSession(nextSession);
        setAuthError(null);
        setIsLoading(false);
      }
    });

    void supabase.auth
      .getSession()
      .then(({ data, error }) => {
        if (!isMounted) return;
        if (error) {
          setAuthError(error.message);
          setSession(null);
        } else {
          setSession(data.session);
        }
        setIsLoading(false);
      })
      .catch((error: unknown) => {
        if (!isMounted) return;
        setAuthError(getErrorMessage(error));
        setSession(null);
        setIsLoading(false);
      });

    return () => {
      isMounted = false;
      subscription.unsubscribe();
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    if (!supabase) return { error: SUPABASE_CONFIG_ERROR };
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    return { error: error?.message ?? null };
  }, []);

  const signUp = useCallback(async (email: string, password: string) => {
    if (!supabase) {
      return { error: SUPABASE_CONFIG_ERROR, confirmationRequired: false };
    }
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { emailRedirectTo: window.location.origin },
    });
    return {
      error: error?.message ?? null,
      confirmationRequired: !data.session,
    };
  }, []);

  const signOut = useCallback(async () => {
    if (!supabase) return SUPABASE_CONFIG_ERROR;
    const { error } = await supabase.auth.signOut();
    return error?.message ?? null;
  }, []);

  const expireSession = useCallback(async () => {
    if (!supabase) return SUPABASE_CONFIG_ERROR;
    try {
      const { error } = await supabase.auth.signOut({ scope: 'local' });
      if (error) setSession(null);
      return error?.message ?? null;
    } catch (error) {
      setSession(null);
      return getErrorMessage(error);
    }
  }, []);

  const value = useMemo(
    () => ({
      session,
      isLoading,
      isConfigured: isSupabaseConfigured,
      authError,
      signIn,
      signUp,
      signOut,
      expireSession,
    }),
    [session, isLoading, authError, signIn, signUp, signOut, expireSession]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
