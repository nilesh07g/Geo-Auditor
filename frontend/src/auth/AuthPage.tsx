import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from './useAuth';
import { SUPABASE_CONFIG_ERROR } from '../lib/supabase';

interface AuthPageProps {
  mode: 'login' | 'signup';
}

interface AuthLocationState {
  from?: { pathname?: string };
  message?: string;
}

export function AuthPage({ mode }: AuthPageProps) {
  const { authError, isConfigured, isLoading, session, signIn, signUp } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const state = location.state as AuthLocationState | null;
  const from = state?.from?.pathname;
  const destination = from && from !== '/login' && from !== '/signup' ? from : '/';
  const isSignup = mode === 'signup';

  if (isLoading) {
    return (
      <div className="auth-loading" role="status">
        Checking your session…
      </div>
    );
  }

  if (session) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    setNotice(null);
    setIsSubmitting(true);

    try {
      if (isSignup) {
        const result = await signUp(email.trim(), password);
        if (result.error) {
          setErrorMessage(result.error);
        } else if (result.confirmationRequired) {
          setNotice('Account created. Check your email to confirm your address, then sign in.');
        } else {
          navigate(destination, { replace: true });
        }
      } else {
        const result = await signIn(email.trim(), password);
        if (result.error) {
          setErrorMessage(result.error);
        } else {
          navigate(destination, { replace: true });
        }
      }
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : 'The authentication request failed. Please retry.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="card auth-card" aria-labelledby="auth-title">
        <Link className="auth-brand" to="/" aria-label="GEO Auditor home">
          GEO Auditor
        </Link>
        <h1 id="auth-title">{isSignup ? 'Create your account' : 'Welcome back'}</h1>
        <p className="auth-description">
          {isSignup
            ? 'Create an account to run audits and keep your reports.'
            : 'Sign in to continue to your GEO audits.'}
        </p>

        {state?.message && <p className="auth-notice" role="status">{state.message}</p>}
        {!isConfigured && <p className="auth-error" role="alert">{SUPABASE_CONFIG_ERROR}</p>}
        {authError && <p className="auth-error" role="alert">{authError}</p>}
        {errorMessage && <p className="auth-error" role="alert">{errorMessage}</p>}
        {notice && <p className="auth-notice" role="status">{notice}</p>}

        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          <div className="form-group">
            <label className="form-label" htmlFor="auth-email">Email</label>
            <input
              autoComplete="email"
              className="form-input auth-input"
              id="auth-email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="auth-password">Password</label>
            <input
              autoComplete={isSignup ? 'new-password' : 'current-password'}
              className="form-input auth-input"
              id="auth-password"
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </div>
          <button
            className="btn btn-primary auth-submit"
            disabled={isSubmitting || !isConfigured}
            type="submit"
          >
            {isSubmitting
              ? (isSignup ? 'Creating account…' : 'Signing in…')
              : (isSignup ? 'Create account' : 'Sign in')}
          </button>
        </form>

        <p className="auth-switch">
          {isSignup ? 'Already have an account?' : 'New to GEO Auditor?'}{' '}
          <Link to={isSignup ? '/login' : '/signup'}>
            {isSignup ? 'Sign in' : 'Create an account'}
          </Link>
        </p>
      </section>
    </main>
  );
}
