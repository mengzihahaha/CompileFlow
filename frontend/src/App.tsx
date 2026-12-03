import { useState } from "react";
import ReasoningWorkspace from "./components/reasoning/ReasoningWorkspace";
import CorpusManager from "./components/corpus/CorpusManager";
import CourseManager from "./components/course/CourseManager";
import CompilerDemo from "./components/visualizers/CompilerDemo";
import ModelSettings from "./components/models/ModelSettings";
import { useModelSettings } from "./hooks/useModelSettings";
import "./App.css";

type View = "learn" | "course" | "corpus" | "viz" | "models";

export default function App() {
  const [view, setView] = useState<View>("learn");
  const models = useModelSettings();

  return (
    <div className="app">
      <header className="product-header">
        <div className="product-brand">
          <span className="brand-mark">LF</span>
          <div>
            <strong>LearnFlow</strong>
            <span>ReasoningFlow / 可验证推理学习平台</span>
          </div>
        </div>
        <nav className="view-switch" aria-label="视图切换">
          <button
            className={view === "learn" ? "active" : ""}
            onClick={() => setView("learn")}
          >
            学习
          </button>
          <button
            className={view === "course" ? "active" : ""}
            onClick={() => setView("course")}
          >
            课程
          </button>
          <button
            className={view === "corpus" ? "active" : ""}
            onClick={() => setView("corpus")}
          >
            语料库
          </button>
          <button
            className={view === "viz" ? "active" : ""}
            onClick={() => setView("viz")}
          >
            可视化
          </button>
          <button className={view === "models" ? "active" : ""} onClick={() => setView("models")}>
            模型设置
          </button>
        </nav>
        <div className="product-actions">
          <div className="product-status">
            <span className="status-dot" />
            {models.effective(models.main).provider} / 模型可切换
          </div>
          <button
            className="theme-button"
            onClick={() => document.documentElement.classList.toggle("dark")}
            aria-label="切换主题"
          >
            明暗
          </button>
        </div>
      </header>
      <div className="app-view" hidden={view !== "learn"}><ReasoningWorkspace onOpenModels={() => setView("models")} /></div>
      {view === "course" ? <CourseManager /> : view === "corpus" ? <CorpusManager /> : view === "viz" ? <CompilerDemo /> : view === "models" ? <ModelSettings /> : null}
    </div>
  );
}
