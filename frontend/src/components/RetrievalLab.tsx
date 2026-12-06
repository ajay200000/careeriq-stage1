import {
  useState,
  type FormEvent,
} from "react";

import {
  runRetrievalEvaluation,
  searchDocuments,
  type EvaluationResponse,
  type RetrievalMode,
  type SearchResponse,
} from "../lib/api";


const RETRIEVAL_MODES: Array<{
  value: RetrievalMode;
  label: string;
}> = [
  { value: "hybrid", label: "Hybrid (vector + BM25)" },
  { value: "vector", label: "Vector only" },
  { value: "bm25", label: "BM25 only" },
];


const METRICS: Array<{
  key: string;
  label: string;
}> = [
  { key: "precision_at_k", label: "P@k" },
  { key: "recall_at_k", label: "R@k" },
  { key: "mrr", label: "MRR" },
  { key: "ndcg_at_k", label: "nDCG@k" },
  { key: "hit_rate", label: "Hit rate" },
];


function formatMetric(
  value: number | null | undefined
): string {

  if (typeof value !== "number") {
    return "—";
  }

  return value.toFixed(3);
}


function RetrievalLab() {

  const [query, setQuery] = useState(
    "Python FastAPI backend experience"
  );

  const [mode, setMode] =
    useState<RetrievalMode>("hybrid");

  const [topK, setTopK] = useState(5);

  const [rerank, setRerank] = useState(true);

  const [searching, setSearching] = useState(false);

  const [searchResponse, setSearchResponse] =
    useState<SearchResponse | null>(null);

  const [evaluating, setEvaluating] = useState(false);

  const [evaluation, setEvaluation] =
    useState<EvaluationResponse | null>(null);

  const [error, setError] = useState("");


  async function handleSearch(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault();

    setError("");
    setSearchResponse(null);

    if (!query.trim()) {
      setError("Please enter a search query.");
      return;
    }

    setSearching(true);

    try {

      const result = await searchDocuments(
        query,
        {
          topK,
          retrievalMode: mode,
          rerank,
        }
      );

      setSearchResponse(result);

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Retrieval failed."
      );

    } finally {

      setSearching(false);

    }
  }


  async function handleEvaluate() {

    setError("");
    setEvaluating(true);

    try {

      const result = await runRetrievalEvaluation(topK);

      setEvaluation(result);

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Evaluation failed."
      );

    } finally {

      setEvaluating(false);

    }
  }


  return (
    <section className="panel">

      <h2>Retrieval Laboratory</h2>

      <p className="subtitle">
        Compare vector, BM25 and hybrid retrieval,
        inspect fused rankings, and evaluate
        retrieval quality against the bundled dataset.
      </p>

      <form onSubmit={handleSearch}>

        <div className="inline-controls">

          <label>
            Retrieval strategy

            <select
              value={mode}
              onChange={(event) =>
                setMode(
                  event.target.value as RetrievalMode
                )
              }
            >
              {RETRIEVAL_MODES.map((option) => (
                <option
                  key={option.value}
                  value={option.value}
                >
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label>
            Results (top k)

            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(event) =>
                setTopK(
                  Math.min(
                    20,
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
          Rerank candidates
        </label>

        <label>
          Query

          <input
            type="text"
            value={query}
            onChange={(event) =>
              setQuery(event.target.value)
            }
            placeholder="Which skills match this role?"
          />
        </label>

        <div className="button-row">

          <button
            type="submit"
            disabled={searching || !query.trim()}
          >
            {searching
              ? "Retrieving..."
              : "Run Retrieval"}
          </button>

          <button
            type="button"
            className="secondary-button"
            onClick={handleEvaluate}
            disabled={evaluating}
          >
            {evaluating
              ? "Evaluating..."
              : "Run Evaluation"}
          </button>

        </div>

      </form>

      {error && (
        <p className="error-message">
          {error}
        </p>
      )}

      {searchResponse && (

        <div className="lab-results">

          <h3>
            Results · {searchResponse.retrieval_mode}
            {" · "}
            {searchResponse.total_results} chunks
            {searchResponse.reranked && " · reranked"}
          </h3>

          {searchResponse.results.length === 0 ? (
            <p className="empty-state">
              No matching chunks were retrieved.
            </p>
          ) : (
            <div className="result-list">

              {searchResponse.results.map((result) => (

                <article
                  className="result-card"
                  key={result.chunk_id}
                >

                  <div className="result-heading">
                    <strong>
                      #{result.final_rank ?? "—"}{" "}
                      {result.filename}
                    </strong>

                    <span>
                      page {result.page_number ?? "N/A"}
                      {" · "}
                      chunk {result.chunk_index}
                    </span>
                  </div>

                  <div className="result-meta">

                    {result.retrieval_sources.map(
                      (source) => (
                        <span key={source}>
                          {source}
                        </span>
                      )
                    )}

                    {result.rrf_score !== null && (
                      <span>
                        RRF {result.rrf_score.toFixed(4)}
                      </span>
                    )}

                    {result.cosine_similarity !== null && (
                      <span>
                        cosine{" "}
                        {result.cosine_similarity.toFixed(3)}
                      </span>
                    )}

                    {result.bm25_score !== null && (
                      <span>
                        BM25 {result.bm25_score.toFixed(3)}
                      </span>
                    )}

                    {result.rerank_score !== null && (
                      <span>
                        rerank{" "}
                        {result.rerank_score.toFixed(3)}
                      </span>
                    )}

                  </div>

                  <p className="result-text">
                    {result.text}
                  </p>

                </article>
              ))}

            </div>
          )}

        </div>
      )}

      {evaluation && (

        <div className="lab-results">

          <h3>
            Retrieval evaluation · top {evaluation.top_k}
            {" · "}
            {evaluation.query_count} queries
            {" · "}
            {evaluation.corpus_size} chunks
          </h3>

          <p className="retrieval-summary">
            Best configuration:{" "}
            <strong>{evaluation.best_config ?? "—"}</strong>
          </p>

          <table className="metrics-table">

            <thead>
              <tr>
                <th>Configuration</th>
                {METRICS.map((metric) => (
                  <th key={metric.key}>
                    {metric.label}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {evaluation.configs.map((config) => (
                <tr
                  key={config.name}
                  className={
                    config.name === evaluation.best_config
                      ? "best"
                      : undefined
                  }
                >
                  <td>
                    {config.name}
                    {config.rerank && " + rerank"}
                  </td>

                  {METRICS.map((metric) => (
                    <td key={metric.key}>
                      {formatMetric(
                        config.aggregate[metric.key]
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>

          </table>

          <p className="hint">
            P@k: precision at k · R@k: recall at k ·
            MRR: mean reciprocal rank · nDCG@k:
            ranking quality.
          </p>

        </div>
      )}

    </section>
  );
}


export default RetrievalLab;
