import { memo } from "react";
import { araliklar, yaylar, type Oturum } from "../lib/oturum";

/** Butun oturum tek bakista: her ucusun yukseklik yayi, kesinti ve kayma bantlari. */
const Zemin = memo(function Zemin({ o }: { o: Oturum }) {
  const y = (el: number) => Math.round(920 - (el / 60) * 880) / 10;
  return (
    <>
      {araliklar(o, (k) => k.saglik[0] === "shifted").map(([a, b]) => <rect key={a} className="bant-kayma" x={a} width={b - a} y={0} height={92} />)}
      {araliklar(o, (k) => !k.adsb).map(([a, b]) => <rect key={a} className="bant-adsb" x={a} width={b - a} y={0} height={92} />)}
      <path className="taban" d={`M0 91.5H${o.sure}`} />
      {yaylar(o).flatMap((iz) => iz.parca.map((p, n) => (
        <path key={`${iz.id}-${n}`} className={p.durum} d={"M" + p.nokta.map(([t, el]) => `${t} ${y(el)}`).join("L")} />
      )))}
    </>
  );
});

export function Serit({ o, t }: { o: Oturum; t: number }) {
  return (
    <svg className="yaylar" viewBox={`0 0 ${o.sure} 92`} preserveAspectRatio="none" aria-hidden="true">
      <Zemin o={o} />
      <path className="imlec" d={`M${t} -4V96`} />
    </svg>
  );
}
