export interface Token {
  kind: string;
  value: string;
  line: number;
  col: number;
}

export interface Sample {
  id: string;
  name: string;
  description: string;
}

export interface DependencyAccess {
  array: string;
  index: string;
  affine: [number, number] | null;
  multi_dim: boolean;
}

export interface DependencyStatement {
  line: number | null;
  write: {
    kind: "array" | "scalar";
    array: string;
    index: string;
    affine: [number, number] | null;
    multi_dim: boolean;
  };
  reads: DependencyAccess[];
}

export interface DependencyEdge {
  type: "RAW" | "WAR" | "WAW";
  source: string;
  target: string;
  distance: number;
  description: string;
}

export interface DependencyResult {
  supported: boolean;
  multi_loop: boolean;
  loop_variable: string | null;
  start: string | null;
  bound: string | null;
  step: number;
  statements: DependencyStatement[];
  accesses: { role: "write" | "read"; array: string; index: string; affine: [number, number] | null }[];
  edges: DependencyEdge[];
  parallelizable: boolean | null;
  verdict: string;
  notes: string[];
}

export type ReasoningStrategy = "direct" | "structured" | "rag_structured";

export type ProviderKind = "deepseek" | "openai" | "qwen" | "gemini" | "anthropic" | "ollama" | "custom" | "mock";

export interface ModelCapabilities {
  image_input: boolean;
  structured_output: "json_schema" | "json_object" | "prompt";
  thinking: boolean;
  streaming: boolean;
  tool_calling: boolean;
  context_window: number | null;
}

export interface ModelConnection {
  provider: ProviderKind;
  model: string;
  base_url?: string | null;
  api_key?: string;
  capabilities?: ModelCapabilities | null;
}

export interface ProviderPreset {
  id: ProviderKind;
  label: string;
  base_url: string;
  default_model: string;
  models: { id: string; capabilities: ModelCapabilities }[];
}

export interface ModelCatalog {
  default: { provider: ProviderKind; model: string; base_url?: string; capabilities?: ModelCapabilities };
  providers: ProviderPreset[];
  notice: string;
}

export interface StudyAttachment {
  id: string;
  name: string;
  media_type: string;
  page_count: number;
  pages: { number: number; text: string; image_data_url: string | null }[];
  notes: string[];
}

export interface AttachmentSummary {
  name: string;
  page_count: number;
  image_pages: number[];
  processing: string;
  notes: string[];
}

export interface CourseQuestion {
  id: string;
  module: "lexing" | "syntax_ast" | "dependency" | "riscv" | "pipeline" | "rvv";
  title: string;
  prompt: string;
  kind: "multiple_choice" | "short_answer" | "analysis" | "coding";
  difficulty: "beginner" | "intermediate" | "advanced";
  knowledge_tags: string[];
}

export type ReasoningStepKind =
  | "interpret"
  | "recall_rule"
  | "derive"
  | "calculate"
  | "verify"
  | "conclude";

export interface ReasoningStep {
  id: string;
  sequence: number;
  kind: ReasoningStepKind;
  title: string;
  explanation: string;
  status: "valid" | "uncertain";
  citation_ids: string[];
}

export interface Citation {
  id: string;
  source: string;
  locator: string;
  quote: string;
  score: number;
  origin?: "corpus" | "attachment_text" | "attachment_image" | "attachment_recognition";
  page?: number | null;
}

export interface VerificationResult {
  status: "pass" | "fail" | "unknown";
  method: string;
  explanation: string;
  affected_step_ids: string[];
}

export interface StepDiagnosis {
  category: "uncertain_step" | "incorrect_conclusion" | "verification_unknown" | "none";
  explanation: string;
  correction: string | null;
  affected_step_ids: string[];
}

