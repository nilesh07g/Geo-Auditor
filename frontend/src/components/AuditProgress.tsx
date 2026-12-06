import React from 'react';
import { SearchIcon } from './Icons';

interface AuditProgressProps {
  currentMessage: string;
}

export const AuditProgress: React.FC<AuditProgressProps> = ({ currentMessage }) => {
  return (
    <div className="card progress-card">
      <div className="progress-header">
        <div className="progress-title-group">
          <SearchIcon className="icon-md text-emerald-400 spinner-pulse" />
          <h3>Audit in Progress...</h3>
        </div>
        <span className="progress-status">In progress</span>
      </div>

      <div className="progress-bar-container">
        <div className="progress-bar-fill progress-bar-indeterminate"></div>
      </div>

      <div className="progress-message" role="status" aria-live="polite">
        {currentMessage}
      </div>
    </div>
  );
};
