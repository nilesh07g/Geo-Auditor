import { ActionPlan } from './ActionPlan';
import { ExperimentalProbe } from './ExperimentalProbe';
import { FindingCard } from './FindingCard';
import { MethodologySection } from './MethodologySection';
import { ScoreBreakdown } from './ScoreBreakdown';
import { ScoreHero } from './ScoreHero';
import type { AuditResponse } from '../types/audit';

interface AuditReportProps {
  data: AuditResponse;
  accessToken: string;
  onExportHtml: () => void;
  onPrintPdf: () => void;
  onRetrySave?: () => void;
  isRetryingSave?: boolean;
  saveRetryError?: string | null;
  onSessionExpired: () => Promise<void>;
}

export function AuditReport({
  data,
  accessToken,
  onExportHtml,
  onPrintPdf,
  onRetrySave,
  isRetryingSave = false,
  saveRetryError,
  onSessionExpired,
}: AuditReportProps) {
  return (
    <div className="view-container report-view">
      {data.save_status === 'save_failed' && (
        <div className="audit-save-warning" role="status">
          <div>
            <strong>Audit completed, but its report was not saved.</strong>
            <p>Your report is still available. Retrying the save will not rerun the audit.</p>
            {saveRetryError && <p className="audit-save-error" role="alert">{saveRetryError}</p>}
          </div>
          {onRetrySave && (
            <button
              className="btn btn-secondary btn-sm"
              disabled={isRetryingSave}
              onClick={onRetrySave}
              type="button"
            >
              {isRetryingSave ? 'Retrying save...' : 'Retry saving'}
            </button>
          )}
        </div>
      )}

      <ScoreHero data={data} onExportHtml={onExportHtml} onPrintPdf={onPrintPdf} />
      <ScoreBreakdown items={data.score_breakdown} totalScore={data.geo_score} />
      <FindingCard checkResults={data.check_results} />
      <ActionPlan items={data.action_plan} />
      <ExperimentalProbe
        accessToken={accessToken}
        businessName={data.business_name}
        onSessionExpired={onSessionExpired}
        url={data.url}
      />
      <MethodologySection
        limitations={data.limitations}
        pagesAnalyzed={data.pages_analyzed}
        strengths={data.strengths}
      />
    </div>
  );
}
