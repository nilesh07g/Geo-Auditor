import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, getApiHealth, requestAuthenticated } from './lib/api';
import type { AuditResponse } from './types/audit';
import { App } from './App';

const authState = vi.hoisted(() => ({
  expireSession: vi.fn(),
}));

vi.mock('./auth/useAuth', () => ({
  useAuth: () => ({
    session: { access_token: 'access-token' },
    expireSession: authState.expireSession,
  }),
}));

vi.mock('./components/UrlInput', () => ({
  UrlInput: ({
    onAnalyze,
  }: {
    onAnalyze: (url: string, businessName: string) => void;
  }) => (
    <button
      onClick={() => onAnalyze('https://example.com', 'Example Company')}
      type="button"
    >
      Start test audit
    </button>
  ),
}));

vi.mock('./components/AuditProgress', () => ({
  AuditProgress: () => <p role="status">Audit is running</p>,
}));

vi.mock('./components/AppHeader', () => ({
  AppHeader: () => <header>GEO Auditor</header>,
}));

vi.mock('./components/AuditReport', () => ({
  AuditReport: ({
    data,
    onRetrySave,
  }: {
    data: AuditResponse;
    onRetrySave: () => void;
  }) => (
    <section>
      <h1>Report for {data.business_name}</h1>
      <p>Save status: {data.save_status}</p>
      {data.save_status === 'save_failed' && (
        <>
          <p role="status">The completed report is still available.</p>
          <button onClick={onRetrySave} type="button">Retry saving</button>
        </>
      )}
    </section>
  ),
}));

vi.mock('./lib/api', () => ({
  ApiError: class ApiError extends Error {
    status: number;

    constructor(message: string, status: number) {
      super(message);
      this.status = status;
    }
  },
  getApiHealth: vi.fn(),
  requestAuthenticated: vi.fn(),
}));

const report: AuditResponse = {
  url: 'https://example.com',
  business_name: 'Example Company',
  audited_at: '2026-01-15T12:00:00Z',
  geo_score: 82,
  grade: 'Strong',
  executive_summary: 'Strong coverage.',
  aha_line: 'A clear report.',
  score_breakdown: [],
  check_results: [],
  action_plan: [],
  strengths: [],
  limitations: [],
  pages_analyzed: [],
};

function renderApp() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route path="/" element={<App />} />
        <Route path="/login" element={<h1>Sign in</h1>} />
      </Routes>
    </MemoryRouter>
  );
}

beforeEach(() => {
  authState.expireSession.mockReset();
  authState.expireSession.mockResolvedValue(null);
  vi.mocked(getApiHealth).mockReset();
  vi.mocked(requestAuthenticated).mockReset();
  vi.mocked(getApiHealth).mockResolvedValue({ status: 'ok', version: 'test' });
});

describe('Audit app failure and save-retry states', () => {
  it('shows a clean branded footer without internal or deployment details', () => {
    renderApp();

    const footer = screen.getByRole('contentinfo');
    expect(footer).toHaveTextContent('GEO Auditor · Clear insights for AI search visibility');
    expect(footer).not.toHaveTextContent('PROJECT_BLUEPRINT.md');
    expect(footer).not.toHaveTextContent('Base URL');
    expect(footer).not.toHaveTextContent('localhost:8000');
  });

  it('shows an audit error and retries the audit without showing a fake report', async () => {
    vi.mocked(requestAuthenticated)
      .mockRejectedValueOnce(new Error('The crawl failed.'))
      .mockResolvedValueOnce(report);
    renderApp();

    fireEvent.click(screen.getByRole('button', { name: 'Start test audit' }));

    expect(await screen.findByRole('heading', { name: 'We couldn’t complete the audit' }))
      .toBeInTheDocument();
    expect(screen.getByText('The crawl failed.')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Report for Example Company' }))
      .not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Retry audit' }));

    expect(await screen.findByRole('heading', { name: 'Report for Example Company' }))
      .toBeInTheDocument();
    expect(requestAuthenticated).toHaveBeenCalledTimes(2);
    expect(requestAuthenticated).toHaveBeenNthCalledWith(
      1,
      '/api/audit',
      'access-token',
      {
        method: 'POST',
        body: JSON.stringify({
          url: 'https://example.com',
          business_name: 'Example Company',
        }),
      }
    );
    expect(requestAuthenticated).toHaveBeenNthCalledWith(
      2,
      '/api/audit',
      'access-token',
      expect.any(Object)
    );
  });

  it('keeps an unsaved report available and retries saving without rerunning the audit', async () => {
    const unsavedReport: AuditResponse = {
      ...report,
      audit_id: 'audit-123',
      save_status: 'save_failed',
      retry_receipt: 'signed-retry-receipt',
    };
    const savedReport: AuditResponse = {
      ...report,
      audit_id: 'audit-123',
      save_status: 'saved',
    };
    vi.mocked(requestAuthenticated)
      .mockResolvedValueOnce(unsavedReport)
      .mockResolvedValueOnce(savedReport);
    renderApp();

    fireEvent.click(screen.getByRole('button', { name: 'Start test audit' }));

    expect(await screen.findByText('The completed report is still available.'))
      .toBeInTheDocument();
    expect(screen.getByText('Save status: save_failed')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Retry saving' }));

    await waitFor(() => {
      expect(screen.getByText('Save status: saved')).toBeInTheDocument();
    });
    expect(requestAuthenticated).toHaveBeenCalledTimes(2);
    expect(requestAuthenticated).toHaveBeenNthCalledWith(
      1,
      '/api/audit',
      'access-token',
      expect.any(Object)
    );
    expect(requestAuthenticated).toHaveBeenNthCalledWith(
      2,
      '/api/audits/audit-123/retry-save',
      'access-token',
      {
        method: 'POST',
        body: JSON.stringify({
          report: unsavedReport,
          retry_receipt: 'signed-retry-receipt',
        }),
      }
    );
  });

  it('clears a rejected session and redirects to sign in after a 401', async () => {
    vi.mocked(requestAuthenticated).mockRejectedValueOnce(
      new ApiError('Session expired.', 401)
    );
    renderApp();

    fireEvent.click(screen.getByRole('button', { name: 'Start test audit' }));

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(authState.expireSession).toHaveBeenCalledOnce();
  });
});
