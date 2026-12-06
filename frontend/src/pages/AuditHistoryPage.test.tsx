import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { requestAuthenticated, requestAuthenticatedNoContent } from '../lib/api';
import type { AuditHistoryResponse } from '../types/audit';
import { AuditHistoryPage } from './AuditHistoryPage';

const authState = vi.hoisted(() => ({
  expireSession: vi.fn(),
}));

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    session: { access_token: 'access-token' },
    expireSession: authState.expireSession,
  }),
}));

vi.mock('../components/AppHeader', () => ({
  AppHeader: () => <header>GEO Auditor</header>,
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
  requestAuthenticatedNoContent: vi.fn(),
}));

const history: AuditHistoryResponse = {
  items: [
    {
      audit_id: 'audit-123',
      url: 'https://example.com',
      business_name: 'Example Company',
      geo_score: 82,
      grade: 'Strong',
      audited_at: '2026-01-15T12:00:00Z',
    },
  ],
  limit: 20,
  offset: 0,
  has_more: false,
};

function renderHistoryPage() {
  return render(
    <MemoryRouter>
      <AuditHistoryPage />
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.mocked(requestAuthenticated).mockReset();
  vi.mocked(requestAuthenticatedNoContent).mockReset();
  vi.mocked(requestAuthenticated).mockResolvedValue(history);
});

describe('AuditHistoryPage', () => {
  it('loads and displays the signed-in user’s saved reports', async () => {
    renderHistoryPage();

    expect(await screen.findByRole('heading', { name: 'Example Company' })).toBeInTheDocument();
    expect(requestAuthenticated).toHaveBeenCalledWith(
      '/api/audits?limit=20&offset=0',
      'access-token'
    );
    expect(screen.getByRole('link', { name: 'Open audit report for Example Company' }))
      .toHaveAttribute('href', '/audits/audit-123');
  });

  it('shows a retry action when loading fails', async () => {
    vi.mocked(requestAuthenticated)
      .mockRejectedValueOnce(new Error('API unavailable'))
      .mockResolvedValueOnce(history);
    renderHistoryPage();

    fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

    expect(await screen.findByRole('heading', { name: 'Example Company' })).toBeInTheDocument();
    expect(requestAuthenticated).toHaveBeenCalledTimes(2);
  });

  it('confirms deletion, sends the owner-scoped report id, and reloads history', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    renderHistoryPage();

    fireEvent.click(await screen.findByRole('button', {
      name: 'Delete audit report for Example Company',
    }));

    await waitFor(() => {
      expect(requestAuthenticatedNoContent).toHaveBeenCalledWith(
        '/api/audits/audit-123',
        'access-token',
        { method: 'DELETE' }
      );
    });
    await waitFor(() => expect(requestAuthenticated).toHaveBeenCalledTimes(2));
  });

  it('does not send a delete request when the user cancels confirmation', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    renderHistoryPage();

    fireEvent.click(await screen.findByRole('button', {
      name: 'Delete audit report for Example Company',
    }));

    expect(requestAuthenticatedNoContent).not.toHaveBeenCalled();
  });
});
