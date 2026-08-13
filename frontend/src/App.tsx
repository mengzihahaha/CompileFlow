import { useCompiler } from "./hooks/useCompiler";
import Header from "./components/layout/Header";
import MainLayout from "./components/layout/MainLayout";
import ErrorPanel from "./components/layout/ErrorPanel";
import "./App.css";

export default function App() {
  const compiler = useCompiler();

  return (
    <div className="app">
      <Header phase={compiler.phase} phases={compiler.phases} />
      <MainLayout compiler={compiler} />
      <ErrorPanel error={compiler.error} />
    </div>
  );
}
