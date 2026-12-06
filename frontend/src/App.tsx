
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import {
  checkBackendHealth,
  getDocuments,
  uploadDocument,
  type DocumentSummary,
  type DocumentType,
} from "./lib/api";

import "./App.css";


function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}


function App() {
  const [status, setStatus] = useState<
    "checking" | "online" | "offline"
  >("checking");

  const [service, setService] = useState("");

  const [documentType, setDocumentType] =
    useState<DocumentType>("resume");

  const [selectedFile, setSelectedFile] =
    useState<File | null>(null);

  const [documents, setDocuments] =
    useState<DocumentSummary[]>([]);

  const [uploading, setUploading] = useState(false);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const [preview, setPreview] = useState("");

  const fileInputRef = useRef<HTMLInputElement>(null);


  // Initialize backend connection and document history.
  useEffect(() => {
    let active = true;

    async function initialize() {
      try {
        const health = await checkBackendHealth();

        if (!active) return;

        setStatus("online");
        setService(health.service);

        try {
          const result = await getDocuments();

          if (active) {
            setDocuments(result);
          }
        } catch (err) {
          if (active) {
            setError(
              err instanceof Error
                ? err.message
                : "Unable to load documents."
            );
          }
        }

      } catch {
        if (active) {
          setStatus("offline");
        }
      }
    }

    void initialize();

    return () => {
      active = false;
    };
  }, []);


  async function handleUpload(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setMessage("");
    setError("");
    setPreview("");

    if (!selectedFile) {
      setError("Please select a document.");
      return;
    }

    if (!/\.(pdf|docx)$/i.test(selectedFile.name)) {
      setError("Only PDF and DOCX are supported.");
      return;
    }

    if (selectedFile.size > 10 * 1024 * 1024) {
      setError("Maximum upload size is 10 MB.");
      return;
    }

    setUploading(true);

    try {
      const result = await uploadDocument(
        selectedFile,
        documentType
      );

      setDocuments((previous) => [
        result,
        ...previous,
      ]);

      setPreview(result.text_preview);

      setMessage(
        "Document uploaded and text extracted successfully."
      );

      setSelectedFile(null);

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Document upload failed."
      );

    } finally {
      setUploading(false);
    }
  }


  return (
    <main className="app">
      <div className="container">

        <header className="header">
          <div>
            <h1>CareerIQ</h1>
            <p>
              AI-powered Career Intelligence Assistant
            </p>
          </div>

          <span className={`status ${status}`}>
            API: {status.toUpperCase()}
          </span>
        </header>


        <section className="panel">
          <h2>Upload Documents</h2>

          <p className="subtitle">
            Upload your resume or job descriptions
            for AI-powered analysis.
          </p>

          <form onSubmit={handleUpload}>

            <label>
              Document category

              <select
                value={documentType}
                onChange={(event) =>
                  setDocumentType(
                    event.target.value as DocumentType
                  )
                }
              >
                <option value="resume">
                  Resume
                </option>

                <option value="job_description">
                  Job Description
                </option>
              </select>
            </label>


            <label>
              Choose document

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx"
                onChange={(event) =>
                  setSelectedFile(
                    event.target.files?.[0] ?? null
                  )
                }
              />
            </label>

            <p className="hint">
              Supported formats: PDF, DOCX. Maximum size: 10 MB.
            </p>

            {selectedFile && (
              <p className="selected-file">
                Selected: {selectedFile.name}
                {" · "}
                {formatFileSize(selectedFile.size)}
              </p>
            )}

            <button
              type="submit"
              disabled={
                !selectedFile ||
                uploading ||
                status !== "online"
              }
            >
              {uploading
                ? "Processing document..."
                : "Upload and Extract Text"}
            </button>

          </form>

          {message && (
            <p className="success-message">
              {message}
            </p>
          )}

          {error && (
            <p className="error-message">
              {error}
            </p>
          )}
        </section>


        {preview && (
          <section className="panel">
            <h2>Extracted Text Preview</h2>

            <pre className="preview">
              {preview}
            </pre>
          </section>
        )}


        <section className="panel">
          <div className="section-heading">
            <h2>Uploaded Documents</h2>

            <span className="count">
              {documents.length} documents
            </span>
          </div>

          {documents.length === 0 ? (
            <p className="empty-state">
              No documents uploaded yet.
            </p>
          ) : (
            <div className="document-list">

              {documents.map((document) => (
                <div
                  className="document-item"
                  key={document.id}
                >
                  <div>
                    <strong>
                      {document.filename}
                    </strong>

                    <p>
                      {document.document_type === "resume"
                        ? "Resume"
                        : "Job Description"}
                      {" · "}
                      {formatFileSize(
                        document.file_size_bytes
                      )}
                    </p>
                  </div>

                  <div className="document-meta">
                    {document.character_count.toLocaleString()}
                    {" characters"}
                    <br />
                    {document.page_count ?? "N/A"} pages
                  </div>
                </div>
              ))}

            </div>
          )}
        </section>

        <footer>
          CareerIQ · Document Ingestion Engine
        </footer>

      </div>
    </main>
  );
}

export default App;

