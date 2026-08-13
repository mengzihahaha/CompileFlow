import "./PlaybackBar.css";

interface PlaybackBarProps {
  isPlaying: boolean;
  step: number;
  totalSteps: number;
  speed: number;
  onCompile: () => void;
  onStep: () => void;
  onPlay: () => void;
  onPause: () => void;
  onReset: () => void;
}

export default function PlaybackBar({
  isPlaying,
  step,
  totalSteps,
  speed,
  onCompile,
  onStep,
  onPlay,
  onPause,
  onReset,
}: PlaybackBarProps) {
  return (
    <div className="playback-bar">
      <div className="playback-buttons">
        <button onClick={onCompile} title="编译">⏮</button>
        <button onClick={onReset} title="重置">⟲</button>
        <button onClick={onStep} title="单步前进">⏩</button>
        <button onClick={isPlaying ? onPause : onPlay} title={isPlaying ? "暂停" : "播放"}>
          {isPlaying ? "⏸" : "▶"}
        </button>
      </div>
      <div className="step-counter">
        {step} / {totalSteps}
      </div>
      <div className="speed-slider">
        <input
          type="range"
          min="50"
          max="1000"
          step="50"
          value={speed}
          onChange={() => {}}
          title={`速度: ${speed}ms`}
        />
      </div>
    </div>
  );
}
