import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { AuditResponse } from '../types/audit';
import { AuditReport } from './AuditReport';

vi.mock('./ActionPlan', () => ({ ActionPlan: () => null }));
vi.mock('./ExperimentalProbe', () => ({ ExperimentalProbe: () => null }));
vi.mock('./FindingCard', () => ({ FindingCard: () => null }));
vi.mock('./MethodologySection', () => ({ MethodologySection: () => null }));
vi.mock('./ScoreBreakdown', () => ({ ScoreBreakdown: () => null }));
vi.mock('./ScoreHero', () => ({
  ScoreHero: ({
    onExportHtml,
    onPrintPdf,
  }: {
    onExportHtml: () => void;
    onPrintPdf: () => void;
  }) => (
    <div>
      <button onClick={onExportHtml} type="button">Export HTML</button>
      <button onClick={onPrintPdf} type="button">Print report</button>
    </div>
  ),
}));

const unsavedReport: AuditResponse = {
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
  audit_id: 'audit-123',
  save_status: 'save_failed',
  retry_receipt: 'signed-retry-receipt',
};

describe('AuditReport save failure state', () => {
  it('keeps the completed report and export actions available while offering save retry', () => {
    const onRetrySave = vi.fn();
    const onExportHtml = vi.fn();
    const onPrintPdf = vi.fn();

    render(
      <AuditReport
        accessToken="access-token"
        data={unsavedReport}
        onExportHtml={onExportHtml}
        onPrintPdf={onPrintPdf}
        onRetrySave={onRetrySave}
        onSessionExpired={vi.fn()}
      />
    );

    expect(screen.getByText('Audit completed, but its report was not saved.'))
      .toBeInTheDocument();
    expect(screen.getByText('Your report is still available. Retrying the save will not rerun the audit.'))
      .toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Retry saving' }));
    fireEvent.click(screen.getByRole('button', { name: 'Export HTML' }));
    fireEvent.click(screen.getByRole('button', { name: 'Print report' }));

    expect(onRetrySave).toHaveBeenCalledOnce();
    expect(onExportHtml).toHaveBeenCalledOnce();
    expect(onPrintPdf).toHaveBeenCalledOnce();
  });
});
