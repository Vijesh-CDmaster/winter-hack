"use client";

import React from "react";

/** Soft flat illustration: cosy house in snow (landing / onboarding). */
export function HouseInSnowIllustration({ className = "w-56 h-44" }: { className?: string }) {
  return (
    <svg viewBox="0 0 240 180" fill="none" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="wr-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#DCEBF7" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#F5F9FC" stopOpacity="0.1" />
        </linearGradient>
        <linearGradient id="wr-wall" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#DCEBF7" />
        </linearGradient>
        <linearGradient id="wr-roof" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#5AA9EC" />
          <stop offset="100%" stopColor="#3B8FD9" />
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="148" rx="104" ry="22" fill="url(#wr-sky)" />
      {/* Pine trees */}
      <path d="M44 128L60 88L76 128H44Z" fill="#BBD6EC" />
      <path d="M48 112L60 80L72 112H48Z" fill="#DCEBF7" />
      <path d="M168 130L182 96L196 130H168Z" fill="#BBD6EC" />
      {/* House body */}
      <rect x="78" y="84" width="84" height="58" rx="10" fill="url(#wr-wall)" stroke="#D5E2EE" strokeWidth="2" />
      {/* Warm amber chimney puff */}
      <rect x="136" y="44" width="16" height="28" rx="4" fill="#9BC3E6" />
      <circle cx="148" cy="34" r="6" fill="#DCEBF7" opacity="0.9" />
      <circle cx="158" cy="24" r="8" fill="#DCEBF7" opacity="0.65" />
      {/* Roof */}
      <path d="M64 88L120 42L176 88C178 90 176 94 172 94H68C64 94 62 90 64 88Z" fill="url(#wr-roof)" />
      {/* Snow cap */}
      <path d="M68 88C84 74 102 58 120 44C138 58 156 74 172 88" stroke="#FFFFFF" strokeWidth="7" strokeLinecap="round" />
      {/* Door */}
      <rect x="108" y="110" width="24" height="32" rx="6" fill="#3B8FD9" />
      <circle cx="126" cy="126" r="2.2" fill="#F2A33A" />
      {/* Warm glowing windows */}
      <rect x="88" y="102" width="14" height="16" rx="4" fill="#F2A33A" fillOpacity="0.88" />
      <rect x="138" y="102" width="14" height="16" rx="4" fill="#F2A33A" fillOpacity="0.88" />
      {/* Subtle snowflakes */}
      <circle cx="38" cy="48" r="3" fill="#3B8FD9" opacity="0.35" />
      <circle cx="198" cy="54" r="3.5" fill="#3B8FD9" opacity="0.35" />
      <circle cx="96" cy="28" r="2.5" fill="#3B8FD9" opacity="0.3" />
      <circle cx="206" cy="96" r="2" fill="#3B8FD9" opacity="0.25" />
    </svg>
  );
}

/** Soft flat illustration: responder carrying warm lantern. */
export function ResponderLanternIllustration({ className = "w-44 h-40" }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 160" fill="none" className={className} aria-hidden="true">
      <defs>
        <radialGradient id="wr-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#F2A33A" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#F2A33A" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse cx="100" cy="140" rx="76" ry="14" fill="#DCEBF7" opacity="0.8" />
      {/* Lantern glow */}
      <circle cx="136" cy="92" r="32" fill="url(#wr-glow)" />
      {/* Person silhouette */}
      <circle cx="88" cy="46" r="18" fill="#FFFFFF" stroke="#3B8FD9" strokeWidth="2.5" />
      {/* Warm beanie */}
      <path d="M71 42C71 31 105 31 105 42Z" fill="#3B8FD9" />
      <circle cx="88" cy="28" r="4.5" fill="#F2A33A" />
      {/* Parka */}
      <rect x="64" y="68" width="48" height="58" rx="18" fill="#3B8FD9" />
      {/* Scarf */}
      <rect x="70" y="64" width="36" height="12" rx="6" fill="#F2A33A" />
      {/* Arm holding lantern */}
      <path d="M108 82L134 80" stroke="#3B8FD9" strokeWidth="10" strokeLinecap="round" />
      {/* Lantern */}
      <rect x="126" y="82" width="20" height="24" rx="6" fill="#FFFFFF" stroke="#12263F" strokeWidth="2" />
      <rect x="131" y="87" width="10" height="14" rx="3" fill="#F2A33A" />
      {/* Snow sparkles */}
      <circle cx="42" cy="52" r="3" fill="#3B8FD9" opacity="0.35" />
      <circle cx="162" cy="44" r="3" fill="#3B8FD9" opacity="0.3" />
    </svg>
  );
}

/** Soft flat illustration: mobile phone with warm check-in bubble. */
export function CheckInPhoneIllustration({ className = "w-44 h-40" }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 160" fill="none" className={className} aria-hidden="true">
      <ellipse cx="100" cy="144" rx="70" ry="12" fill="#DCEBF7" opacity="0.85" />
      {/* Phone frame */}
      <rect x="64" y="20" width="72" height="118" rx="16" fill="#FFFFFF" stroke="#3B8FD9" strokeWidth="3" />
      <rect x="86" y="28" width="28" height="4" rx="2" fill="#D5E2EE" />
      {/* Screen cards */}
      <rect x="74" y="42" width="52" height="18" rx="6" fill="#DCEBF7" />
      <rect x="74" y="68" width="52" height="26" rx="8" fill="#F2A33A" fillOpacity="0.22" stroke="#F2A33A" strokeWidth="1.5" />
      <rect x="84" y="77" width="32" height="8" rx="4" fill="#F2A33A" />
      <rect x="74" y="102" width="52" height="18" rx="6" fill="#3B8FD9" fillOpacity="0.16" />
      {/* Floating speech bubble */}
      <rect x="116" y="32" width="56" height="32" rx="12" fill="#3B8FD9" />
      <path d="M126 64L120 74L136 64Z" fill="#3B8FD9" />
      <path d="M134 48L141 55L154 41" stroke="#FFFFFF" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
