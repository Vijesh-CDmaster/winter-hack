// Structured UI strings (English default, ready for future translations)
export const t = {
  brand: "WinterReady",
  tagline: "Predictive winter risk & human-supervised care coordination",
  simulationBanner:
    "SIMULATION MODE — Synthetic town data (Northpine Demo District). Thresholds are unvalidated placeholders. Human approval is required for every assignment.",
  nav: {
    home: "Home",
    coordinator: "Dashboard",
    compare: "Compare",
    unresolved: "Unresolved",
    resident: "Resident",
    responder: "Responder",
    simulation: "Simulation",
    audit: "Audit Log",
  },
  risk: {
    unknown: "Unknown",
    stable: "Stable",
    watch: "Watch",
    urgent: "Urgent",
    critical: "Critical",
  },
  coordinator: {
    queueTitle: "Ranked Queue",
    whyTitle: "Why this household?",
    approveBtn: "Approve Assignment",
    overrideBtn: "Override / Reassign",
    humanNote: "No autonomous dispatch. A coordinator must approve every assignment.",
    unknownBanner: "Silence is never safety. Check-ins marked Unknown appear in the Unresolved tab.",
  },
  resident: {
    welcomeTitle: "Stay warm, stay connected",
    welcomeBody: "Share only what you choose so local teams can check in safely during winter outages.",
    confirmationMsg: "Help has been noted. If this is an emergency, call your local emergency number.",
    largeText: "Large text",
    replies: {
      safe: "I'm OK",
      cold: "Cold",
      need_assistance: "Need help",
      battery_low: "Battery low",
    },
  },
  responder: {
    directions: "Directions",
    arrived: "Arrived",
    assisted: "Assisted",
    unable: "Unable",
    sync: {
      offline: "Offline",
      queued: "Queued",
      synced: "Synced",
    },
  },
} as const;
