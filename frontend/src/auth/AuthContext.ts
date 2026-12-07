import { createContext } from 'react';
import type { Session } from '@supabase/supabase-js';

export interface AuthContextValue {
  session: Session | null;
  isLoading: boolean;
  isConfigured: boolean;
  authError: string | null;
  signIn: (email: string, password: string) => Promise<{ error: string | null }>;
  signUp: (
    email: string,
    password: string
  ) => Promise<{ error: string | null; confirmationRequired: boolean }>;
  signOut: () => Promise<string | null>;
  expireSession: () => Promise<string | null>;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);
