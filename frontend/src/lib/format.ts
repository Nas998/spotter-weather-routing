export function formatHours(hr: number): string {
  const h = Math.floor(hr);
  const m = Math.round((hr - h) * 60);
  return m ? `${h}h ${m}m` : `${h}h`;
}

export function formatMiles(mi: number): string {
  return `${mi.toLocaleString(undefined, { maximumFractionDigits: 0 })} mi`;
}

export function formatETA(iso: string, lonForLocal?: number | null): string {
  // Route-local time where possible — approximate the local UTC offset from
  // longitude (round(lon / 15)). This misses DST and half-hour zones but is
  // within an hour of the real local, which beats showing whichever timezone
  // the viewer's browser happens to be in.
  //
  // Without a longitude we fall back to the viewer's local time.
  try {
    const d = new Date(iso);
    if (lonForLocal === undefined || lonForLocal === null) {
      return d.toLocaleString(undefined, {
        month: "short", day: "numeric",
        hour: "numeric", minute: "2-digit",
        timeZoneName: "short",
      });
    }
    const offsetHours = Math.round(lonForLocal / 15);
    const shifted = new Date(d.getTime() + offsetHours * 3_600_000);
    const sign = offsetHours >= 0 ? "+" : "-";
    const label = `UTC${sign}${Math.abs(offsetHours)}`;
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    // Use UTC getters so the viewer's local timezone doesn't double-shift.
    const m = months[shifted.getUTCMonth()];
    const day = shifted.getUTCDate();
    const h24 = shifted.getUTCHours();
    const mi = String(shifted.getUTCMinutes()).padStart(2, "0");
    const ampm = h24 >= 12 ? "PM" : "AM";
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    return `${m} ${day}, ${h12}:${mi} ${ampm} ${label}`;
  } catch {
    return iso;
  }
}

export function defaultDepartureIso(): string {
  // Round "now" up to the next hour.
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function localToIsoUtc(local: string): string {
  const d = new Date(local);
  return d.toISOString();
}

export function formatInHr(v: number | null): string {
  if (v === null || v === undefined) return "—";
  return `${v.toFixed(2)} in/hr`;
}

export function formatMph(v: number | null): string {
  if (v === null || v === undefined) return "—";
  return `${v.toFixed(1)} mph`;
}

export function formatTemp(f: number | null): string {
  if (f === null || f === undefined) return "—";
  return `${Math.round(f)}°F`;
}
