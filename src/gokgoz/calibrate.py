"""Kamera yonunu, odagi, bozulmayi ve saat farkini ADS-B yorungelerinden kestirir.

Her ucusun ortak hatalari (gecikme, konum yanliligi, merkez yanliligi) gurultu gibi ortalanamaz;
bir izin 1000 karesi de olsa ayni yonde yanlis olabilir. Bu yuzden ucus basina ek bilinmeyen olarak
modele girer ve Schur tumleyeniyle elenir. Raporlanan kovaryans boylece bu yanliliklari da icerir.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.stats import chi2

from gokgoz.adsb import Trajectory
from gokgoz.camera import PARAM_NAMES, angular_error, project, rotation, unproject
from gokgoz.geo import apparent_direction

ALL_NAMES = (*PARAM_NAMES, "tau")
# Ara degerleme hatasi kalin kuyrukludur ve model kovaryansi bunu az tahmin eder.
# Katsayi gelistirme tohumlarinda secildi, ayri bir gunun trafiginde sinandi (ADR 3).
COV_INFLATION = 1.5
MAX_GAP = 45.0
MAX_SAMPLES = 25
_STEPS = np.array([1e-5, 1e-5, 1e-5, 0.05, 0.01, 0.01, 1e-5, 1e-5])


@dataclass
class Track:
    """Bir cismin kamera zamanli piksel izi."""

    id: str
    t: np.ndarray
    px: np.ndarray
    sigma_px: float = 0.7


@dataclass
class Prior:
    """On bilgi; sira ALL_NAMES. sigma = 0 parametreyi sabitler."""

    mean: np.ndarray
    sigma: np.ndarray

    @classmethod
    def rough(cls, yaw, pitch, f, width, height, tau=0.0) -> "Prior":
        """Pusula ve egim olcer duzeyinde kaba baslangic."""
        d = np.pi / 180
        return cls(
            np.array([yaw, pitch, 0.0, f, width / 2, height / 2, 0.0, 0.0, tau]),
            np.array([10 * d, 4 * d, 3 * d, 0.07 * f, 15.0, 15.0, 0.1, 0.0, 1.5]),
        )


@dataclass
class NuisanceSigma:
    """Ucus basina ortak hatalarin beklenen buyuklugu."""

    latency_mean: float = 0.1
    latency: float = 0.2
    vertical: float = 30.0
    horizontal_default: float = 60.0
    centroid_px: float = 1.0
    jitter_m: float = 7.0  # nokta gurultusu ve ara degerleme, ornek basina


@dataclass
class Calibration:
    p: np.ndarray
    tau: float
    cov: np.ndarray
    used: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    rms_px: float = np.nan
    converged: bool = False


def save_calibration(cal: Calibration, path, width: int, height: int, hours: float) -> None:
    """Canli izlemenin okuyacagi dosya. Kameranin yonunu icerir; git disinda tutulur."""
    data = {
        "p": cal.p.tolist(), "tau": cal.tau, "cov": cal.cov.tolist(),
        "used": [list(m) for m in cal.used], "rejected": [list(m) for m in cal.rejected],
        "rms_px": cal.rms_px, "converged": cal.converged,
        "width": width, "height": height, "hours": hours,
    }  # fmt: skip
    Path(path).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def load_calibration(path) -> tuple[Calibration, dict]:
    """(kalibrasyon, {"width", "height", "hours"})."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    cal = Calibration(
        np.array(d["p"], dtype=float), float(d["tau"]), np.array(d["cov"], dtype=float),
        [tuple(m) for m in d["used"]], [tuple(m) for m in d["rejected"]],
        float(d["rms_px"]), bool(d["converged"]),
    )  # fmt: skip
    if cal.p.shape != (8,) or cal.cov.shape != (9, 9):
        raise ValueError("kalibrasyon dosyasi bozuk")
    return cal, {k: d[k] for k in ("width", "height", "hours")}


