import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { AppHeader } from '../components/AppHeader';
import { ApiError, requestAuthenticated, requestAuthenticatedNoContent } from '../lib/api';
import type { AuditHistoryResponse } from '../types/audit';

const PAGE_SIZE = 20;

function formatAuditDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? 'Date unavailable'
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export function AuditHistoryPage() {
  const { session, expireSession } = useAuth();
  const navigate = useNavigate();
  const [history, setHistory] = useState<AuditHistoryResponse | null>(null);
  const [offset, setOffset] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deletingAuditId, setDeletingAuditId] = useState<string | null>(null);

  const handleSessionExpired = useCallback(async () => {
    const cleanupError = await expireSession();
    navigate('/login', {
      replace: true,
      state: {
        message: cleanupError
          ? `Your session expired. Please sign in again. Local session cleanup reported: ${cleanupError}`
          : 'Your session expired. Please sign in again to continue.',
      },
    });
  }, [expireSession, navigate]);

  useEffect(() => {
    const accessToken = session?.access_token;
    if (!accessToken) return;

    let isCurrent = true;
    setIsLoading(true);
    setErrorMessage(null);

    void requestAuthenticated<AuditHistoryResponse>(
      `/api/audits?limit=${PAGE_SIZE}&offset=${offset}`,
      accessToken
    )
      .then((response) => {
        if (!isCurrent) return;
        if (response.items.length === 0 && offset > 0) {
          setOffset((current) => Math.max(0, current - PAGE_SIZE));
          return;
        }
        setHistory(response);
      })
      .catch((error: unknown) => {
        if (!isCurrent) return;
        if (error instanceof ApiError && error.status === 401) {
          void handleSessionExpired();
          return;
        }
        setErrorMessage(
          error instanceof Error ? error.message : 'Could not load your audit history.'
        );
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false);
      });

    return () => {
      isCurrent = false;
    };
  }, [session?.access_token, offset, reloadCount, handleSessionExpired]);

  const handleDelete = async (auditId: string, label: string) => {
    if (!window.confirm(`Permanently delete the audit report for ${label}? This cannot be undone.`)) {
      return;
    }

    const accessToken = session?.access_token;
    if (!accessToken) {
      setDeleteError('Your sign-in session is unavailable. Please sign in again.');
      return;
    }

    setDeletingAuditId(auditId);
    setDeleteError(null);
    try {
      await requestAuthenticatedNoContent(
        `/api/audits/${encodeURIComponent(auditId)}`,
        accessToken,
        { method: 'DELETE' }
      );
      setReloadCount((count) => count + 1);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await handleSessionExpired();
        return;
      }
      setDeleteError(
        error instanceof Error ? error.message : 'Could not delete this audit report.'
      );
    } finally {
      setDeletingAuditId(null);
    }
  };

  return (
    <div className="app-layout">
      <AppHeader />
      <main className="app-main-content">
        <section className="history-page">
          <div className="history-heading">
            <div>
              <h1>Audit history</h1>
              <p>Review and reopen GEO audit reports saved to your account.</p>
            </div>
            <Link className="btn btn-primary" to="/">Run a new audit</Link>
          </div>

          {deleteError && <p className="history-delete-error" role="alert">{deleteError}</p>}

          {isLoading && <p className="history-state" role="status">Loading your audit history…</p>}

          {!isLoading && errorMessage && (
            <div className="card history-state history-error" role="alert">
              <h2>History couldn’t be loaded</h2>
              <p>{errorMessage}</p>
              <button
                className="btn btn-secondary"
                onClick={() => setReloadCount((count) => count + 1)}
                type="button"
              >
                Retry
              </button>
            </div>
          )}

          {!isLoading && !errorMessage && history?.items.length === 0 && (
            <div className="card history-state">
              <h2>No saved audits yet</h2>
              <p>Run your first GEO audit and its saved report will appear here.</p>
              <Link className="btn btn-primary" to="/">Run an audit</Link>
            </div>
          )}

          {!isLoading && !errorMessage && history && history.items.length > 0 && (
            <>
              <div className="history-list">
                {history.items.map((item) => (
                  <article className="card history-item" key={item.audit_id}>
                    <div className="history-item-main">
                      <h2>{item.business_name || item.url}</h2>
                      {item.business_name && <p className="history-url">{item.url}</p>}
                      <p className="history-date">{formatAuditDate(item.audited_at)}</p>
                    </div>
                    <div className="history-item-score">
                      <span className="history-score">{item.geo_score}</span>
                      <span className="history-grade">{item.grade}</span>
                    </div>
                    <Link
                      aria-label={`Open audit report for ${item.business_name || item.url}`}
                      className="btn btn-secondary"
                      to={`/audits/${item.audit_id}`}
                    >
                      Open report
                    </Link>
                    <button
                      aria-label={`Delete audit report for ${item.business_name || item.url}`}
                      className="btn btn-danger"
                      disabled={deletingAuditId !== null}
                      onClick={() => void handleDelete(
                        item.audit_id,
                        item.business_name || item.url
                      )}
                      type="button"
                    >
                      {deletingAuditId === item.audit_id ? 'Deleting…' : 'Delete'}
                    </button>
                  </article>
                ))}
              </div>

              <nav className="history-pagination" aria-label="Audit history pages">
                <button
                  className="btn btn-secondary"
                  disabled={isLoading || offset === 0}
                  onClick={() => setOffset((current) => Math.max(0, current - PAGE_SIZE))}
                  type="button"
                >
                  Previous
                </button>
                <span>
                  Showing {offset + 1}–{offset + history.items.length}
                </span>
                <button
                  className="btn btn-secondary"
                  disabled={isLoading || !history.has_more}
                  onClick={() => setOffset((current) => current + PAGE_SIZE)}
                  type="button"
                >
                  Next
                </button>
              </nav>
            </>
          )}
        </section>
      </main>
      <footer className="app-footer">
        <div className="footer-container">
          <p>GEO Auditor • Your saved reports are private to your account</p>
        </div>
      </footer>
    </div>
  );
}
