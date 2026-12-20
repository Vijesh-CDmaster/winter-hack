"use client";

import React from "react";

const FLAKES = Array.from({ length: 18 }, (_, i) => ({
  id: i,
  left: `${(i * 5.7 + 3) % 97}%`,
  size: `${4 + (i % 4) * 2}px`,
  duration: `${10 + (i % 6) * 2.4}s`,
  delay: `-${(i * 1.3) % 12}s`,
}));

/** Gentle ambient falling snow — ONLY render on landing & resident check-in screens. */
export function AmbientSnowfall() {
  return (
    <div aria-hidden="true" className="fixed inset-0 pointer-events-none overflow-hidden z-0">
      {FLAKES.map((f) => (
        <span
          key={f.id}
          className="wr-snowflake"
          style={{
            left: f.left,
            width: f.size,
            height: f.size,
            animationDuration: f.duration,
            animationDelay: f.delay,
          }}
        />
      ))}
    </div>
  );
}
