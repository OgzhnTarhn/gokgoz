import assert from "node:assert/strict";
import { test } from "node:test";
import { neden, saglikMetni } from "./metin.ts";
import { adKaymasi, araliklar, dogrula, kesildi, kareAni, kareNo, kuyruk, saat, sonrakiBilinmeyen, yaylar, yonAdi, type HamIz, type Kimlik, type Oturum } from "./oturum.ts";
import { yer } from "./metin.ts";

const iz = (id: number, x: number, durum: Kimlik): HamIz => [id, x, 0, 0, 20 + x, 0, 0, 1, durum, null, null];
const o: Oturum = {
  genislik: 100, yukseklik: 50, sure: 10, adim: 2, baslangic: "13:59", izgara: [],
  kalibrasyon: { ucak: 3, sure_saat: 3, belirsizlik_derece: 0.02 },
  kare: [
    { t: 0, iz: [iz(1, 0, "pending")], adsb: true, saglik: ["no_data", 0, 0] },
    { t: 2, iz: [iz(1, 1, "known")], adsb: false, saglik: ["ok", 0, 3] },
    { t: 4, iz: [], adsb: false, saglik: ["ok", 0, 3] },
    { t: 6, iz: [iz(1, 3, "known"), iz(2, 5, "unknown")], adsb: true, saglik: ["shifted", 0.5, 4] },
    { t: 8, iz: [iz(1, 4, "known")], adsb: true, saglik: ["shifted", 0.5, 4] },
  ],
  olay: [
    { t: 3, tur: "kimlik", iz: 1, durum: "unknown" },
    { t: 6, tur: "kimlik", iz: 2, durum: "unknown" },
    { t: 7, tur: "kimlik", iz: 3, durum: "known" },
  ],
};

test("saat ve kare numarasi", () => {
  assert.equal(saat(o, 95), "14:00:35");
  assert.equal(kareNo(o, 5.9), 2);
  assert.equal(kareNo(o, 999), 4);
  assert.equal(kareNo(o, -3), 0);
});

test("yon adlari sinirda dogru", () => {
  assert.equal(yonAdi(359), "kuzey");
  assert.equal(yonAdi(46), "kuzeydoğu");
  assert.equal(yonAdi(-90), "batı");
});

test("kuyruk kopuk izde yalniz son parcayi verir", () => {
  assert.deepEqual(kuyruk(o, 1, 4), [[3, 0], [4, 0]]);
  assert.deepEqual(kuyruk(o, 1, 4, 0), [[4, 0]]);
});

test("yay kimlik degisince parcalanir ve parcalar birlesik kalir", () => {
  const y = yaylar(o).find((a) => a.id === 1)!;
  assert.deepEqual(y.parca.map((p) => p.durum), ["pending", "known"]);
  assert.deepEqual(y.parca[1].nokta[0], y.parca[0].nokta.at(-1));
});

test("araliklar sona kadar acik kalan durumu kapatir", () => {
  assert.deepEqual(araliklar(o, (k) => !k.adsb), [[2, 6]]);
  assert.deepEqual(araliklar(o, (k) => k.saglik[0] === "shifted"), [[6, 10]]);
});

test("sonraki bilinmeyen incelenenleri atlar ve basa doner", () => {
  assert.equal(sonrakiBilinmeyen(o, 0, new Set())?.iz, 1);
  assert.equal(sonrakiBilinmeyen(o, 0, new Set([1]))?.iz, 2);
  assert.equal(sonrakiBilinmeyen(o, 9, new Set())?.iz, 1);
  assert.equal(sonrakiBilinmeyen(o, 0, new Set([1, 2])), null);
});

test("bozuk dosya reddedilir", () => {
  assert.throws(() => dogrula({ kare: [] }), /bozuk/);
  assert.throws(() => dogrula(null), /bozuk/);
  assert.throws(() => dogrula({ ...o, adim: 0 }), /bozuk/);
  assert.throws(() => dogrula({ ...o, baslangic: "<b>" }), /bozuk/);
  assert.equal(dogrula(o), o);
});

test("bilinmeyen iddiasi kamera denetimine gore yumusar", () => {
  assert.match(neden("unknown", "ok"), /Kuş da olabilir.*doğrulandı/);
  assert.match(neden("unknown", "ok", "keskin"), /keskin.*drone/);
  assert.match(neden("unknown", "ok", "duz"), /kuş da düz/);
  assert.doesNotMatch(neden("known", "ok", "keskin"), /keskin/);
  assert.match(neden("unknown", "no_data"), /temkinli/);
  assert.doesNotMatch(neden("unverified", "shifted"), /yayınlayan bir uçak yok/);
});

test("esit aralikli olmayan karelerde dogru kare ve saat", () => {
  const g: Oturum = { ...o, benzetim: false, baslangic: "10:00:05", kare: [0, 2.03, 4.01, 9].map((t) => ({ ...o.kare[0], t })) };
  assert.equal(kareNo(g, 2), 0);
  assert.equal(kareNo(g, 8.9), 2);
  assert.equal(kareAni(g, 2), 2.03);
  assert.equal(kareAni(g, 2.03), 2.03);
  assert.equal(kareAni(g, 9.5), g.sure);
  assert.equal(saat(g, 55), "10:01:00");
});

test("gercek kayit kendi ucuslariyla dogrulanmis sayilmaz", () => {
  assert.match(saglikMetni(o.kare[0], false).aciklama, /kendi uçuşlarıyla/);
  assert.match(saglikMetni({ ...o.kare[0], saglik: ["shifted", 0.09, 0] }, false).aciklama, /manzara.*0,09/);
});

test("yakin cisimlerin adlari ust uste binmez", () => {
  const o = { genislik: 3840, yukseklik: 2160 } as Oturum;
  const z = (x: number, y: number) => [1, x, y, 0, 0, 0, 0, 0, "known", null, null] as HamIz;
  assert.deepEqual(adKaymasi(o, [z(3300, 1720), z(3340, 1740), z(500, 1720)]), [0, 1, 0]);
  assert.deepEqual(adKaymasi(o, [z(1000, 500), z(1000, 1500)]), [0, 0]);
  assert.equal(new Set(adKaymasi(o, [z(900, 500), z(900, 500), z(900, 500)])).size, 3);
});

test("kuzey 360 degil 0 derece yazilir", () => {
  const z = (az: number) => [1, 0, 0, az, 12, 0, 0, 0, "known", null, null] as HamIz;
  assert.equal(yer(z(359.7)), "0° kuzey, 12° yukarıda");
  assert.equal(yer(z(359.4)), "359° kuzey, 12° yukarıda");
});

test("donan canli akis fark edilir", () => {
  const kare = [{ t: 0, iz: [], adsb: true, saglik: ["ok", 0, 3] }];
  const v = { genislik: 10, yukseklik: 10, sure: 1, adim: 1, baslangic: "10:00:00", kare, olay: [], izgara: [], kalibrasyon: { ucak: 3, sure_saat: 1, belirsizlik_derece: 0.1 } };
  const o = dogrula({ ...v, canli: { oturum: 1, taban: 0, son_kare: 1000, gecikme: 0.3 } });
  assert.equal(kesildi(o, 1005), false);
  assert.equal(kesildi(o, 1011), true);
  assert.equal(kesildi(dogrula(v), 9e9), false);
  assert.throws(() => dogrula({ ...v, canli: {} }));
});
