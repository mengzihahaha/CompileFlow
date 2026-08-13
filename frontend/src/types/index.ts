export interface Token {
  kind: string;
  value: string;
  line: number;
  col: number;
}

export interface ASTNode {
  kind: string;
  value: string | null;
  children: ASTNode[];
  attributes: Record<string, unknown>;
}

export interface CompilerStep {
  type: "step_update" | "phase_done" | "error";
  phase: string;
  step: number;
  total_steps: number;
  data: Record<string, unknown>;
}

export interface WsRequest {
  cmd: "compile" | "step" | "play" | "pause" | "reset" | "jump";
  source?: string;
  phase?: string;
  speed?: number;
}

export interface Sample {
  id: string;
  name: string;
  description: string;
}

export type CompilerPhase =
  | "lexer"
  | "nfa"
  | "dfa"
  | "ll1_parser"
  | "lr_parser"
  | "ast"
  | "semantic"
  | "dependency"
  | "loop_transform"
  | "vectorize"
  | "parallelize"
  | "pipeline"
  | "dag_schedule"
  | "register_alloc";
