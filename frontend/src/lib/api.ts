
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
}

export async function askCareerAssistant(
  query: string,
  documentType?: DocumentType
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
        top_k: 5,
        document_type: documentType,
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
