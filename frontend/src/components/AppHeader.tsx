import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { SparklesIcon } from './Icons';

interface AppHeaderProps {
  isApiAvailable?: boolean;
  isCheckingApi?: boolean;
  onHomeClick?: () => void;
}

export function AppHeader({
  isApiAvailable,
  isCheckingApi,
  onHomeClick,
}: AppHeaderProps) {
  const { signOut } = useAuth();
  const [isSigningOut, setIsSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  const handleSignOut = async () => {
    setIsSigningOut(true);
    setLogoutError(null);
    try {
      const error = await signOut();
      if (error) setLogoutError(error);
    } catch (error) {
      setLogoutError(
        error instanceof Error ? error.message : 'Sign out failed. Please try again.'
      );
    } finally {
      setIsSigningOut(false);
    }
  };

  return (
    <header className="app-header">
      <div className="header-container">
        <NavLink
          className="brand-logo"
          onClick={onHomeClick}
          style={{ cursor: 'pointer', textDecoration: 'none' }}
          to="/"
        >
          <div className="brand-icon">
            <SparklesIcon className="icon-md text-emerald-400" />
          </div>
          <div className="brand-text">
            <span className="brand-title">GEO Auditor</span>
            <span className="brand-tagline">Generative Engine Optimization</span>
          </div>
        </NavLink>

        <div className="header-actions">
          {isApiAvailable !== undefined && isCheckingApi !== undefined && (
            <span className={`status-badge-live ${!isApiAvailable ? 'status-badge-offline' : ''}`}>
              <span className="live-dot"></span>
              {isCheckingApi
                ? 'Checking API...'
                : isApiAvailable
                  ? 'Deterministic Scoring Engine v1.0'
                  : 'API Offline'}
            </span>
          )}
          <nav className="app-navigation" aria-label="Main navigation">
            <NavLink
              className={({ isActive }) => `nav-link${isActive ? ' nav-link-active' : ''}`}
              end
              onClick={onHomeClick}
              to="/"
            >
              Audit
            </NavLink>
            <NavLink
              className={({ isActive }) => `nav-link${isActive ? ' nav-link-active' : ''}`}
              to="/history"
            >
              History
            </NavLink>
          </nav>
          <button
            className="btn btn-secondary btn-sm"
            disabled={isSigningOut}
            onClick={() => void handleSignOut()}
            type="button"
          >
            {isSigningOut ? 'Signing out…' : 'Log out'}
          </button>
        </div>
      </div>
      {logoutError && <p className="logout-error" role="alert">{logoutError}</p>}
    </header>
  );
}
