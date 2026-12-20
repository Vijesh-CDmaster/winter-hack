"use client";

import React, { useState } from "react";
import { BatteryLow, CheckCircle2, HeartHandshake, Send, Snowflake, ThermometerSnowflake } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { CheckInPhoneIllustration } from "@/components/illustrations";
import { AmbientSnowfall } from "@/components/snowfall";
import { api } from "@/lib/api";
import { t } from "@/lib/i18n";

export default function ResidentPage() {
  const [largeText, setLargeText] = useState(false);
  const [householdId, setHouseholdId] = useState("HH-0001");
  const [message, setMessage] = useState("");
  const [reportedTemp, setReportedTemp] = useState("");
  const [selectedStatus, setSelectedStatus] = useState<string>("need_assistance");
  const [submitted, setSubmitted] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Onboarding wizard toggle
  const [mode, setMode] = useState<"checkin" | "register">("checkin");
  const [step, setStep] = useState(1);
  const [consentOk, setConsentOk] = useState(false);
  const [buildingType, setBuildingType] = useState("poor_older_detached");
  const [hasDevice, setHasDevice] = useState(false);
  const [deviceCap, setDeviceCap] = useState("");
  const [deviceWatts, setDeviceWatts] = useState("");
  const [registeredId, setRegisteredId] = useState<string | null>(null);

  const sendCheckIn = async (status: string) => {
    setBusy(true);
    setError(null);
    setSelectedStatus(status);
    try {
      const res = await api.submitCheckIn({
        household_id: householdId,
        status,
        reported_temp_c: reportedTemp ? Number(reportedTemp) : null,
        message: message || undefined,
      });
      setSubmitted(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const finishRegistration = async () => {
    if (!consentOk) {
      setError("Please review and check consent before enrolling.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const hh = await api.registerHousehold({
        display_label: "New Demo Resident Home",
        service_area_id: "northpine-west",
        feeder_id: "feeder-west",
        latitude: 44.962,
        longitude: -93.292,
        building_type: buildingType,
        tau_hours: buildingType === "poor_older_detached" ? 7.5 : buildingType === "modern_insulated" ? 22 : null,
        indoor_temp_c: null,
        power_available: true,
        heating_available: true,
        devices: hasDevice
          ? [
              {
                device_class: "oxygen_concentrator",
                label: "Registered Medical Device",
                capacity_wh: deviceCap ? Number(deviceCap) : null, // unknown stays null!
                health_factor: 0.9,
                current_soc: 0.8,
                power_watts: deviceWatts ? Number(deviceWatts) : null,
              },
            ]
          : [],
        consent: {
          household_id: "pending",
          share_location: true,
          share_device_needs: true,
          share_checkins: true,
        },
      });
      setRegisteredId(hh.household_id);
      setHouseholdId(hh.household_id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell>
      {/* Gentle ambient snow — resident check-in screen */}
      <AmbientSnowfall />

      <div className={`relative z-10 max-w-lg mx-auto px-4 py-8 space-y-5 ${largeText ? "large-text-mode" : ""}`}>
        <div className="flex items-center justify-between gap-2">
          <div className="inline-flex rounded-xl border border-border bg-surface p-1">
            <button
              type="button"
              onClick={() => { setMode("checkin"); setSubmitted(null); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold min-h-[36px] ${mode === "checkin" ? "bg-primary text-white" : "text-navy-muted"}`}
            >
              Safety Check-In
            </button>
            <button
              type="button"
              onClick={() => { setMode("register"); setRegisteredId(null); setStep(1); setSubmitted(null); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold min-h-[36px] ${mode === "register" ? "bg-primary text-white" : "text-navy-muted"}`}
            >
              Register Home
            </button>
          </div>
          <button
            type="button"
            onClick={() => setLargeText((v) => !v)}
            className={`px-3 py-1.5 rounded-xl border text-xs font-semibold min-h-[36px] ${
              largeText ? "border-primary bg-glacier text-primary" : "border-border bg-surface text-navy-muted"
            }`}
          >
            Aa {t.resident.largeText}
          </button>
        </div>

        {error && <div className="p-3 rounded-xl bg-risk-critical/10 text-risk-critical text-sm">{error}</div>}

        {mode === "checkin" ? (
          submitted ? (
            <div className="bg-surface border border-border rounded-[18px] shadow-card p-6 text-center space-y-4">
              <CheckCircle2 className="w-12 h-12 text-primary mx-auto" />
              <h1 className="text-xl font-bold text-navy">{t.resident.confirmationMsg}</h1>
              <p className="text-sm text-navy-muted">
                Updated <strong className="font-mono">{submitted.checkin.household_id}</strong> → risk is now{" "}
                <strong className="uppercase">{submitted.prediction.risk_level}</strong>.
              </p>
              <button
                type="button"
                onClick={() => setSubmitted(null)}
                className="min-h-[48px] w-full rounded-xl bg-glacier text-primary font-semibold"
              >
                Send another update
              </button>
            </div>
          ) : (
            <div className="bg-surface border border-border rounded-[18px] shadow-card p-6 space-y-5">
              <div className="text-center space-y-2">
                <CheckInPhoneIllustration className="w-36 h-28 mx-auto" />
                <h1 className="text-2xl font-bold text-navy">{t.resident.welcomeTitle}</h1>
                <p className="text-sm text-navy-muted">{t.resident.welcomeBody}</p>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-semibold text-navy-muted block">Demo Household ID</label>
                <input
                  value={householdId}
                  onChange={(e) => setHouseholdId(e.target.value)}
                  className="w-full min-h-[44px] rounded-xl border border-border bg-surface-soft px-3 font-mono text-sm text-navy"
                />
              </div>

              {/* Plain-language large reply buttons */}
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => sendCheckIn("safe")}
                  className="min-h-[56px] rounded-xl bg-primary/15 border border-primary/40 hover:bg-primary/25 text-navy font-bold flex items-center justify-center gap-2"
                >
                  <CheckCircle2 className="w-5 h-5 text-primary" />
                  {t.resident.replies.safe}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => sendCheckIn("cold")}
                  className="min-h-[56px] rounded-xl bg-risk-watch/20 border border-risk-watch/50 hover:bg-risk-watch/30 text-navy font-bold flex items-center justify-center gap-2"
                >
                  <Snowflake className="w-5 h-5 text-[#8A6700] dark:text-risk-watch" />
                  {t.resident.replies.cold}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => sendCheckIn("need_assistance")}
                  className="min-h-[56px] rounded-xl bg-amber hover:opacity-95 text-navy font-bold flex items-center justify-center gap-2 shadow-soft"
                >
                  <HeartHandshake className="w-5 h-5" />
                  {t.resident.replies.need_assistance}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => sendCheckIn("battery_low")}
                  className="min-h-[56px] rounded-xl bg-risk-urgent/18 border border-risk-urgent/50 hover:bg-risk-urgent/28 text-navy font-bold flex items-center justify-center gap-2"
                >
                  <BatteryLow className="w-5 h-5 text-risk-urgent" />
                  {t.resident.replies.battery_low}
                </button>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-semibold text-navy-muted flex items-center gap-1">
                  <ThermometerSnowflake className="w-3.5 h-3.5" />
                  Optional indoor temperature (°C — leave blank if unknown)
                </label>
                <input
                  type="number"
                  placeholder="Unknown"
                  value={reportedTemp}
                  onChange={(e) => setReportedTemp(e.target.value)}
                  className={`w-full min-h-[44px] rounded-xl px-3 font-mono text-sm ${
                    reportedTemp ? "border border-border bg-surface" : "unknown-field"
                  }`}
                />
              </div>

              <div className="space-y-2">
                <label className="text-xs font-semibold text-navy-muted block">
                  Optional note (parsed with deterministic rules + human review)
                </label>
                <textarea
                  rows={3}
                  placeholder="e.g. Power is gone, the room is cold, and my oxygen equipment battery is low."
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  className="w-full rounded-xl border border-border bg-surface-soft p-3 text-sm text-navy"
                />
              </div>

              <button
                type="button"
                disabled={busy}
                onClick={() => sendCheckIn(selectedStatus)}
                className="w-full min-h-[52px] rounded-xl bg-primary hover:bg-[#2d7bc0] text-white font-bold flex items-center justify-center gap-2 shadow-soft"
              >
                <Send className="w-4 h-4" />
                Submit Check-In
              </button>
            </div>
          )
        ) : registeredId ? (
          <div className="bg-surface border border-border rounded-[18px] shadow-card p-6 text-center space-y-4">
            <CheckCircle2 className="w-12 h-12 text-primary mx-auto" />
            <h1 className="text-xl font-bold text-navy">Home enrolled (Synthetic Demo)</h1>
            <p className="font-mono text-sm text-primary font-bold">{registeredId}</p>
            <p className="text-xs text-navy-muted">Any blank fields remain stored as Unknown — never guessed.</p>
            <button
              type="button"
              onClick={() => { setMode("checkin"); setSubmitted(null); }}
              className="w-full min-h-[48px] rounded-xl bg-primary text-white font-semibold"
            >
              Go to Check-In
            </button>
          </div>
        ) : (
          <div className="bg-surface border border-border rounded-[18px] shadow-card p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h1 className="text-xl font-bold text-navy">Enroll Household</h1>
              <span className="font-mono text-xs text-primary font-semibold">Step {step} / 3</span>
            </div>

            {step === 1 && (
              <div className="space-y-4">
                <p className="text-sm text-navy-muted">
                  You control what is shared with local coordinators and assigned responders. You can revoke consent anytime.
                </p>
                <label className="flex items-start gap-3 p-3 rounded-xl border border-border bg-surface-soft cursor-pointer">
                  <input
                    type="checkbox"
                    checked={consentOk}
                    onChange={(e) => setConsentOk(e.target.checked)}
                    className="mt-1 w-5 h-5"
                  />
                  <span className="text-sm text-navy">
                    I agree to share my synthetic demo location area, check-in status, and chosen support needs for winter coordination.
                  </span>
                </label>
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  disabled={!consentOk}
                  className="w-full min-h-[48px] rounded-xl bg-primary text-white font-semibold disabled:opacity-50"
                >
                  Continue
                </button>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-4">
                <label className="block text-sm font-semibold text-navy">Building insulation type</label>
                <select
                  value={buildingType}
                  onChange={(e) => setBuildingType(e.target.value)}
                  className="w-full min-h-[44px] rounded-xl border border-border bg-surface-soft px-3 text-sm"
                >
                  <option value="poor_older_detached">Older detached home (cools faster)</option>
                  <option value="older_townhouse">Older townhouse</option>
                  <option value="mid_apartment">Apartment (shared walls)</option>
                  <option value="modern_insulated">Modern insulated home</option>
                  <option value="unknown">Unknown</option>
                </select>
                <div className="flex gap-3">
                  <button type="button" onClick={() => setStep(1)} className="flex-1 min-h-[48px] rounded-xl border border-border font-semibold">Back</button>
                  <button type="button" onClick={() => setStep(3)} className="flex-1 min-h-[48px] rounded-xl bg-primary text-white font-semibold">Continue</button>
                </div>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <label className="flex items-center gap-3 p-3 rounded-xl border border-border bg-surface-soft">
                  <input type="checkbox" checked={hasDevice} onChange={(e) => setHasDevice(e.target.checked)} className="w-5 h-5" />
                  <span className="text-sm font-medium text-navy">Home uses battery-powered essential equipment</span>
                </label>
                {hasDevice && (
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="number"
                      placeholder="Battery Wh (or Unknown)"
                      value={deviceCap}
                      onChange={(e) => setDeviceCap(e.target.value)}
                      className={`min-h-[44px] rounded-xl px-3 text-xs font-mono ${deviceCap ? "border border-border bg-surface" : "unknown-field"}`}
                    />
                    <input
                      type="number"
                      placeholder="Load Watts (or Unknown)"
                      value={deviceWatts}
                      onChange={(e) => setDeviceWatts(e.target.value)}
                      className={`min-h-[44px] rounded-xl px-3 text-xs font-mono ${deviceWatts ? "border border-border bg-surface" : "unknown-field"}`}
                    />
                  </div>
                )}
                <div className="flex gap-3">
                  <button type="button" onClick={() => setStep(2)} className="flex-1 min-h-[48px] rounded-xl border border-border font-semibold">Back</button>
                  <button type="button" disabled={busy} onClick={finishRegistration} className="flex-1 min-h-[48px] rounded-xl bg-amber text-navy font-bold">
                    Complete Enrollment
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
