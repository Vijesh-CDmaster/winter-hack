"use client";

import { useEffect, useRef, useState } from "react";
import { completeCognitoLogin } from "@/lib/auth";

export default function CognitoCallbackPage() {
  const started = useRef(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (started.current) return;
    started.current = true;

    completeCognitoLogin()
      .then((returnTo) => window.location.replace(returnTo))
      .catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : "Cognito sign-in could not be completed.");
      });
  }, []);

  return (
    <main className="min-h-screen flex items-center justify-center bg-bg px-4">
      <section className="w-full max-w-md rounded-2xl border border-border bg-surface p-8 text-center shadow-card space-y-3">
        <h1 className="text-xl font-bold text-navy">Completing sign-in</h1>
        {error ? (
          <>
            <p role="alert" className="text-sm text-risk-critical">{error}</p>
            <a href="/" className="inline-block text-sm font-semibold text-primary">Return to WinterReady</a>
          </>
        ) : (
          <p className="text-sm text-navy-muted">Verifying your account…</p>
        )}
      </section>
    </main>
  );
}
