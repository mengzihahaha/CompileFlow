import { useState } from "react";
import CodeEditor from "../editor/CodeEditor";
import SamplePicker from "../editor/SamplePicker";
import PlaybackBar from "../controls/PlaybackBar";
import PhaseSelector from "../controls/PhaseSelector";
import VisualizerContainer from "../visualizers/VisualizerContainer";
import type { CompilerState } from "../../hooks/useCompiler";
import "./MainLayout.css";

interface MainLayoutProps {
  compiler: CompilerState & {
    setSource: (s: string) => void;
    doCompile: () => void;
    doStep: () => void;
    doPlay: () => void;
    doPause: () => void;
    doReset: () => void;
    doJump: (p: string) => void;
  };
}

const PHASE_TABS = [
  "lexer", "nfa", "dfa", "ll1_parser", "lr_parser", "ast",
  "semantic", "dependency", "loop_transform", "vectorize",
  "parallelize", "pipeline", "dag_schedule", "register_alloc",
];

export default function MainLayout({ compiler }: MainLayoutProps) {
  const [activeTab, setActiveTab] = useState("lexer");

  return (
    <div className="main-layout">
      <div className="left-panel">
        <CodeEditor value={compiler.source} onChange={compiler.setSource} />
        <SamplePicker onSelect={(code) => compiler.setSource(code)} />
        <PlaybackBar
          isPlaying={compiler.isPlaying}
          step={compiler.step}
          totalSteps={compiler.totalSteps}
          speed={compiler.speed}
          onCompile={compiler.doCompile}
          onStep={compiler.doStep}
          onPlay={compiler.doPlay}
          onPause={compiler.doPause}
          onReset={compiler.doReset}
        />
        <PhaseSelector
          phases={PHASE_TABS}
          current={compiler.phase}
          onSelect={compiler.doJump}
        />
      </div>
      <div className="right-panel">
        <div className="tab-bar">
          {PHASE_TABS.map((tab) => (
            <button
              key={tab}
              className={`tab-btn ${tab === activeTab ? "active" : ""} ${tab === compiler.phase ? "current" : ""}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>
        <div className="visualizer-area">
          <VisualizerContainer phase={activeTab} data={compiler.data} />
        </div>
      </div>
    </div>
  );
}