def horizontal_sigma(traj: Trajectory, nuisance: NuisanceSigma) -> float:
    """Yorungenin bildirdigi yatay sigma; bilinmiyorsa varsayilan."""
    s = traj.sigma_m[np.isfinite(traj.sigma_m)]
    return float(np.median(s)) if len(s) else nuisance.horizontal_default


def tangent_basis(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Yonlerin (capraz yukseklik, yukseklik) teget eksenleri."""
    h = np.maximum(np.hypot(d[..., 0], d[..., 1]), 1e-9)
    ce = np.stack([d[..., 1] / h, -d[..., 0] / h, np.zeros_like(h)], -1)
    el = np.stack([-d[..., 2] * d[..., 0] / h, -d[..., 2] * d[..., 1] / h, h], -1)
    return ce, el


class _Problem:
    """Butun ucuslarin orneklerini tek dizide tutar; turevler toplu hesaplanir."""

    def __init__(self, pairs, prior, nuisance, site_h):
        self.pairs, self.prior, self.site_h = pairs, prior, site_h
        t, px, sig, idx = [], [], [], []
        for i, (trk, _) in enumerate(pairs):
            k = np.unique(np.linspace(0, len(trk.t) - 1, min(len(trk.t), MAX_SAMPLES)).astype(int))
            t.append(np.asarray(trk.t)[k])
            px.append(np.asarray(trk.px)[k])
            sig.append(np.full(len(k), trk.sigma_px))
            idx.append(np.full(len(k), i))
        self.t, self.px = np.concatenate(t), np.concatenate(px)
        self.sig_px, self.idx = np.concatenate(sig), np.concatenate(idx)
        self.sig, self.jitter_m = self.sig_px.copy(), nuisance.jitter_m
        n = len(pairs)
        self.starts = np.searchsorted(self.idx, np.arange(n + 1))
        self.u0 = np.tile([nuisance.latency_mean, 0, 0, 0, 0, 0], (n, 1)).astype(float)
        sh = np.array([horizontal_sigma(tr, nuisance) for _, tr in pairs])
        self.u_info = (
            1.0
            / np.column_stack(
                [
                    np.full(n, nuisance.latency),
                    sh,
                    sh,
                    np.full(n, nuisance.vertical),
                    np.full(n, nuisance.centroid_px),
                    np.full(n, nuisance.centroid_px),
                ]
            )
            ** 2
        )
        self.free = np.asarray(prior.sigma) > 0

    def positions(self, tau, u):
        pos, vel = np.empty((len(self.t), 3)), np.empty((len(self.t), 3))
        for i, (_, tr) in enumerate(self.pairs):
            s = slice(self.starts[i], self.starts[i + 1])
            pos[s], vel[s], _, _ = tr.at(self.t[s] + tau + u[i, 0], MAX_GAP)
        return pos + u[self.idx, 1:4], vel

    def predict(self, p, pos):
        good = np.isfinite(pos[:, 0])
        px = np.full((len(pos), 2), np.nan)
        px[good], _ = project(p, apparent_direction(pos[good], self.site_h))
        return px

    def evaluate(self, th, u, jac=True):
        """Artiklari, ucus maliyetlerini ve istenirse turevleri dondurur."""
        p = th[:8]
        pos, vel = self.positions(th[8], u)
        r = self.px - self.predict(p, pos) - u[self.idx, 4:6]
        ok = np.isfinite(r).all(axis=1)
        r = np.where(ok[:, None], r, 0.0) / self.sig[:, None]
        data = np.bincount(self.idx, (r**2).sum(1), len(self.pairs))
        cost = data + (self.u_info * (u - self.u0) ** 2).sum(1)
        dof = 2 * np.bincount(self.idx, ok, len(self.pairs))
        if not jac:
            return cost, dof
        n = len(self.t)
        jt, ju = np.zeros((n, 2, 9)), np.zeros((n, 2, 6))
        for j in np.flatnonzero(self.free[:8]):
            e = np.zeros(8)
            e[j] = _STEPS[j]
            jt[..., j] = (self.predict(p + e, pos) - self.predict(p - e, pos)) / (2 * _STEPS[j])
        for j in range(3):
            e = np.zeros(3)
            e[j] = 1.0
            ju[..., 1 + j] = (self.predict(p, pos + e) - self.predict(p, pos - e)) / 2.0
        ju[..., 0] = np.einsum("nij,nj->ni", ju[..., 1:4], vel)
        ju[:, 0, 4] = ju[:, 1, 5] = 1.0
        if self.free[8]:
            jt[..., 8] = ju[..., 0]
        w = (ok / self.sig)[:, None, None]
        return cost, dof, r, np.nan_to_num(jt) * w, np.nan_to_num(ju) * w

    def normal(self, th, u, weight):
        """Ucus bilinmeyenleri elenmis normal denklemler."""
        cost, dof, r, jt, ju = self.evaluate(th, u)

        def total(a):
            return np.add.reduceat(a, self.starts[:-1], axis=0)

        att = total(np.einsum("nij,nik->njk", jt, jt))
        atu = total(np.einsum("nij,nik->njk", jt, ju))
        auu = total(np.einsum("nij,nik->njk", ju, ju))
        bt, bu = total(np.einsum("nij,ni->nj", jt, r)), total(np.einsum("nij,ni->nj", ju, r))
        auu[:, np.arange(6), np.arange(6)] += self.u_info
        bu += self.u_info * (self.u0 - u)
        inv = np.linalg.inv(auu)
        g = atu @ inv
        a = np.einsum("n,nij->ij", weight, att - g @ atu.transpose(0, 2, 1))
        b = np.einsum("n,ni->i", weight, bt - np.einsum("nij,nj->ni", g, bu))
        info = np.zeros(9)
        info[self.free] = 1.0 / np.asarray(self.prior.sigma)[self.free] ** 2
        a[np.arange(9), np.arange(9)] += info
        b += info * (self.prior.mean - th)
        return cost, dof, a, b, inv, atu, bu

    def prior_cost(self, th):
        d = (th - self.prior.mean)[self.free] / np.asarray(self.prior.sigma)[self.free]
        return float(d @ d)

    def solve(self, th, u, active, robust, max_iter):
        """Levenberg-Marquardt. robust acikken ucuslar maliyetine gore yumusakca kisilir."""
        lam, free = 1e-4, np.flatnonzero(self.free)

        def score(cost, dof):
            c = cost[active]
            if robust:
                s = 4.0 * np.maximum(dof[active], 2)
                c = s * c / (s + c)
            return float(c.sum())

        cov, ok = np.zeros((9, 9)), False
        rng = np.linalg.norm(self.positions(th[8], u)[0], axis=1)
        far = np.where(np.isfinite(rng), rng, np.inf)
        self.sig = np.hypot(self.sig_px, th[3] * self.jitter_m / far)
        for _ in range(max_iter):
            cost, dof = self.evaluate(th, u, jac=False)
            w = active.astype(float)
            if robust:
                s = 4.0 * np.maximum(dof, 2)
                w = w * (s / (s + cost)) ** 2
            now = score(cost, dof) + self.prior_cost(th)
            _, _, a, b, inv, atu, bu = self.normal(th, u, w)
            for _ in range(8):
                m = a[np.ix_(free, free)].copy()
                scale = np.diag(m).copy()
                m[np.arange(len(free)), np.arange(len(free))] += lam * scale
                step = np.zeros(9)
                step[free] = np.linalg.solve(m, b[free])
                du = np.einsum("nij,nj->ni", inv, bu - np.einsum("nij,i->nj", atu, step))
                c2, d2 = self.evaluate(th + step, u + du, jac=False)
                new = score(c2, d2) + self.prior_cost(th + step)
                if np.isfinite(new) and new <= now + 1e-9 and d2.sum() >= 0.8 * dof.sum():
                    break
                lam *= 10
            else:
                ok = True
                break
            th, u, lam = th + step, u + du, max(lam / 10, 1e-9)
            if now - new < 1e-6 * (1 + now):
                ok = True
                break
        a = self.normal(th, u, active.astype(float))[2]
        cov[np.ix_(free, free)] = np.linalg.inv(a[np.ix_(free, free)])
        return th, u, cov, ok


def refine(pairs, prior, nuisance=None, site_h=0.0, max_iter=30, start=None) -> Calibration:
    """Eslesmis (iz, yorunge) ciftlerinden parametreleri ve belirsizligi kestirir."""
    nuisance = nuisance or NuisanceSigma()
    th = np.array(prior.mean if start is None else start, dtype=float)
    if len(pairs) < 2:
        return Calibration(th[:8], th[8], np.diag(np.asarray(prior.sigma) ** 2))
    pr = _Problem(pairs, prior, nuisance, site_h)
    u, active = pr.u0.copy(), np.ones(len(pairs), dtype=bool)
    th, u, cov, ok = pr.solve(th, u, active, True, max_iter)
    for _ in range(6):
        cost, dof = pr.evaluate(th, u, jac=False)
        # Hafif uyumsuzluk kovaryansi buyutur, yalniz agir uyumsuzluk ucusu attirir.
        limit = np.maximum(chi2.ppf(0.999, np.maximum(dof, 1)), 3.0 * dof)
        new = (cost <= limit) & (dof >= 6)
        if new.sum() < max(2, 0.6 * len(pairs)):
            # Cogunluk uyusmuyorsa cozum guvenilir degildir; en iyi %60 tutulur ve isaretlenir.
            order = np.argsort(cost / np.maximum(dof, 1))
            new = np.zeros(len(pairs), dtype=bool)
            new[order[: max(2, int(np.ceil(0.6 * len(pairs))))]] = True
            active, ok = new, False
            th, u, cov, _ = pr.solve(th, u, active, False, max_iter)
            break
        same = np.array_equal(new, active)
        active = new
        th, u, cov, ok = pr.solve(th, u, active, False, max_iter)
        if same:
            break
    cost, dof, r, _, _ = pr.evaluate(th, u)
    cov = (
        cov * COV_INFLATION * max(1.0, float(np.median(cost[active] / np.maximum(dof[active], 1))))
    )
    names = [(trk.id, tr.icao) for trk, tr in pairs]
    sel = active[pr.idx]
    return Calibration(
        p=th[:8],
        tau=float(th[8]),
        cov=cov,
        used=[n for n, a in zip(names, active, strict=True) if a],
        rejected=[n for n, a in zip(names, active, strict=True) if not a],
        rms_px=float(np.sqrt(np.mean((r[sel] * pr.sig[sel, None]) ** 2))),
        converged=ok,
    )


def _sampled(tracks, k):
    idx = [np.linspace(0, len(t.t) - 1, k).astype(int) for t in tracks]
    return (
        np.stack([np.asarray(t.t)[i] for t, i in zip(tracks, idx, strict=True)]),
        np.stack([np.asarray(t.px)[i] for t, i in zip(tracks, idx, strict=True)]),
    )


def _predicted(trajs, times, site_h):
    """(yorunge, iz, ornek, 3) gorunen yonler; kapsam disi nan."""
    out = np.full((len(trajs), *times.shape, 3), np.nan)
    lo, hi = times.min(), times.max()
    for j, tr in enumerate(trajs):
        if tr.t[-1] < lo or tr.t[0] > hi:
            continue
        pos, _, _, ok = tr.at(times.ravel(), MAX_GAP)
        d = np.full((times.size, 3), np.nan)
        d[ok] = apparent_direction(pos[ok], site_h)
        out[j] = d.reshape(*times.shape, 3)
    return out


def _median_distance(d_obs, d_pred, min_common=5):
    ang = angular_error(d_obs, d_pred)
    n = np.isfinite(ang).sum(-1)
    big = np.where(np.isfinite(ang), ang, np.inf)
    med = np.sort(big, axis=-1)
    med = np.take_along_axis(med, np.maximum((n - 1) // 2, 0)[..., None], -1)[..., 0]
    return np.where(n >= min_common, med, np.inf)


def associate(tracks, trajs, p, tau, gate_rad, site_h=0.0):
    """Her izi, acikca en yakin yorungeye esler; belirsiz olani bos birakir."""
    tracks = [t for t in tracks if len(t.t) >= 5]
    if not tracks or not trajs:
        return []
    times, px = _sampled(tracks, 11)
    obs = unproject(p, px.reshape(-1, 2)).reshape(*times.shape, 3)
    dist = _median_distance(obs[None], _predicted(trajs, times + tau, site_h))
    pairs = []
    for i, trk in enumerate(tracks):
        order = np.argsort(dist[:, i])
        best = dist[order[0], i]
        second = dist[order[1], i] if len(order) > 1 else np.inf
        # Iki aday da izi benzer iyilikte acikliyorsa eslesme yapilmaz.
        if best < gate_rad and second >= min(gate_rad, 2 * max(best, np.radians(0.05))):
            pairs.append((trk, trajs[order[0]]))
    return pairs


def _to_ypr(r_cam_enu):
    """(..., 3, 3) donme matrislerinden yaw, pitch, roll."""
    fwd, right = r_cam_enu[..., 2, :], r_cam_enu[..., 0, :]
    pitch = np.arcsin(np.clip(fwd[..., 2], -1, 1))
    yaw = np.arctan2(fwd[..., 0], fwd[..., 1])
    sy, cy, sp, cp = np.sin(yaw), np.cos(yaw), np.sin(pitch), np.cos(pitch)
    right0 = np.stack([cy, -sy, np.zeros_like(cy)], -1)
    down0 = np.stack([sy * sp, cy * sp, -cp], -1)
    roll = np.arctan2((right * down0).sum(-1), (right * right0).sum(-1))
    return np.stack([yaw, pitch, roll], -1)


def bootstrap(tracks, trajs, prior, site_h=0.0, nuisance=None):
    """Eslesme bilinmeden kaba yon bulur: her (iz, yorunge) cifti bir yon onerir, izler oylar."""
    tracks = sorted((t for t in tracks if len(t.t) >= 8), key=lambda t: -len(t.t))[:40]
    if len(tracks) < 2 or not trajs:
        return None
    mean, sigma = np.asarray(prior.mean, float), np.asarray(prior.sigma, float)
    times, px = _sampled(tracks, 7)
    p_cam = mean[:8].copy()
    cam = unproject(p_cam, px.reshape(-1, 2)) @ rotation(p_cam).T
    cam = cam.reshape(*times.shape, 3)
    hyps = []
    # Saat farki bir ucagi 1-2 derece kaydirabilir; bu yuzden izgarada denenir.
    for tau in mean[8] + sigma[8] * np.array([-1.5, -0.75, 0.0, 0.75, 1.5]):
        pred = _predicted(trajs, times + tau, site_h)
        full = np.isfinite(pred).all(axis=(-1, -2))
        j, i = np.nonzero(full)
        if not len(j):
            continue
        d, c = pred[j, i], cam[i]
        uu, _, vt = np.linalg.svd(np.einsum("nki,nkj->nij", c, d))
        s = np.ones((len(j), 3))
        s[:, 2] = np.linalg.det(uu @ vt)
        rot = np.einsum("nij,nj,njk->nik", uu, s, vt)
        ypr = _to_ypr(rot)
        dev = ypr - mean[:3]
        dev[:, 0] = (dev[:, 0] + np.pi) % (2 * np.pi) - np.pi
        shape = np.median(angular_error(np.einsum("nki,nij->nkj", c, rot), d), axis=-1)
        # Kisa izde roll zayif belirlenir; roll on bilgiyle sinirlanip ortaya cekilir.
        keep = (np.abs(dev[:, :2]) < 2.5 * sigma[:2] + 1e-9).all(1) & (shape < np.radians(0.5))
        for k in np.flatnonzero(keep):
            q = p_cam.copy()
            q[:3] = ypr[k]
            q[2] = np.clip(ypr[k, 2], mean[2] - sigma[2], mean[2] + sigma[2])
            m = len(c[k]) // 2
            for _ in range(3):  # roll degisince orta noktanin yonunu koru
                got = c[k, m] @ rotation(q)
                az = np.arctan2(d[k, m, 0], d[k, m, 1]) - np.arctan2(got[0], got[1])
                q[0] += (az + np.pi) % (2 * np.pi) - np.pi
                q[1] += np.arcsin(d[k, m, 2]) - np.arcsin(np.clip(got[2], -1, 1))
            dist = _median_distance((cam @ rotation(q))[None], pred).min(0)
            hit = dist < np.radians(2.0)
            hyps.append((int(hit.sum()), -float(dist[hit].sum()), q, tau))
    hyps.sort(key=lambda h: (h[0], h[1]), reverse=True)
    best, tried = None, []
    for n, _, q, tau in hyps:
        if len(tried) >= 6 or n < 2:
            break
        if any(abs(q[0] - a[0]) + abs(q[1] - a[1]) < 0.01 and tau == b for a, b in tried):
            continue
        tried.append((q, tau))
        th = np.append(q, tau)
        for gate in (2.5, 1.0):
            pairs = associate(tracks, trajs, th[:8], th[8], np.radians(gate), site_h)
            if len(pairs) < 2:
                break
            c = refine(pairs, prior, nuisance, site_h, 15, start=th)
            th = np.append(c.p, c.tau)
        else:
            good = associate(tracks, trajs, th[:8], th[8], np.radians(0.5), site_h)
            if best is None or len(good) > best[0]:
                best = (len(good), th)
    return None if best is None or best[0] < 2 else (best[1][:8], float(best[1][8]))


def calibrate(tracks, trajs, prior, nuisance=None, site_h=0.0):
    """Eslesme bilinmeden uctan uca kalibrasyon; bulunamazsa None."""
    start = bootstrap(tracks, trajs, prior, site_h, nuisance)
    if start is None:
        return None
    th, cal = np.append(*start), None
    for gate in (1.5, 0.7, 0.7):
        pairs = associate(tracks, trajs, th[:8], th[8], np.radians(gate), site_h)
        if len(pairs) < 2:
            return None
        cal = refine(pairs, prior, nuisance, site_h, start=th)
        th = np.append(cal.p, cal.tau)
    return cal


def direction_jacobian(p, px) -> np.ndarray:
    """(M, 2, 8): kamera parametrelerinin piksel yonune (capraz yukseklik, yukseklik) etkisi."""
    ce, el = tangent_basis(unproject(p, px))
    out = np.empty((len(px), 2, 8))
    for j in range(8):
        e = np.zeros(8)
        e[j] = _STEPS[j]
        d = (unproject(p + e, px) - unproject(p - e, px)) / (2 * _STEPS[j])
        out[:, 0, j], out[:, 1, j] = (d * ce).sum(1), (d * el).sum(1)
    return out


def direction_covariance(cal: Calibration, px) -> np.ndarray:
    """Kamera belirsizliginin verilen piksellerdeki yon hatasi kovaryansi (rad^2)."""
    j = direction_jacobian(cal.p, np.atleast_2d(np.asarray(px, dtype=float)))
    return j @ cal.cov[:8, :8] @ j.transpose(0, 2, 1)


def reported_sigma(cal: Calibration) -> float:
    """Kalibrasyonun goruntu merkezindeki yon belirsizligi (rad)."""
    return float(np.sqrt(np.trace(direction_covariance(cal, cal.p[4:6])[0])))


def trustworthy(cal: Calibration | None, min_aircraft: int = 3, max_sigma: float = 2e-3) -> bool:
    """ADR 5: cozum kullanilabilir mi, yoksa kayda devam mi edilmeli."""
    if cal is None or not cal.converged or len(cal.used) < min_aircraft:
        return False
    return reported_sigma(cal) <= max_sigma
