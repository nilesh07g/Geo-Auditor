import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { requestAuthenticated } from '../lib/api';
import type { AuditResponse } from '../types/audit';
import { SavedAuditPage } from './SavedAuditPage';

const pageMocks = vi.hoisted(() => ({
  expireSession: vi.fn(),
  exportReportAsHtml: vi.fn(),
}));

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    session: { access_token: 'access-token' },
    expireSession: pageMocks.expireSession,
  }),
}));

vi.mock('../components/AppHeader', () => ({
  AppHeader: () => <header>GEO Auditor</header>,
}));

vi.mock('../components/AuditReport', () => ({
  AuditReport: ({
    data,
    onExportHtml,
  }: {
    data: AuditResponse;
    onExportHtml: () => void;
  }) => (
    <section>
      <h1>{data.business_name}</h1>
      <button onClick={onExportHtml} type="button">Export HTML</button>
    </section>
  ),
}));

vi.mock('../lib/api', () => ({
  ApiError: class ApiError extends Error {
    status: number;

    constructor(message: string, status: number) {
      super(message);
      this.status = status;
    }
  },
  requestAuthenticated: vi.fn(),
}));

vi.mock('../utils/exportHtml', () => ({
  exportReportAsHtml: pageMocks.exportReportAsHtml,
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

function renderSavedAuditPage() {
  return render(
    <MemoryRouter initialEntries={['/audits/audit-123']}>
      <Routes>
        <Route path="/audits/:auditId" element={<SavedAuditPage />} />
      </Routes>
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.mocked(requestAuthenticated).mockReset();
  pageMocks.exportReportAsHtml.mockReset();
  vi.mocked(requestAuthenticated).mockResolvedValue(report);
});

describe('SavedAuditPage', () => {
  it('loads the saved report and keeps its HTML export action available', async () => {
    renderSavedAuditPage();

    fireEvent.click(await screen.findByRole('button', { name: 'Export HTML' }));

    expect(screen.getByRole('heading', { name: 'Example Company' })).toBeInTheDocument();
    expect(requestAuthenticated).toHaveBeenCalledWith(
      '/api/audits/audit-123',
      'access-token'
    );
    expect(pageMocks.exportReportAsHtml).toHaveBeenCalledWith(report);
  });

  it('shows a not-found state for a report the API does not expose', async () => {
    const NotFoundError = (await import('../lib/api')).ApiError;
    vi.mocked(requestAuthenticated).mockRejectedValueOnce(
      new NotFoundError('Not found', 404)
    );

    renderSavedAuditPage();

    expect(await screen.findByRole('heading', { name: 'Report not found' }))
      .toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Return to history' }))
      .toHaveAttribute('href', '/history');
  });
});
