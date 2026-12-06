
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
