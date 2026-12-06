import {
  useState,
  type FormEvent,
} from "react";

import {
  loginAccount,
  registerAccount,
  type AuthUser,
} from "../lib/api";


interface AuthPanelProps {
  onAuthenticated: (user: AuthUser) => void;
}


function AuthPanel({ onAuthenticated }: AuthPanelProps) {

  const [mode, setMode] = useState<"login" | "register">(
    "login"
  );

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");


  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");

    if (!email.trim() || !password) {
      setError("Email and password are required.");
      return;
    }

    if (mode === "register" && password.length < 10) {
      setError("Password must be at least 10 characters.");
      return;
    }

    setSubmitting(true);

    try {

      const result =
        mode === "register"
          ? await registerAccount(
              email.trim(),
              password,
              fullName.trim()
            )
          : await loginAccount(email.trim(), password);

      onAuthenticated(result.user);

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Authentication failed."
      );

    } finally {

      setSubmitting(false);

    }
  }


  return (
    <section className="panel auth-panel">

      <h2>
        {mode === "login"
          ? "Sign in to CareerIQ"
          : "Create your CareerIQ account"}
      </h2>

      <p className="subtitle">
        Documents, analyses and retrieval results are private
        to your account.
      </p>

      <form onSubmit={handleSubmit}>

        {mode === "register" && (
          <label>
            Full name

            <input
              type="text"
              value={fullName}
              maxLength={120}
              autoComplete="name"
              onChange={(event) =>
                setFullName(event.target.value)
              }
            />
          </label>
        )}

        <label>
          Email

          <input
            type="email"
            value={email}
            required
            autoComplete="email"
            onChange={(event) =>
              setEmail(event.target.value)
            }
          />
        </label>

        <label>
          Password

          <input
            type="password"
            value={password}
            required
            minLength={mode === "register" ? 10 : 1}
            autoComplete={
              mode === "register"
                ? "new-password"
                : "current-password"
            }
            onChange={(event) =>
              setPassword(event.target.value)
            }
          />
        </label>

        {mode === "register" && (
          <p className="hint">
            Use at least 10 characters.
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
        >
          {submitting
            ? "Please wait..."
            : mode === "login"
              ? "Sign in"
              : "Create account"}
        </button>

      </form>

      {error && (
        <p className="error-message">{error}</p>
      )}

      <p className="auth-switch">
        {mode === "login"
          ? "New to CareerIQ?"
          : "Already have an account?"}

        {" "}

        <button
          type="button"
          className="link-button"
          onClick={() => {
            setMode(
              mode === "login" ? "register" : "login"
            );
            setError("");
          }}
        >
          {mode === "login"
            ? "Create an account"
            : "Sign in"}
        </button>
      </p>

    </section>
  );
}


export default AuthPanel;
