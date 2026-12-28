import type { Kimlik } from "../lib/oturum";

/** Durum yalniz renkle degil bicimle de ayrisir. */
export function Simge({ durum }: { durum: Kimlik | "iyi" | "kotu" }) {
  return (
    <svg className="simge" viewBox="0 0 24 24" aria-hidden="true">
      {durum === "known" && (<><circle cx="12" cy="12" r="8" /><circle className="dolu" cx="12" cy="12" r="1.6" /></>)}
      {(durum === "unknown" || durum === "kotu") && (<><path d="M12 1.5 22.5 12 12 22.5 1.5 12Z" /><path d="M12 7v6M12 16v1.6" /></>)}
      {(durum === "ambiguous" || durum === "unverified") && (<><path d="M12 2.5 22 20.5H2Z" /><path d="M12 9.5v5M12 16.6v1.4" /></>)}
      {(durum === "pending" || durum === "no_adsb") && <circle cx="12" cy="12" r="8" strokeDasharray="4 3" />}
      {durum === "iyi" && (<><circle cx="12" cy="12" r="9" /><path d="m7.5 12.5 3 3 6-7" /></>)}
    </svg>
  );
}
