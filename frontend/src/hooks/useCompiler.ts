import { useState, useCallback } from "react";
import { useWebSocket } from "./useWebSocket";
import type { CompilerStep, CompilerPhase } from "../types";

const ALL_PHASES = [
  "lexer", "nfa", "dfa", "ll1_parser", "lr_parser", "ast",
  "semantic", "dependency", "loop_transform", "vectorize",
  "parallelize", "pipeline", "dag_schedule", "register_alloc",
];

export interface CompilerState {
  source: string;
  phase: CompilerPhase;
  step: number;
  totalSteps: number;
  isPlaying: boolean;
  speed: number;
  data: Record<string, unknown> | null;
  error: string | null;
  phases: string[];
}

export function useCompiler() {
  const [state, setState] = useState<CompilerState>({
    source: "",
    phase: "lexer",
    step: 0,
    totalSteps: 0,
    isPlaying: false,
    speed: 200,
    data: null,
    error: null,
    phases: ALL_PHASES,
  });

  const onMessage = useCallback((msg: CompilerStep) => {
    setState((prev) => ({
      ...prev,
      phase: msg.phase as CompilerPhase,
      step: msg.step,
      totalSteps: msg.total_steps,
      data: msg.data,
      error: msg.type === "error" ? String(msg.data.message || "") : prev.error,
      isPlaying: msg.type === "phase_done" ? false : prev.isPlaying,
    }));
  }, []);

  const send = useWebSocket(onMessage);

  const setSource = useCallback((source: string) => {
    setState((prev) => ({ ...prev, source }));
  }, []);

  const doCompile = useCallback(() => {
    setState((prev) => ({ ...prev, error: null }));
    send({ cmd: "compile", source: state.source });
  }, [send, state.source]);

  const doStep = useCallback(() => send({ cmd: "step" }), [send]);
  const doPlay = useCallback(() => {
    setState((prev) => ({ ...prev, isPlaying: true }));
    send({ cmd: "play", speed: state.speed });
  }, [send, state.speed]);
  const doPause = useCallback(() => {
    setState((prev) => ({ ...prev, isPlaying: false }));
    send({ cmd: "pause" });
  }, [send]);
  const doReset = useCallback(() => {
    setState((prev) => ({ ...prev, isPlaying: false, error: null }));
    send({ cmd: "reset" });
  }, [send]);
  const doJump = useCallback(
    (phase: string) => send({ cmd: "jump", phase }),
    [send]
  );

  return {
    ...state,
    setSource,
    doCompile,
    doStep,
    doPlay,
    doPause,
    doReset,
    doJump,
  };
}
