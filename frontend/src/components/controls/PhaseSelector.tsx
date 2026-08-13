import "./PhaseSelector.css";

interface PhaseSelectorProps {
  phases: string[];
  current: string;
  onSelect: (phase: string) => void;
}

export default function PhaseSelector({ phases, current, onSelect }: PhaseSelectorProps) {
  return (
    <select
      className="phase-selector"
      value={current}
      onChange={(e) => onSelect(e.target.value)}
    >
      {phases.map((p) => (
        <option key={p} value={p}>{p}</option>
      ))}
    </select>
  );
}
