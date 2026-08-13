import "./ErrorPanel.css";

interface ErrorPanelProps {
  error: string | null;
}

export default function ErrorPanel({ error }: ErrorPanelProps) {
  if (!error) return null;

  return (
    <div className="error-panel">
      <span className="error-icon">⚠</span>
      <span className="error-text">{error}</span>
    </div>
  );
}
