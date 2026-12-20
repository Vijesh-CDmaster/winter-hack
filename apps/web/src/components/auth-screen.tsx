"use client";

import React, { useState } from "react";
import { Eye, EyeOff, LogIn, ShieldCheck, Snowflake, UserPlus } from "lucide-react";
import { AmbientSnowfall } from "@/components/snowfall";
import { hasDemoUsers, isCognitoAuthEnabled, signInDemo, signUpDemo } from "@/lib/auth";
import { t } from "@/lib/i18n";

type Mode = "signin" | "signup";

function PasswordInput({
  id,
  label,
  value,
  onChange,
  placeholder,
  autoComplete,
  disabled,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  autoComplete?: string;
  disabled?: boolean;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-navy">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type={visible ? "text" : "password"}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          disabled={disabled}
          className="w-full min-h-[48px] rounded-xl border border-border bg-surface pl-4 pr-12 text-sm text-navy placeholder:text-navy-muted/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/25 disabled:opacity-60"
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          aria-pressed={visible}
          title={visible ? "Hide password" : "Show password"}
          className="absolute right-1.5 top-1/2 -translate-y-1/2 min-h-[40px] min-w-[40px] flex items-center justify-center rounded-lg text-navy-muted hover:bg-surface-soft hover:text-navy focus:outline-none focus:ring-2 focus:ring-primary/40"
        >
          {visible ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
        </button>
      </div>
    </div>
  );
}

function TextInput({
  id,
  label,
  type,
  value,
  onChange,
  placeholder,
  autoComplete,
  disabled,
}: {
  id: string;
  label: string;
  type: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  autoComplete?: string;
  disabled?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-navy">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        disabled={disabled}
        className="w-full min-h-[48px] rounded-xl border border-border bg-surface px-4 text-sm text-navy placeholder:text-navy-muted/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/25 disabled:opacity-60"
      />
    </div>
  );
}

export function AuthScreen({
  onAuthenticated,
  authError = "",
  onCognitoSignIn,
}: {
  onAuthenticated: () => void;
  authError?: string;
  onCognitoSignIn?: () => void;
}) {
  const [mode, setMode] = useState<Mode>(() => (hasDemoUsers() ? "signin" : "signup"));
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const switchMode = (next: Mode) => {
    setMode(next);
    setError("");
    setConfirmPassword("");
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");

    if (mode === "signup" && password !== confirmPassword) {
      setError("Passwords do not match. Re-enter the same password.");
      return;
    }

    setBusy(true);
    try {
      if (mode === "signup") {
        await signUpDemo(name, email, password);
      } else {
        await signInDemo(email, password);
      }
      onAuthenticated();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="min-h-screen flex flex-col bg-bg text-navy relative overflow-hidden">
      <AmbientSnowfall />
      <div className="relative z-10 flex h-7 shrink-0 items-center justify-center gap-2 border-b border-border bg-glacier px-3 text-center text-[11px] font-medium text-navy">
        <ShieldCheck className="size-3.5 shrink-0 text-primary" />
        <span className="truncate">{t.simulationBanner}</span>
      </div>
      <header className="relative z-10 flex h-14 shrink-0 items-center gap-3 border-b border-border bg-surface/95 px-4 backdrop-blur">
        <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-white shadow-soft">
          <Snowflake className="size-4.5" />
        </span>
        <span className="text-base font-bold text-navy">WinterReady</span>
      </header>
      <div className="relative z-10 flex-1 flex items-center justify-center px-4 py-10">
        <section className="w-full max-w-md rounded-[20px] border border-border bg-surface p-6 md:p-8 shadow-card space-y-6">
          <div className="text-center space-y-3">
            <div className="mx-auto w-12 h-12 rounded-2xl bg-primary text-white flex items-center justify-center shadow-soft">
              <Snowflake className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h1 className="text-2xl font-bold text-navy">
                {mode === "signup" ? "Create your WinterReady account" : "Welcome back to WinterReady"}
              </h1>
              <p className="text-sm text-navy-muted">
                {isCognitoAuthEnabled
                  ? "Sign in with your organization account to continue."
                  : "Sign in to review warnings, approve visits, and share safety updates."}
              </p>
            </div>
          </div>

          {isCognitoAuthEnabled ? (
            <div className="space-y-4 text-center">
              {(authError || error) && (
                <p role="alert" className="text-sm text-risk-critical">
                  {authError || error}
                </p>
              )}
              <button
                type="button"
                onClick={onCognitoSignIn}
                className="min-h-[48px] w-full rounded-xl bg-primary px-5 font-semibold text-white hover:bg-[#2d7bc0] transition-colors"
              >
                Sign in or create an account
              </button>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-1 rounded-xl bg-surface-soft p-1" role="tablist" aria-label="Account mode">
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "signin"}
                  onClick={() => switchMode("signin")}
                  className={`min-h-[44px] rounded-lg text-sm font-semibold transition-colors inline-flex items-center justify-center gap-1.5 ${
                    mode === "signin" ? "bg-surface text-primary shadow-soft" : "text-navy-muted hover:text-navy"
                  }`}
                >
                  <LogIn className="w-4 h-4" />
                  Sign in
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "signup"}
                  onClick={() => switchMode("signup")}
                  className={`min-h-[44px] rounded-lg text-sm font-semibold transition-colors inline-flex items-center justify-center gap-1.5 ${
                    mode === "signup" ? "bg-surface text-primary shadow-soft" : "text-navy-muted hover:text-navy"
                  }`}
                >
                  <UserPlus className="w-4 h-4" />
                  Sign up
                </button>
              </div>

              <form onSubmit={handleSubmit} className="space-y-4" noValidate>
                {mode === "signup" && (
                  <TextInput
                    id="auth-name"
                    label="Full name"
                    type="text"
                    value={name}
                    onChange={setName}
                    placeholder="Alex Morgan"
                    autoComplete="name"
                    disabled={busy}
                  />
                )}
                <TextInput
                  id="auth-email"
                  label="Email address"
                  type="email"
                  value={email}
                  onChange={setEmail}
                  placeholder="you@example.com"
                  autoComplete={mode === "signup" ? "email" : "username"}
                  disabled={busy}
                />
                <PasswordInput
                  id="auth-password"
                  label="Password"
                  value={password}
                  onChange={setPassword}
                  placeholder={mode === "signup" ? "At least 8 characters" : "Enter your password"}
                  autoComplete={mode === "signup" ? "new-password" : "current-password"}
                  disabled={busy}
                />
                {mode === "signup" && (
                  <PasswordInput
                    id="auth-confirm-password"
                    label="Re-enter password"
                    value={confirmPassword}
                    onChange={setConfirmPassword}
                    placeholder="Type your password again"
                    autoComplete="new-password"
                    disabled={busy}
                  />
                )}

                {error && (
                  <p role="alert" className="text-sm text-risk-critical">
                    {error}
                  </p>
                )}

                <button
                  type="submit"
                  disabled={busy}
                  className="min-h-[48px] w-full rounded-xl bg-primary px-5 font-semibold text-white hover:bg-[#2d7bc0] transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
                >
                  {busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}
                </button>
              </form>

              <p className="text-center text-xs text-navy-muted">
                {mode === "signup" ? "Already have an account? " : "New to WinterReady? "}
                <button
                  type="button"
                  onClick={() => switchMode(mode === "signup" ? "signin" : "signup")}
                  className="font-semibold text-primary hover:underline"
                >
                  {mode === "signup" ? "Sign in" : "Create an account"}
                </button>
              </p>
            </>
          )}

          <div className="flex items-start gap-2 rounded-xl bg-glacier px-3 py-2.5 text-xs text-navy">
            <ShieldCheck className="w-4 h-4 text-primary shrink-0 mt-0.5" />
            <span>
              Simulation prototype. Account details stay in this browser only. Do not use a real password.
            </span>
          </div>
        </section>
      </div>
    </main>
  );
}
