import "./Header.css";

interface HeaderProps {
  phase: string;
  phases: string[];
}

export default function Header({ phase, phases }: HeaderProps) {
  const currentIndex = phases.indexOf(phase);

  return (
    <header className="header">
      <div className="header-left">
        <h1 className="header-title">RISC-V 并行编译可视化平台</h1>
      </div>
      <div className="header-center">
        <div className="phase-progress">
          {phases.map((p, i) => (
            <div
              key={p}
              className={`phase-dot ${i <= currentIndex ? "active" : ""} ${i === currentIndex ? "current" : ""}`}
              title={p}
            />
          ))}
        </div>
      </div>
      <div className="header-right">
        <button className="theme-toggle" onClick={() => document.documentElement.classList.toggle("dark")}>
          🌓
        </button>
      </div>
    </header>
  );
}
