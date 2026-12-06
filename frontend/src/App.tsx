import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UrlInput } from './components/UrlInput';
import { AuditProgress } from './components/AuditProgress';
import { AppHeader } from './components/AppHeader';
import { AuditReport } from './components/AuditReport';
import type { AuditResponse } from './types/audit';
import { exportReportAsHtml } from './utils/exportHtml';
import { useAuth } from './auth/useAuth';
import { ApiError, API_BASE_URL, getApiHealth, requestAuthenticated } from './lib/api';
import './index.css';

type ViewState = 'input' | 'loading' | 'report' | 'error';

interface AuditRequest {
  url: string;
  businessName: string;
}

export function App() {
  const { session, expireSession } = useAuth();
  const navigate = useNavigate();
  const [viewState, setViewState] = useState<ViewState>('input');
  const [auditData, setAuditData] = useState<AuditResponse | null>(null);
  const [isApiAvailable, setIsApiAvailable] = useState(false);
  const [isCheckingApi, setIsCheckingApi] = useState(false);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [saveRetryError, setSaveRetryError] = useState<string | null>(null);
  const [isRetryingSave, setIsRetryingSave] = useState(false);
  const [lastRequest, setLastRequest] = useState<AuditRequest | null>(null);

  const handleSessionExpired = useCallback(async () => {
    const signOutError = await expireSession();
    navigate('/login', {
      replace: true,
      state: {
        message: signOutError
          ? `Your session expired. Please sign in again. Local session cleanup reported: ${signOutError}`
          : 'Your session expired. Please sign in again to continue.',
      },
    });
  }, [expireSession, navigate]);

  const checkApiAvailability = useCallback(async () => {
    setIsCheckingApi(true);

    try {
      await getApiHealth();
      setIsApiAvailable(true);
      setHealthError(null);
    } catch (error) {
      setIsApiAvailable(false);
      setHealthError(
        error instanceof Error
          ? error.message
          : 'The API health check failed. Please try again.'
      );
    } finally {
      setIsCheckingApi(false);
    }
  }, []);

  useEffect(() => {
    void checkApiAvailability();
  }, [checkApiAvailability]);

  const runAudit = async (request: AuditRequest) => {
    setViewState('loading');
    setAuditError(null);
    setSaveRetryError(null);
    setAuditData(null);

    try {
      const accessToken = session?.access_token;
      if (!accessToken) {
        throw new Error('Your sign-in session is unavailable. Please sign in again.');
      }

      const data = await requestAuthenticated<AuditResponse>('/api/audit', accessToken, {
        method: 'POST',
        body: JSON.stringify({
          url: request.url,
          business_name: request.businessName,
        }),
      });

      setAuditData(data);
      setIsApiAvailable(true);
      setHealthError(null);
      setViewState('report');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await handleSessionExpired();
        return;
      }
      setAuditError(
        error instanceof Error
          ? error.message
          : 'An unexpected error occurred while running the audit.'
      );
      setViewState('error');
    }
  };

  const handleRetrySave = async () => {
    if (!auditData?.audit_id || !auditData.retry_receipt) {
      setSaveRetryError('This report no longer has a valid save retry receipt.');
      return;
    }

    const accessToken = session?.access_token;
    if (!accessToken) {
      setSaveRetryError('Your sign-in session is unavailable. Please sign in again.');
      return;
    }

    setIsRetryingSave(true);
    setSaveRetryError(null);

    try {
      const updatedReport = await requestAuthenticated<AuditResponse>(
        `/api/audits/${auditData.audit_id}/retry-save`,
        accessToken,
        {
          method: 'POST',
          body: JSON.stringify({
            report: auditData,
            retry_receipt: auditData.retry_receipt,
          }),
        }
      );
      setAuditData(updatedReport);
      if (updatedReport.save_status === 'save_failed') {
        setSaveRetryError('The report is still not saved. You can try again.');
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await handleSessionExpired();
        return;
      }
      setSaveRetryError(
        error instanceof Error
          ? error.message
          : 'An unexpected error occurred while retrying the save.'
      );
    } finally {
      setIsRetryingSave(false);
    }
  };

  const handleAnalyze = async (url: string, businessName: string) => {
    const request = { url, businessName };
    setLastRequest(request);
    await runAudit(request);
  };

  const handleRetryAudit = async () => {
    if (lastRequest) {
      await runAudit(lastRequest);
    }
  };

  const handleNewAudit = () => {
    setViewState('input');
    setAuditData(null);
    setAuditError(null);
    setSaveRetryError(null);
    setLastRequest(null);
  };

  const handleExportHtml = () => {
    if (auditData) {
      exportReportAsHtml(auditData);
    }
  };

  const handlePrintPdf = () => {
    window.print();
  };

  return (
    <div className="app-layout">
      <AppHeader
        isApiAvailable={isApiAvailable}
        isCheckingApi={isCheckingApi}
        onHomeClick={handleNewAudit}
      />

      <main className="app-main-content">
        {viewState === 'input' && (
          <div className="view-container input-view">
            {!isApiAvailable && !isCheckingApi && healthError && (
              <div className="api-warning-banner" role="status">
                <div className="warning-content">
                  <strong>API unavailable.</strong> {healthError}
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => void checkApiAvailability()}
                  disabled={isCheckingApi}
                >
                  Retry connection
                </button>
              </div>
            )}
            <UrlInput onAnalyze={handleAnalyze} isLoading={false} />
          </div>
        )}

        {viewState === 'loading' && (
          <div className="view-container loading-view">
            <AuditProgress currentMessage="The audit is running. This may take a little while." />
          </div>
        )}

        {viewState === 'error' && (
          <div className="card audit-error-card" role="alert">
            <h2>We couldn’t complete the audit</h2>
            <p>{auditError}</p>
            <div className="audit-error-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void handleRetryAudit()}
                disabled={!lastRequest}
              >
                Retry audit
              </button>
              <button type="button" className="btn btn-secondary" onClick={handleNewAudit}>
                Change website
              </button>
            </div>
          </div>
        )}

        {viewState === 'report' && auditData && (
          <AuditReport
            accessToken={session?.access_token ?? ''}
            data={auditData}
            isRetryingSave={isRetryingSave}
            onExportHtml={handleExportHtml}
            onPrintPdf={handlePrintPdf}
            onRetrySave={() => void handleRetrySave()}
            onSessionExpired={handleSessionExpired}
            saveRetryError={saveRetryError}
          />
        )}
      </main>

      <footer className="app-footer">
        <div className="footer-container">
          <p>GEO Auditor • Built based on PROJECT_BLUEPRINT.md single source of truth</p>
          <p className="footer-sub">
            4 Core Deterministic Checks • Scope: Up to 3 Pages Crawled Per Business
          </p>
          <p className="footer-sub">
            API: {isApiAvailable ? 'Online' : 'Offline'} • Base URL: {API_BASE_URL}
          </p>
        </div>
      </footer>
    </div>
  );
}

export default App;
