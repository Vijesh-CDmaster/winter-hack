type CognitoTokens = {
  access_token: string;
  id_token: string;
  refresh_token?: string;
  expires_in: number;
};

type StoredSession = {
  accessToken: string;
  idToken: string;
  refreshToken: string;
  expiresAt: number;
};

const SESSION_KEY = "wr-cognito-session";
const STATE_KEY = "wr-cognito-state";
const VERIFIER_KEY = "wr-cognito-verifier";
const RETURN_TO_KEY = "wr-cognito-return-to";

export const isCognitoAuthEnabled = process.env.NEXT_PUBLIC_AUTH_MODE === "cognito";

function cognitoDomain(): string {
  const domain = process.env.NEXT_PUBLIC_COGNITO_DOMAIN;
  if (!domain) throw new Error("Cognito sign-in is missing NEXT_PUBLIC_COGNITO_DOMAIN.");
  return domain.replace(/\/$/, "");
}

function clientId(): string {
  const id = process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID;
  if (!id) throw new Error("Cognito sign-in is missing NEXT_PUBLIC_COGNITO_CLIENT_ID.");
  return id;
}

function redirectUri(): string {
  return process.env.NEXT_PUBLIC_COGNITO_REDIRECT_URI || `${window.location.origin}/auth/callback/`;
}

function encodeBase64Url(bytes: Uint8Array): string {
  let binary = "";
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function randomBase64Url(byteLength: number): string {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return encodeBase64Url(bytes);
}

function storedSession(): StoredSession | null {
  const value = sessionStorage.getItem(SESSION_KEY);
  if (!value) return null;
  try {
    const session = JSON.parse(value) as StoredSession;
    return session.accessToken && session.idToken && session.expiresAt ? session : null;
  } catch {
    sessionStorage.removeItem(SESSION_KEY);
    return null;
  }
}

function saveSession(tokens: CognitoTokens, previousRefreshToken = ""): void {
  if (!tokens.access_token || !tokens.id_token || !Number.isFinite(tokens.expires_in)) {
    throw new Error("Cognito returned an incomplete token response.");
  }

  const session: StoredSession = {
    accessToken: tokens.access_token,
    idToken: tokens.id_token,
    refreshToken: tokens.refresh_token || previousRefreshToken,
    expiresAt: Date.now() + tokens.expires_in * 1000,
  };
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export async function beginCognitoLogin(): Promise<void> {
  const verifier = randomBase64Url(32);
  const state = randomBase64Url(24);
  const challengeBytes = new Uint8Array(
    await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))
  );
  const challenge = encodeBase64Url(challengeBytes);
  const returnTo = `${window.location.pathname}${window.location.search}`;

  sessionStorage.setItem(STATE_KEY, state);
  sessionStorage.setItem(VERIFIER_KEY, verifier);
  sessionStorage.setItem(
    RETURN_TO_KEY,
    returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : "/"
  );

  const authorize = new URL(`${cognitoDomain()}/oauth2/authorize`);
  authorize.searchParams.set("client_id", clientId());
  authorize.searchParams.set("response_type", "code");
  authorize.searchParams.set("scope", "openid email profile");
  authorize.searchParams.set("redirect_uri", redirectUri());
  authorize.searchParams.set("state", state);
  authorize.searchParams.set("code_challenge_method", "S256");
  authorize.searchParams.set("code_challenge", challenge);
  window.location.assign(authorize.toString());
}

export async function completeCognitoLogin(): Promise<string> {
  const params = new URL(window.location.href).searchParams;
  const providerError = params.get("error_description") || params.get("error");
  if (providerError) throw new Error(providerError);

  const code = params.get("code");
  const returnedState = params.get("state");
  const expectedState = sessionStorage.getItem(STATE_KEY);
  const verifier = sessionStorage.getItem(VERIFIER_KEY);
  if (!code || !returnedState || returnedState !== expectedState || !verifier) {
    throw new Error("The Cognito sign-in response could not be verified. Please try signing in again.");
  }

  const body = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: clientId(),
    code,
    redirect_uri: redirectUri(),
    code_verifier: verifier,
  });
  const response = await fetch(`${cognitoDomain()}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });
  if (!response.ok) {
    throw new Error(`Cognito token exchange failed (${response.status}). Please try signing in again.`);
  }

  const tokens = (await response.json()) as CognitoTokens;
  saveSession(tokens);
  const returnTo = sessionStorage.getItem(RETURN_TO_KEY) || "/";
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(VERIFIER_KEY);
  sessionStorage.removeItem(RETURN_TO_KEY);
  return returnTo.startsWith("/") && !returnTo.startsWith("//") ? returnTo : "/";
}

export async function getCognitoAccessToken(): Promise<string | null> {
  const session = storedSession();
  if (!session) return null;
  if (session.expiresAt > Date.now() + 60_000) return session.accessToken;
  if (!session.refreshToken) {
    sessionStorage.removeItem(SESSION_KEY);
    return null;
  }

  const response = await fetch(`${cognitoDomain()}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "refresh_token",
      client_id: clientId(),
      refresh_token: session.refreshToken,
    }).toString(),
  });
  if (!response.ok) {
    sessionStorage.removeItem(SESSION_KEY);
    throw new Error("Your sign-in session expired. Please sign in again.");
  }

  const tokens = (await response.json()) as CognitoTokens;
  saveSession(tokens, session.refreshToken);
  return storedSession()?.accessToken || null;
}