export interface ReasoningUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface ReasoningRun {
  id: string;
  status: "completed";
  question: string;
  question_id: string | null;
  strategy: ReasoningStrategy;
  answer: string;
  steps: ReasoningStep[];
  model: string;
  usage: ReasoningUsage;
  duration_ms: number;
  has_private_reasoning: boolean;
  citations: Citation[];
  verification: VerificationResult | null;
  diagnosis: StepDiagnosis | null;
  learner_verification: VerificationResult | null;
  learner_diagnosis: StepDiagnosis | null;
  provider?: string | null;
  attachments?: AttachmentSummary[];
  notices?: string[];
  model_calls?: {
    role: "teaching" | "recognition" | "format_repair";
    provider: string;
    model: string;
    usage: ReasoningUsage;
    material: string | null;
  }[];
}

export interface StrategyMetrics {
  strategy: ReasoningStrategy;
  runs: number;
  passed: number;
  failed: number;
  unknown: number;
  average_score: number;
  average_tokens: number;
  average_latency_ms: number;
  citation_coverage: number;
}

export interface EvaluationReport {
  run_count: number;
  question_count: number;
  strategies: StrategyMetrics[];
}

export interface CorpusDocument {
  id: string;
  title: string;
  description: string;
}

export interface CorpusChunk {
  id: string;
  source_id: string;
  locator: string;
  text: string;
  file_id?: string | null;
  file_path?: string | null;
  section?: string | null;
  page?: number | null;
}

export interface CorpusFile {
  id: string;
  source_id: string;
  relative_path: string;
  name: string;
  content_hash: string;
  original_hash?: string | null;
  media_type: string;
  page_count?: number | null;
  pending_pages: number[];
  notes: string[];
  chunk_count: number;
  updated_at: string;
}

export interface CorpusSnapshot {
  documents: CorpusDocument[];
  chunks: CorpusChunk[];
  files?: CorpusFile[];
}

export interface ImportedPage {
  number: number;
  text: string;
}

export interface ImportedFile {
  name: string;
  text: string;
  relative_path?: string | null;
  pages?: ImportedPage[];
  media_type?: string;
  page_count?: number | null;
  pending_pages?: number[];
  notes?: string[];
}

export interface CorpusImportResult {
  source_id: string;
  imported: number;
  skipped: string[];
  chunk_ids: string[];
}

export type ImportMode = "existing" | "new";

export interface ImportGroupInput {
  key: string;
  mode: ImportMode;
  source_id?: string | null;
  title?: string | null;
  description?: string;
  files: ImportedFile[];
}

export interface ImportFilePreview {
  path: string;
  status: "added" | "updated" | "unchanged" | "conflict" | "empty" | "needs_recognition";
  reason: string;
  chunks: number;
  pending_pages: number[];
  notes: string[];
}

export interface ImportGroupPreview {
  key: string;
  mode: ImportMode;
  source_id: string;
  source_title: string;
  files: ImportFilePreview[];
}

export interface ImportCounts {
  added: number;
  updated: number;
  unchanged: number;
  conflict: number;
  empty: number;
  needs_recognition: number;
  chunks: number;
}

export interface ImportPreview {
  preview_token: string;
  groups: ImportGroupPreview[];
  counts: ImportCounts;
}

export interface CourseModule {
  id: string;
  title: string;
  description: string;
  source_ids: string[];
}

export interface Course {
  id: string;
  title: string;
  description: string;
  modules: CourseModule[];
  question_count: number;
}

export interface RubricItem {
  criterion: string;
  points: number;
}

export interface QuestionValidator {
  kind: "exact" | "contains_all" | "numeric_range";
  expected?: string[];
  minimum?: number | null;
  maximum?: number | null;
}

export interface Question {
  id: string;
  module: string;
  title: string;
  prompt: string;
  kind: "multiple_choice" | "short_answer" | "analysis" | "coding";
  difficulty: "beginner" | "intermediate" | "advanced";
  knowledge_tags: string[];
  reference_answer: string;
  rubric: RubricItem[];
  hints: [string, string, string];
  source_ids: string[];
  validator: QuestionValidator | null;
}
