
const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  "http://127.0.0.1:8000";

export interface HealthResponse {
  status: string;
  service: string;
}

export type DocumentType =
  | "resume"
  | "job_description";

export interface DocumentSummary {
  id: string;
  filename: string;
  document_type: DocumentType;
  file_extension: string;
  file_size_bytes: number;
  page_count: number | null;
  character_count: number;
  created_at: string;
}

export interface DocumentUploadResponse
  extends DocumentSummary {
  text_preview: string;
}


async function checkResponse(response: Response) {
  if (!response.ok) {
    let message = `Request failed: ${response.status}`;

    try {
      const result = await response.json();

      if (result.detail) {
        message = result.detail;
      }
    } catch {
      // Keep the default error message.
    }

    throw new Error(message);
  }
}


export async function checkBackendHealth():
  Promise<HealthResponse> {

  const response = await fetch(
    `${API_BASE_URL}/health`
  );

  await checkResponse(response);

  return response.json();
}


export async function getDocuments():
  Promise<DocumentSummary[]> {

  const response = await fetch(
    `${API_BASE_URL}/api/v1/documents`
  );

  await checkResponse(response);

  return response.json();
}


export async function uploadDocument(
  file: File,
  documentType: DocumentType
): Promise<DocumentUploadResponse> {

  const formData = new FormData();

  formData.append("file", file);
  formData.append("document_type", documentType);

  const response = await fetch(
    `${API_BASE_URL}/api/v1/documents/upload`,
    {
      method: "POST",
      body: formData,
    }
  );

  await checkResponse(response);

  return response.json();
}



export interface Citation {
  source_id: string;
  document_id: string;
  filename: string;
  document_type: string;
  page_number: number | null;
  chunk_index: number;
  excerpt: string;
}

export interface AskResponse {
  answer: string;
  insufficient_evidence: boolean;
  citations: Citation[];
  retrieved_count: number;
  model: string;
  retrieval: RetrievalSummary;
}

export type RetrievalMode =
  | "vector"
  | "bm25"
  | "hybrid";

export type RerankStrategy =
  | "lexical"
  | "cross_encoder"
  | "none";

export interface RetrievalSummary {
  mode: string;
  reranked: boolean;
  rerank_strategy: string | null;
}

export interface RetrievalOptions {
  topK?: number;
  retrievalMode?: RetrievalMode;
  rerank?: boolean;
  rerankStrategy?: RerankStrategy;
}

export async function askCareerAssistant(
  query: string,
  documentType?: DocumentType,
  options: RetrievalOptions = {}
): Promise<AskResponse> {

  const response = await fetch(
    `${API_BASE_URL}/api/v1/rag/ask`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        query,
        top_k: options.topK ?? 5,
        document_type: documentType,
        retrieval_mode:
          options.retrievalMode ?? "hybrid",
        rerank: options.rerank ?? false,
        rerank_strategy:
          options.rerankStrategy ?? "lexical",
      }),
    }
  );

  await checkResponse(response);

  return response.json();
}



export interface CareerSkillDetail {
  skill: string;
  normalized_skill: string;
  importance: string;
  matched: boolean;
  candidate_evidence: string | null;
  job_evidence: string;
  weight: number;
}

export interface CareerAnalysisResponse {
  analysis_id: string;

  overall_fit_score: number | null;

  score_status: string;

  score_method: string;

  matching: {
    skill_score: number | null;
    required_skill_coverage: number | null;
    preferred_skill_coverage: number | null;
    total_job_skills: number;
    matched_skill_count: number;
    missing_required_skills: string[];
    missing_preferred_skills: string[];
    skill_details: CareerSkillDetail[];
  };

  experience_analysis: {
    candidate_years: number | null;
    required_years: number | null;
    experience_score: number | null;
  };

  extraction_warnings: string[];
}


export async function analyzeResume(
  resumeDocumentId: string,
  jobDocumentId: string,
  forceReextract = false
): Promise<CareerAnalysisResponse> {

  const response = await fetch(
    `${API_BASE_URL}/api/v1/career/match`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        resume_document_id: resumeDocumentId,
        job_document_id: jobDocumentId,
        force_reextract: forceReextract,
      }),
    }
  );

  await checkResponse(response);

  return response.json();
}


export interface SearchResult {
  chunk_id: string;
  document_id: string;
  filename: string;
  document_type: string;
  chunk_index: number;
  page_number: number | null;
  text: string;
  cosine_similarity: number | null;
  bm25_score: number | null;
  rrf_score: number | null;
  rerank_score: number | null;
  vector_rank: number | null;
  bm25_rank: number | null;
  final_rank: number | null;
  retrieval_mode: string | null;
  retrieval_sources: string[];
  reranked: boolean;
  rerank_strategy: string | null;
}

export interface SearchResponse {
  query: string;
  retrieval_mode: string;
  reranked: boolean;
  total_results: number;
  results: SearchResult[];
}

export async function searchDocuments(
  query: string,
  options: RetrievalOptions = {}
): Promise<SearchResponse> {

  const response = await fetch(
    `${API_BASE_URL}/api/v1/rag/search`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        query,
        top_k: options.topK ?? 5,
        retrieval_mode:
          options.retrievalMode ?? "hybrid",
        rerank: options.rerank ?? false,
        rerank_strategy:
          options.rerankStrategy ?? "lexical",
      }),
    }
  );

  await checkResponse(response);

  return response.json();
}


export interface EvaluationConfigResult {
  name: string;
  retrieval_mode: string;
  rerank: boolean;
  rerank_strategy: string;
  aggregate: Record<string, number | null>;
  per_query: Array<{
    query_id: string;
    query: string;
    total_relevant: number;
    metrics: Record<string, number>;
  }>;
}

export interface EvaluationResponse {
  top_k: number;
  query_count: number;
  corpus_size: number;
  best_config: string | null;
  configs: EvaluationConfigResult[];
}

export async function runRetrievalEvaluation(
  topK = 5
): Promise<EvaluationResponse> {

  const response = await fetch(
    `${API_BASE_URL}/api/v1/rag/evaluate`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({ top_k: topK }),
    }
  );

  await checkResponse(response);

  return response.json();
}
