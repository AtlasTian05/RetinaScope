export interface Quality {
  overall: "ok" | "warn" | "fail";
  checks: { name: string; status: string; value: string; note: string }[];
}
export interface Case {
  id: string;
  title: string;
  created_at: string;
  images: Record<string, string>;
  quality: Record<string, Quality>;
  analyses?: Analysis[];
}
export interface Prediction {
  labels: string[];
  probs: number[];
  preds: number[];
  thresholds: number[];
  model_version: string;
  device: string;
  tta_enabled: boolean;
  inference_ms: number;
  preprocessing_version: string;
  scope: string;
}
export interface Analysis {
  id: string;
  case_id: string;
  created_at: string;
  result: Prediction;
  cams: Record<string, string>;
}
export interface Evidence {
  reference: string;
  citation_id: string;
  source: string;
  title: string;
  text: string;
  score: number;
  provenance?: string;
}
export interface ChatMessage {
  id?: string;
  role: "user" | "assistant";
  content: string;
  evidence: Evidence[];
  metadata?: Record<string, unknown>;
}
export interface Conversation {
  id: string;
  case_id: string | null;
  analysis_id: string | null;
  messages?: ChatMessage[];
}
export interface Review {
  id: string;
  analysis_id: string | null;
  created_at: string;
  correct: boolean;
  flagged: boolean;
  confidence: number | null;
  comment: string;
  result: Prediction;
}
export interface GraphNode {
  id: string;
  label: string;
  kind: string;
  x: number;
  y: number;
  r: number;
  label_code?: string;
  active: boolean;
}
export interface MedicalGraph {
  nodes: GraphNode[];
  edges: { source: string; target: string }[];
}
export interface Capabilities {
  inference: { available: boolean; device: string };
  retrieval: {
    mode: string;
    index_built: boolean;
    current: boolean;
    documents: number;
    reason: string;
  };
  generation: { configured: boolean; provider: string; model: string };
  samples: boolean;
}
export const names: Record<string, string> = {
  N: "未见特定异常",
  D: "糖尿病视网膜病变",
  G: "青光眼",
  C: "白内障",
  A: "黄斑变性",
  H: "高血压视网膜病变",
  M: "病理性近视",
  O: "其他异常",
};
