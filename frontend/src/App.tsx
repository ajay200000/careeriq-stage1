import CareerAnalysis from "./components/CareerAnalysis";
import AuthPanel from "./components/AuthPanel";
import RetrievalLab from "./components/RetrievalLab";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import {
  askCareerAssistant,
  checkBackendHealth,
  clearAuthToken,
  getAuthToken,
  getCurrentUser,
  getDocuments,
  uploadDocument,
  type AskResponse,
  type AuthUser,
  type DocumentSummary,
  type DocumentType,
  type RetrievalMode,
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

  const [user, setUser] = useState<AuthUser | null>(null);

  const [authReady, setAuthReady] = useState(false);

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

  const [question, setQuestion] = useState("");

  const [asking, setAsking] = useState(false);

  const [askResponse, setAskResponse] =
    useState<AskResponse | null>(null);

  const [askError, setAskError] = useState("");

  const [searchScope, setSearchScope] =
    useState<DocumentType | "all">("all");

  const [retrievalMode, setRetrievalMode] =
    useState<RetrievalMode>("hybrid");

  const [rerank, setRerank] = useState(false);

  const [topK, setTopK] = useState(5);

  const fileInputRef = useRef<HTMLInputElement>(null);


  // Restore an existing session from the stored access token.
  useEffect(() => {
    let active = true;

    async function restoreSession() {
      if (!getAuthToken()) {
        if (active) setAuthReady(true);
        return;
      }

      try {
        const current = await getCurrentUser();

        if (active) setUser(current);
      } catch {
        clearAuthToken();
      } finally {
        if (active) setAuthReady(true);
      }
    }

    void restoreSession();

    return () => {
      active = false;
    };
  }, []);


  // Check backend availability.
  useEffect(() => {
    let active = true;

    async function initialize() {
      try {
        const health = await checkBackendHealth();

        if (!active) return;

        setStatus("online");
        setService(health.service);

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


  // Load the signed-in user's document history.
  useEffect(() => {
    if (!user) {
      return;
    }

    let active = true;

    async function loadDocuments() {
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
    }

    void loadDocuments();

    return () => {
      active = false;
    };
  }, [user]);


  function handleLogout() {
    clearAuthToken();
    setUser(null);
    setDocuments([]);
    setAskResponse(null);
    setMessage("");
    setError("");
    setPreview("");
  }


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


  async function handleAsk(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setAskError("");
    setAskResponse(null);

    if (!question.trim()) {
      setAskError("Please enter a question.");
      return;
    }

    setAsking(true);

    try {

      const result = await askCareerAssistant(
        question,
        searchScope === "all"
          ? undefined
          : searchScope,
        {
          topK,
          retrievalMode,
          rerank,
        }
      );

      setAskResponse(result);

    } catch (error) {

      setAskError(
        error instanceof Error
          ? error.message
          : "Unable to generate answer."
      );

    } finally {

      setAsking(false);

    }
  }


  if (!authReady) {
    return (
      <main className="app">
        <div className="container">
          <p className="auth-loading">
            Checking your session...
          </p>
        </div>
      </main>
    );
  }


  if (!user) {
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

            <span
              className={`status ${status}`}
              title={service || undefined}
            >
              API: {status.toUpperCase()}
            </span>
          </header>

          <AuthPanel onAuthenticated={setUser} />

          <footer>
            CareerIQ · Hybrid RAG & Career Intelligence
          </footer>

        </div>
      </main>
    );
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

          <div className="header-actions">
            <span
              className={`status ${status}`}
              title={service || undefined}
            >
              API: {status.toUpperCase()}
            </span>

            <span className="account-email">
              {user.email}
            </span>

            <button
              type="button"
              className="logout-button"
              onClick={handleLogout}
            >
              Sign out
            </button>
          </div>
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


        <section className="panel">

          <h2>Ask CareerIQ</h2>

          <p className="subtitle">
            Ask questions about your uploaded resumes
            and job descriptions.
          </p>

          <form onSubmit={handleAsk}>

            <label>
              Search scope

              <select
                value={searchScope}
                onChange={(event) =>
                  setSearchScope(
                    event.target.value as DocumentType | "all"
                  )
                }
              >
                <option value="all">
                  All documents
                </option>

                <option value="resume">
                  Resumes only
                </option>

                <option value="job_description">
                  Job descriptions only
                </option>
              </select>
            </label>

            <div className="inline-controls">

              <label>
                Retrieval strategy

                <select
                  value={retrievalMode}
                  onChange={(event) =>
                    setRetrievalMode(
                      event.target.value as RetrievalMode
                    )
                  }
                >
                  <option value="hybrid">
                    Hybrid (vector + BM25)
                  </option>

                  <option value="vector">
                    Vector only
                  </option>

                  <option value="bm25">
                    BM25 only
                  </option>
                </select>
              </label>

              <label>
                Results (top k)

                <input
                  type="number"
                  min={1}
                  max={10}
                  value={topK}
                  onChange={(event) =>
                    setTopK(
                      Math.min(
                        10,
                        Math.max(
                          1,
                          Number(event.target.value) || 1
                        )
                      )
                    )
                  }
                />
              </label>

            </div>

            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={rerank}
                onChange={(event) =>
                  setRerank(event.target.checked)
                }
              />
              Rerank results
            </label>

            <label>
              Your question

              <textarea
                rows={3}
                value={question}
                onChange={(event) =>
                  setQuestion(event.target.value)
                }
                placeholder="What technical skills does the candidate have?"
              />
            </label>

            <button
              type="submit"
              disabled={asking || !question.trim()}
            >
              {asking
                ? "Generating answer..."
                : "Ask CareerIQ"}
            </button>

          </form>

          {askError && (
            <p className="error-message">
              {askError}
            </p>
          )}

          {askResponse && (

            <div className="answer-section">

              <h3>AI Response</h3>

              <p>
                {askResponse.answer}
              </p>

              <p className="retrieval-summary">
                Retrieved with{" "}
                <strong>{askResponse.retrieval.mode}</strong>
                {" · "}
                {askResponse.retrieval.reranked
                  ? `reranked (${askResponse.retrieval.rerank_strategy})`
                  : "no rerank"}
                {" · "}
                {askResponse.retrieved_count} chunks
              </p>

              {askResponse.insufficient_evidence ? (
                <p className="error-message">
                  Supporting evidence was insufficient.
                </p>
              ) : (
                <>
                  <h3>Supporting Documents</h3>

                  {askResponse.citations.map((citation) => (
                    <div
                      className="citation-card"
                      key={citation.source_id}
                    >

                      <strong>
                        [{citation.source_id}]{" "}
                        {citation.filename}
                      </strong>

                      <p>
                        Document: {citation.document_type}
                      </p>

                      <p>
                        Page: {citation.page_number ?? "N/A"}
                      </p>

                      <blockquote>
                        {citation.excerpt}
                      </blockquote>

                    </div>
                  ))}
                </>
              )}

            </div>
          )}

        </section>

        <RetrievalLab />

        <CareerAnalysis />

        <footer>
          CareerIQ · Hybrid RAG & Career Intelligence
        </footer>

      </div>
    </main>
  );
}

export default App;

