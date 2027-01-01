"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Gok } from "../components/Gok";
import { Serit } from "../components/Serit";
import { Simge } from "../components/Simge";
import { DURUM, neden, olayMetni, s0, s1, s2, saglikMetni, yer } from "../lib/metin";
import { dogrula, kareAni, kareNo, kesildi, saat, sonrakiBilinmeyen, type Oturum } from "../lib/oturum";

const HIZLAR = [1, 10, 60];
/** Olay satirinin rengi ve simgesi; burada olmayan durumlar olumludur. */
const SIMGE: Record<string, ["unknown" | "ambiguous", "kotu" | "ambiguous"]> = {
  unknown: ["unknown", "kotu"],
  shifted: ["unknown", "kotu"],
  ambiguous: ["ambiguous", "ambiguous"],
  unverified: ["ambiguous", "ambiguous"],
  suspect: ["ambiguous", "ambiguous"],
  koptu: ["ambiguous", "ambiguous"],
};

export default function Sayfa() {
  const [o, setO] = useState<Oturum | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const yukle = useCallback(() => {
    setHata(null);
    fetch("oturum.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Sunucu ${r.status} yanıtı verdi.`))))
      .then((v) => setO(dogrula(v)))
      .catch((e: Error) => setHata(e.message));
  }, []);
  useEffect(yukle, [yukle]);
  const [simdi, setSimdi] = useState(0);
  const canli = !!o?.canli;
  useEffect(() => {
    if (!canli) return;
    let bitti = false;
    let bekleyen: ReturnType<typeof setTimeout>;
    const yenile = async () => {
      try {
        const r = await fetch("oturum.json", { cache: "no-store", signal: AbortSignal.timeout(5000) });
        const v = dogrula(await r.json());
        if (!bitti && v.canli) setO(v);
      } catch {
        // Kesinti, son karenin yasindan anlasilip ekranda yazilir.
      }
      if (bitti) return;
      setSimdi(Date.now() / 1000);
      bekleyen = setTimeout(yenile, 2000);
    };
    bekleyen = setTimeout(yenile, 2000);
    return () => {
      bitti = true;
      clearTimeout(bekleyen);
    };
  }, [canli]);
  const dosyaAc = useCallback((dosya: File) => {
    setHata(null);
    dosya.text()
      .then((m) => setO(dogrula(JSON.parse(m))))
      .catch(() => setHata(`${dosya.name} açılamadı.`));
  }, []);
  if (o) return <Ekran key={o.canli ? `canli-${o.canli.oturum}` : `${o.baslangic}-${o.sure}-${o.kare.length}`} o={o} kesik={kesildi(o, simdi)} hata={hata} dosyaAc={dosyaAc} />;
  return (
    <main className="tam" id="icerik">
      <h1>Gökgöz</h1>
      {hata ? (
        <>
          <p role="alert">Oturum açılamadı. {hata} Dosyanın yerinde olduğunu denetleyip yeniden deneyin.</p>
          <button type="button" className="ana" onClick={yukle}>Oturumu yeniden yükle</button>
        </>
      ) : (
        <p role="status">Oturum yükleniyor.</p>
      )}
    </main>
  );
}

function Ekran({ o, kesik, hata, dosyaAc }: { o: Oturum; kesik: boolean; hata: string | null; dosyaAc: (d: File) => void }) {
  // Canlida eski kareler dustukce t=0 kayar; secilen an, oturum basina gore saklanir.
  const taban = o.canli?.taban ?? 0;
  const [an, setAn] = useState(() => taban + (o.kare.find((k) => k.iz.length > 0)?.t ?? 0));
  const [izle, setIzle] = useState(!!o.canli);
  const t = izle ? o.sure : Math.min(o.sure, Math.max(0, an - taban));
  const setT = useCallback((v: number | ((onceki: number) => number)) => {
    setAn((e) => taban + (typeof v === "function" ? v(Math.max(0, e - taban)) : v));
  }, [taban]);
  const [oynuyor, setOynuyor] = useState(false);
  const [hiz, setHiz] = useState(10);
  const [secili, setSecili] = useState<number | null>(null);
  const [incelenen, setIncelenen] = useState<ReadonlySet<number>>(new Set());
  const [kisayol, setKisayol] = useState(true);
  const [duyuru, setDuyuru] = useState("");
  const secici = useRef<HTMLInputElement>(null);
  const yardim = useRef<HTMLDialogElement>(null);
  const ayrinti = useRef<HTMLHeadingElement>(null);

  const i = kareNo(o, t);
  const kare = o.kare[i];
  const iz = kare.iz.find((z) => z[0] === secili) ?? null;
  const saglik = saglikMetni(kare, o.benzetim !== false || !!o.canli);
  const siradaki = useMemo(() => sonrakiBilinmeyen(o, t, incelenen), [o, t, incelenen]);

  useEffect(() => {
    if (!oynuyor) return;
    let once = performance.now();
    const zamanlayici = setInterval(() => {
      const simdi = performance.now();
      const gecen = ((simdi - once) / 1000) * hiz;
      once = simdi;
      setT((v) => Math.min(o.sure, v + gecen));
    }, 100);
    return () => clearInterval(zamanlayici);
  }, [oynuyor, hiz, o.sure, setT]);
  useEffect(() => {
    if (!oynuyor || t < o.sure) return;
    setOynuyor(false);
    if (o.canli) setIzle(true);
  }, [oynuyor, t, o.sure, o.canli]);

  const oynat = useCallback(() => {
    if (izle) {
      setT(o.sure);
      setIzle(false);
      return;
    }
    if (!oynuyor && t >= o.sure) {
      if (o.canli) {
        setIzle(true);
        return;
      }
      setT(0);
    }
    setOynuyor(!oynuyor);
  }, [izle, oynuyor, t, o.sure, o.canli, setT]);
  const git = useCallback((an: number, id?: number) => {
    setOynuyor(false);
    setIzle(false);
    // Olay iki kare arasina dusebilir; iz gorunur olsun diye sonraki kareye yuvarlanir.
    setT(Math.min(o.sure, kareAni(o, an)));
    if (id !== undefined) setSecili(id);
  }, [o, setT]);
  const bilinmeyeneGit = useCallback(() => {
    if (!siradaki) return;
    git(siradaki.t, siradaki.iz);
    setDuyuru(`${saat(o, siradaki.t)}, ${olayMetni(siradaki)}`);
    ayrinti.current?.focus();
  }, [siradaki, git, o]);
  const isaretle = useCallback((id: number) => {
    const yeni = new Set(incelenen);
    const vardi = yeni.delete(id);
    if (!vardi) yeni.add(id);
    setIncelenen(yeni);
    setDuyuru(vardi ? `İz ${id} işareti kaldırıldı` : `İz ${id} incelendi olarak işaretlendi`);
  }, [incelenen]);

  useEffect(() => {
    if (!kisayol) return;
    const bas = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.altKey || e.metaKey || yardim.current?.open) return;
      if (e.key.toLocaleLowerCase("tr-TR") === "b") bilinmeyeneGit();
      else if (e.key.toLocaleLowerCase("tr-TR") === "o") oynat();
      else return;
      e.preventDefault();
    };
    addEventListener("keydown", bas);
    return () => removeEventListener("keydown", bas);
  }, [kisayol, bilinmeyeneGit, oynat]);

  const temaDegistir = () => {
    const yeni = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = yeni;
    try {
      localStorage.setItem("tema", yeni);
    } catch {
      // Depolama kapaliysa secim yalniz bu oturumda gecerlidir.
    }
  };

  return (
    <>
      <a className="atla" href="#icerik">İçeriğe atla</a>
      <header className="ust">
        <h1>Gökgöz</h1>
        {o.canli ? (
          <p>Canlı kamera, görüntü {s1(o.canli.gecikme)} saniye geriden geliyor. Uçuş verisi adsb.lol (ODbL). Yön ve saat birlikte kameranın yerini ele verebilir; ekran görüntüsü paylaşmayın.</p>
        ) : o.benzetim === false ? (
          <p>Gerçek kamera kaydı. Uçuş verisi adsb.lol (ODbL). Yön ve saat birlikte kameranın yerini ele verebilir; ekran görüntüsü paylaşmayın.</p>
        ) : (
          <p>Benzetim oturumu. Uçak yolları gerçek (adsb.lol, ODbL), kamera ve tespitler benzetim. Referans nokta gerçek bir kamera konumu değil.</p>
        )}
        <div>
          <input ref={secici} type="file" accept=".json,application/json" hidden
            onChange={(e) => {
              const dosya = e.target.files?.[0];
              e.target.value = "";
              if (dosya) dosyaAc(dosya);
            }} />
          <button type="button" onClick={() => secici.current?.click()}>Oturum dosyası aç</button>
          <button type="button" onClick={temaDegistir}>Açık/koyu görünüm</button>
          <button type="button" onClick={() => yardim.current?.showModal()}>Kısayollar</button>
        </div>
      </header>
      {hata && <p role="alert" className="uyari">{hata} <code>gokgoz isle</code> komutunun yazdığı oturum.json dosyasını seçin. Açık oturum değişmedi.</p>}
      {kesik && <p role="alert" className="uyari">Canlı görüntü kesildi. Son kare {saat(o, o.sure)}. Kamerayı ve <code>gokgoz canli</code> komutunun çalıştığını denetleyin; bağlantı gelince ekran kendiliğinden yenilenir.</p>}
      <p className="gizli" role="status">{duyuru}</p>
      <main className="ekran" id="icerik">
        <section className="sahne" aria-label="Gökyüzü ve zaman">
          <Gok o={o} i={i} secili={secili} sec={setSecili} />
          <div className="serit">
            <Serit o={o} t={t} />
            <input type="range" min={0} max={o.sure} step={o.adim} value={Math.round(t / o.adim) * o.adim}
              aria-label="Oturum zamanı" aria-valuetext={saat(o, t)}
              onChange={(e) => { setOynuyor(false); setIzle(false); setT(Number(e.target.value)); }} />
            <p className="aciklama">
              <span>Çizgiler uçuşların yüksekliği.</span>
              <span><i style={{ background: "var(--color-warning-bg)" }} />Uçuş verisi kesik</span>
              <span><i style={{ background: "var(--color-danger-bg)" }} />Kamera kaymış</span>
            </p>
            <div className="denetim">
              <span className="saat">{saat(o, t)}</span>
              <button type="button" onClick={oynat}>{oynuyor || izle ? "Duraklat" : "Oynat"}</button>
              {o.canli && !izle && <button type="button" onClick={() => { setOynuyor(false); setIzle(true); }}>Canlıya dön</button>}
              <button type="button" onClick={() => setHiz(HIZLAR[(HIZLAR.indexOf(hiz) + 1) % HIZLAR.length])}>Hız: {hiz} kat</button>
              <button type="button" className="ana" disabled={!siradaki} onClick={bilinmeyeneGit}>
                {siradaki ? "Sonraki bilinmeyen cisme git" : incelenen.size === 0 ? "Bilinmeyen cisim yok" : "Bütün bilinmeyenler incelendi"}
              </button>
            </div>
          </div>
        </section>

        <div className="yan">
          <section aria-labelledby="b-kamera">
            <h2 id="b-kamera">Kamera yönü</h2>
            <div className={`durum ${saglik.sinif}`}>
              <span className={saglik.sinif === "kotu" ? "unknown" : saglik.sinif ? "ambiguous" : "known"}>
                <Simge durum={saglik.sinif === "kotu" ? "kotu" : saglik.sinif ? "ambiguous" : "iyi"} />
              </span>
              <div>
                <p><strong>{saglik.baslik}</strong></p>
                <p>{saglik.aciklama}</p>
              </div>
            </div>
            <p className="aciklama">Son kalibrasyon {s0(o.kalibrasyon.ucak)} uçakla yapıldı, belirsizlik {s2(o.kalibrasyon.belirsizlik_derece)}°.</p>
          </section>

          <section aria-labelledby="b-cisim">
            <h2 id="b-cisim" ref={ayrinti} tabIndex={-1}>{iz ? `${iz[9] ?? `İz ${iz[0]}`}: ${DURUM[iz[8]].toLocaleLowerCase("tr-TR")}` : "Şu an gökyüzünde"}</h2>
            {iz && (
              <>
                <div className="durum">
                  <span className={iz[8]}><Simge durum={iz[8]} /></span>
                  <p>{neden(iz[8], kare.saglik[0], iz[11])}</p>
                </div>
                <dl className="olculer">
                  <dt>Yön</dt><dd>{yer(iz)}</dd>
                  <dt>Açısal hız</dt><dd>saniyede {s2(Math.hypot(iz[5] * Math.cos((iz[4] * Math.PI) / 180), iz[6]))}°</dd>
                  <dt>Uzaklık</dt><dd>{iz[10] === null ? "tek kamerayla ölçülemez" : `${s1(iz[10])} km (uçuş verisinden)`}</dd>
                </dl>
                <button type="button" aria-pressed={incelenen.has(iz[0])} onClick={() => isaretle(iz[0])}>
                  {incelenen.has(iz[0]) ? "İncelendi işaretini kaldır" : "İncelendi olarak işaretle"}
                </button>
              </>
            )}
            {kare.iz.length === 0 ? (
              <p className="bos">Görüş alanında cisim yok. Zaman çubuğunu ilerletin ya da oturumu oynatın.</p>
            ) : (
              <ul className="liste" aria-label="Görünen cisimler">
                {kare.iz.map((z) => (
                  <li key={z[0]}>
                    <button type="button" className="satir" aria-pressed={secili === z[0]} onClick={() => setSecili(secili === z[0] ? null : z[0])}>
                      <span className={z[8]}><Simge durum={z[8]} /></span>
                      <span><strong>{z[9] ?? `İz ${z[0]}`}</strong> {DURUM[z[8]]}{incelenen.has(z[0]) && ", incelendi"}<small>{yer(z)}</small></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="b-olay">
            <h2 id="b-olay">Olaylar</h2>
            {o.olay.length === 0 && <p className="bos">{o.canli ? "Henüz olay yok. Bilinmeyen cisim, uçuş verisi kesintisi ve kamera kayması burada listelenir." : "Bu oturumda olay yok."}</p>}
            <ul className="liste">
              {(o.canli ? o.olay.toReversed() : o.olay).map((e) => (
                <li key={`${e.t}-${e.tur}-${e.iz ?? ""}`}>
                  <button type="button" className="satir" onClick={() => git(e.t, e.iz)}>
                    <span className={SIMGE[e.durum]?.[0] ?? "known"}>
                      <Simge durum={SIMGE[e.durum]?.[1] ?? "iyi"} />
                    </span>
                    <span><strong>{saat(o, e.t)}</strong> {olayMetni(e)}{e.iz !== undefined && incelenen.has(e.iz) && ", incelendi"}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </main>
      <dialog ref={yardim} aria-labelledby="b-yardim">
        <h2 id="b-yardim">Klavye kısayolları</h2>
        <dl>
          <dt><kbd>B</kbd></dt><dd>Sonraki bilinmeyen cisme git</dd>
          <dt><kbd>O</kbd></dt><dd>Oynat ya da duraklat</dd>
          <dt><kbd>←</kbd> <kbd>→</kbd></dt><dd>Zaman çubuğundayken {s0(o.adim)} saniye geri ya da ileri</dd>
          <dt><kbd>Esc</kbd></dt><dd>Bu pencereyi kapat</dd>
        </dl>
        <label className="onay"><input type="checkbox" checked={kisayol} onChange={(e) => setKisayol(e.target.checked)} />Tek harfli kısayolları kullan</label>
        <button type="button" onClick={() => yardim.current?.close()}>Pencereyi kapat</button>
      </dialog>
    </>
  );
}
