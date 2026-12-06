
import { useEffect, useState } from "react";

import {
  getDocuments,
  analyzeResume,
  type DocumentSummary,
  type CareerAnalysisResponse,
} from "../lib/api";


function CareerAnalysis() {

  const [documents, setDocuments] = useState<
    DocumentSummary[]
  >([]);

  const [resumeId, setResumeId] = useState("");

  const [jobId, setJobId] = useState("");

  const [analysis, setAnalysis] = useState<
    CareerAnalysisResponse | null
  >(null);

  const [loading, setLoading] = useState(false);

  const [error, setError] = useState("");


  useEffect(() => {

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

  }, []);


  const resumes = documents.filter(
    (document) =>
      document.document_type === "resume"
  );

  const jobs = documents.filter(
    (document) =>
      document.document_type === "job_description"
  );


  async function handleAnalysis() {

    setError("");
    setAnalysis(null);

    if (!resumeId || !jobId) {

      setError(
        "Please select a resume and job description."
      );

      return;
    }

    setLoading(true);

    try {

      const result = await analyzeResume(
        resumeId,
        jobId
      );

      setAnalysis(result);

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Analysis failed."
      );

    } finally {

      setLoading(false);

    }
  }


  return (

    <section className="panel">

      <h2>Career Intelligence</h2>

      <p className="subtitle">
        Compare candidate qualifications
        against job requirements.
      </p>


      <div className="career-form">

        <label>
          Select Resume

          <select
            value={resumeId}
            onChange={(event) =>
              setResumeId(event.target.value)
            }
          >

            <option value="">
              Choose resume
            </option>

            {resumes.map((document) => (

              <option
                key={document.id}
                value={document.id}
              >
                {document.filename}
              </option>

            ))}

          </select>

        </label>


        <label>
          Select Job Description

          <select
            value={jobId}
            onChange={(event) =>
              setJobId(event.target.value)
            }
          >

            <option value="">
              Choose job description
            </option>

            {jobs.map((document) => (

              <option
                key={document.id}
                value={document.id}
              >
                {document.filename}
              </option>

            ))}

          </select>

        </label>


        <button
          onClick={handleAnalysis}
          disabled={
            loading ||
            !resumeId ||
            !jobId
          }
        >
          {loading
            ? "Analyzing..."
            : "Analyze Job Fit"}
        </button>

      </div>


      {error && (
        <p className="error-message">
          {error}
        </p>
      )}


      {analysis && (

        <div className="analysis-result">

          <h3>Analysis Result</h3>

          <div className="score-card">

            <span>Overall Job Fit</span>

            <strong>
              {analysis.overall_fit_score === null
                ? "Not available"
                : `${analysis.overall_fit_score}%`}
            </strong>

            <span>
              {analysis.score_status.toUpperCase()}
            </span>

          </div>


          <p className="hint">
            {analysis.score_method}
          </p>


          <div className="score-grid">

            <div>
              <strong>
                {analysis.matching.skill_score ?? "N/A"}%
              </strong>

              <span>Skill coverage score</span>
            </div>

            <div>
              <strong>
                {analysis.matching.required_skill_coverage ?? "N/A"}
                {analysis.matching.required_skill_coverage !== null
                  ? "%"
                  : ""}
              </strong>

              <span>Required skill coverage</span>
            </div>

            <div>
              <strong>
                {analysis.matching.preferred_skill_coverage ?? "N/A"}
                {analysis.matching.preferred_skill_coverage !== null
                  ? "%"
                  : ""}
              </strong>

              <span>Preferred skill coverage</span>
            </div>

          </div>


          <h3>Skill Gap Analysis</h3>

          {analysis.matching.skill_details.map(
            (item) => (

              <div
                key={`${item.normalized_skill}-${item.importance}`}
                className={`skill-row ${
                  item.matched ? "matched" : "missing"
                }`}
              >

                <div>
                  <strong>{item.skill}</strong>

                  <span>
                    {item.importance}
                  </span>
                </div>

                <strong>
                  {item.matched
                    ? "Matched"
                    : "Not evidenced"}
                </strong>

                {item.candidate_evidence && (
                  <p>
                    Candidate evidence:{" "}
                    {item.candidate_evidence}
                  </p>
                )}

                <p>
                  JD evidence: {item.job_evidence}
                </p>

              </div>

            )
          )}


          <h3>Missing Required Skills</h3>

          {analysis.matching.missing_required_skills.length ? (

            <ul>
              {analysis.matching.missing_required_skills.map(
                (skill) => (
                  <li key={skill}>{skill}</li>
                )
              )}
            </ul>

          ) : (
            <p>No missing required skills were identified.</p>
          )}


          <h3>Experience Alignment</h3>

          <p>
            Candidate experience:{" "}
            {analysis.experience_analysis.candidate_years ?? "Not stated"}
          </p>

          <p>
            Required experience:{" "}
            {analysis.experience_analysis.required_years ?? "Not stated"}
          </p>

          <p>
            Experience score:{" "}
            {analysis.experience_analysis.experience_score ?? "Not assessed"}
            {analysis.experience_analysis.experience_score !== null
              ? "%"
              : ""}
          </p>


          {analysis.extraction_warnings.length > 0 && (

            <div className="error-message">

              {analysis.extraction_warnings.map(
                (warning) => (
                  <p key={warning}>{warning}</p>
                )
              )}

            </div>

          )}

        </div>

      )}

    </section>

  );
}


export default CareerAnalysis;
