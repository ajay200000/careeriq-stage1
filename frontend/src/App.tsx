
import { useEffect, useState } from "react";
import { checkBackendHealth } from "./lib/api";
import "./App.css";

type BackendStatus = "checking" | "online" | "offline";

function App() {
  const [status, setStatus] = useState<BackendStatus>("checking");
  const [service, setService] = useState("");

  useEffect(() => {
    let active = true;

    async function verifyBackend() {
      try {
        const result = await checkBackendHealth();

        if (active) {
          setStatus("online");
          setService(result.service);
        }
      } catch (error) {
        if (active) {
          setStatus("offline");
          console.error("Backend connection failed:", error);
        }
      }
    }

    verifyBackend();

    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="app">
      <div className="container">
        <h1>CareerIQ</h1>

        <p>AI-powered Career Intelligence Assistant</p>

        <div className={`status-card ${status}`}>
          <h2>
            Backend Status: {status.toUpperCase()}
          </h2>

          {status === "checking" && (
            <p>Checking backend connection...</p>
          )}

          {status === "online" && (
            <p>
              Successfully connected to {service}
            </p>
          )}

          {status === "offline" && (
            <p>
              Unable to connect. Please start the FastAPI server.
            </p>
          )}
        </div>
      </div>
    </main>
  );
}

export default App;
