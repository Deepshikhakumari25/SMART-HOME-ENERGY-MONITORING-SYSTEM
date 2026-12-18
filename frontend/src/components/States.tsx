export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state-block" role="status" aria-live="polite">
      <div className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state-block state-error" role="alert">
      <strong>Failed to load data</strong>
      <span className="state-detail">{message}</span>
      {onRetry && (
        <button className="btn" onClick={onRetry}>Retry</button>
      )}
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="state-block state-empty">
      <strong>{title}</strong>
      {hint && <span className="state-detail">{hint}</span>}
    </div>
  );
}
