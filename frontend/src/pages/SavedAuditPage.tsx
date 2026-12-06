import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { AppHeader } from '../components/AppHeader';
import { AuditReport } from '../components/AuditReport';
import { ApiError, requestAuthenticated } from '../lib/api';
import type { AuditResponse } from '../types/audit';
import { exportReportAsHtml } from '../utils/exportHtml';

export function SavedAuditPage() {
  const { auditId } = useParams<{ auditId: string }>();
  const { session, expireSession } = useAuth();
  const navigate = useNavigate();
  const [report, setReport] = useState<AuditResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isNotFound, setIsNotFound] = useState(false);
  const [reloadCount, setReloadCount] = useState(0);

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
    if (!accessToken || !auditId) return;

    let isCurrent = true;
    setIsLoading(true);
    setErrorMessage(null);
    setIsNotFound(false);
    setReport(null);

    void requestAuthenticated<AuditResponse>(`/api/audits/${encodeURIComponent(auditId)}`, accessToken)
      .then((savedReport) => {
        if (isCurrent) setReport(savedReport);
      })
      .catch((error: unknown) => {
        if (!isCurrent) return;
        if (error instanceof ApiError && error.status === 401) {
          void handleSessionExpired();
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
          return;
        }
        setErrorMessage(
          error instanceof Error ? error.message : 'Could not load this audit report.'
        );
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false);
      });

    return () => {
      isCurrent = false;
    };
  }, [session?.access_token, auditId, reloadCount, handleSessionExpired]);

  const handleExportHtml = () => {
    if (report) exportReportAsHtml(report);
  };

  return (
    <div className="app-layout">
      <AppHeader />
      <main className="app-main-content">
        <div className="saved-report-navigation">
          <Link className="btn btn-secondary btn-sm" to="/history">Back to history</Link>
        </div>

        {isLoading && <p className="history-state" role="status">Loading saved report…</p>}

        {!isLoading && isNotFound && (
          <div className="card history-state">
            <h1>Report not found</h1>
            <p>This audit may have been removed or may not belong to your account.</p>
            <Link className="btn btn-secondary" to="/history">Return to history</Link>
          </div>
        )}

        {!isLoading && !isNotFound && errorMessage && (
          <div className="card history-state history-error" role="alert">
            <h1>Report couldn’t be loaded</h1>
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

        {!isLoading && !isNotFound && !errorMessage && report && (
          <AuditReport
            accessToken={session?.access_token ?? ''}
            data={report}
            onExportHtml={handleExportHtml}
            onPrintPdf={() => window.print()}
            onSessionExpired={handleSessionExpired}
          />
        )}
      </main>
      <footer className="app-footer">
        <div className="footer-container">
          <p>GEO Auditor • Saved audit report</p>
        </div>
      </footer>
    </div>
  );
}
