import { adKaymasi, adSolda, kuyruk, yonAdi, type Oturum } from "../lib/oturum";
import { Simge } from "./Simge";

interface Props {
  o: Oturum;
  i: number;
  secili: number | null;
  sec: (id: number) => void;
}

/** Kameranin gordugu alan: kalibrasyondan gelen aci izgarasi, izler ve cisimler. */
export function Gok({ o, i, secili, sec }: Props) {
  const kare = o.kare[i];
  const kayma = adKaymasi(o, kare.iz);
  const yuzde = (x: number, y: number) => ({ left: `${(100 * x) / o.genislik}%`, top: `${(100 * y) / o.yukseklik}%` });
  return (
    <div className="gok">
      <svg viewBox={`0 0 ${o.genislik} ${o.yukseklik}`} preserveAspectRatio="none" aria-hidden="true">
        {o.izgara.map((c) => (
          <polyline key={c.tur + c.derece} className="cizgi" points={c.px.map((p) => p.join()).join(" ")} />
        ))}
        {kare.iz.map((z) => (
          <polyline key={z[0]} className="kuyruk" points={kuyruk(o, z[0], i).map((p) => p.join()).join(" ")} />
        ))}
      </svg>
      <div aria-hidden="true">
        {o.izgara.map((c) => {
          const [x, y] = c.tur === "az" ? c.px[0] : c.px[0];
          if (c.tur === "az" && (x < 90 || x > o.genislik - 90)) return null;
          if (c.tur === "el" && (y < 90 || y > o.yukseklik - 140)) return null;
          const yer = c.tur === "az" ? { ...yuzde(x, 0), top: "auto", bottom: 6 } : { ...yuzde(0, y), left: 6 };
          const ad = c.derece % 90 === 0 && c.tur === "az" ? ` ${yonAdi(c.derece)}` : "";
          return <span key={c.tur + c.derece} className={`derece ${c.tur}`} style={yer}>{c.derece}°{ad}</span>;
        })}
        {kare.iz.map((z, n) => (
          <button key={z[0]} type="button" tabIndex={-1} aria-pressed={secili === z[0]} onClick={() => sec(z[0])}
            className={`cisim ${adSolda(o, z) ? "sol" : ""}`} style={yuzde(z[1], z[2])}>
            <Simge durum={z[8]} />
            <span className="ad" style={{ translate: `0 ${kayma[n] * 1.3}em` }}>{z[9] ?? `İz ${z[0]}`}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