export function endCognitoSession(): void {
  sessionStorage.removeItem(SESSION_KEY);
  const logout = new URL(`${cognitoDomain()}/logout`);
  logout.searchParams.set("client_id", clientId());
  logout.searchParams.set("logout_uri", process.env.NEXT_PUBLIC_COGNITO_LOGOUT_URI || `${window.location.origin}/`);
  window.location.assign(logout.toString());
}

// ---- Local demo auth (used when Cognito is not configured) ----
type DemoUser = {
  name: string;
  email: string;
  passwordHash: string;
};

type DemoSession = {
  name: string;
  email: string;
};

const DEMO_USERS_KEY = "wr-demo-users";
const DEMO_SESSION_KEY = "wr-demo-session";

function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

async function hashPassword(email: string, password: string): Promise<string> {
  const data = new TextEncoder().encode(`${normalizeEmail(email)}:${password}`);
  if (globalThis.crypto?.subtle) {
    const digest = await globalThis.crypto.subtle.digest("SHA-256", data);
    return Array.from(new Uint8Array(digest))
      .map((byte) => byte.toString(16).padStart(2, "0"))
      .join("");
  }
  return Array.from(data)
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

function readDemoUsers(): DemoUser[] {
  try {
    const raw = localStorage.getItem(DEMO_USERS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? (parsed as DemoUser[]) : [];
  } catch {
    localStorage.removeItem(DEMO_USERS_KEY);
    return [];
  }
}

export function hasDemoUsers(): boolean {
  return readDemoUsers().length > 0;
}

export function getDemoSession(): DemoSession | null {
  try {
    const raw = localStorage.getItem(DEMO_SESSION_KEY);
    if (!raw) return null;
    const session = JSON.parse(raw) as DemoSession;
    return session?.email ? session : null;
  } catch {
    localStorage.removeItem(DEMO_SESSION_KEY);
    return null;
  }
}

export function endDemoSession(): void {
  localStorage.removeItem(DEMO_SESSION_KEY);
}

export async function signUpDemo(name: string, email: string, password: string): Promise<DemoSession> {
  const cleanName = name.trim();
  const cleanEmail = normalizeEmail(email);
  if (cleanName.length < 2) throw new Error("Enter your full name.");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) throw new Error("Enter a valid email address.");
  if (password.length < 8) throw new Error("Use at least 8 characters for your password.");

  const users = readDemoUsers();
  if (users.some((user) => user.email === cleanEmail)) {
    throw new Error("An account with this email already exists. Sign in instead.");
  }

  const user: DemoUser = {
    name: cleanName,
    email: cleanEmail,
    passwordHash: await hashPassword(cleanEmail, password),
  };
  localStorage.setItem(DEMO_USERS_KEY, JSON.stringify([...users, user]));

  const session: DemoSession = { name: user.name, email: user.email };
  localStorage.setItem(DEMO_SESSION_KEY, JSON.stringify(session));
  return session;
}

export async function signInDemo(email: string, password: string): Promise<DemoSession> {
  const cleanEmail = normalizeEmail(email);
  const users = readDemoUsers();
  if (users.length === 0) throw new Error("No account yet. Create an account first.");

  const user = users.find((item) => item.email === cleanEmail);
  if (!user) throw new Error("Incorrect email or password.");

  const passwordHash = await hashPassword(cleanEmail, password);
  if (passwordHash !== user.passwordHash) throw new Error("Incorrect email or password.");

  const session: DemoSession = { name: user.name, email: user.email };
  localStorage.setItem(DEMO_SESSION_KEY, JSON.stringify(session));
  return session;
}
