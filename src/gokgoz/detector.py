"""Kucuk ucaklar icin tam evrisimli nokta dedektoru (PyTorch)."""

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

_STRIDE = 4
_EPS = 1e-4


class _ResBlock(nn.Module):
    """Iki 3x3 evrisimli, genisletilmis artik blok."""

    def __init__(self, channels: int, dilation: int) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(
            channels, channels, 3, padding=dilation, dilation=dilation, bias=False
        )
        self.bn1 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(
            channels, channels, 3, padding=dilation, dilation=dilation, bias=False
        )
        self.bn2 = nn.BatchNorm2d(channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y = F.relu(self.bn1(self.conv1(x)))
        y = self.bn2(self.conv2(y))
        return F.relu(x + y)


class PointNet(nn.Module):
    """Gri goruntuden nokta isi haritasi ve hucresel ofset tahmin eden kucuk ag."""

    def __init__(self, width: int = 16) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(1, width, 3, padding=1, bias=False),
            nn.BatchNorm2d(width),
            nn.ReLU(inplace=True),
            nn.Conv2d(width, 2 * width, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(2 * width),
            nn.ReLU(inplace=True),
            nn.Conv2d(2 * width, 4 * width, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(4 * width),
            nn.ReLU(inplace=True),
        )
        self.blocks = nn.Sequential(
            _ResBlock(4 * width, 1),
            _ResBlock(4 * width, 2),
            _ResBlock(4 * width, 4),
        )
        self.head = nn.Conv2d(4 * width, 3, 1)
        nn.init.zeros_(self.head.bias)
        with torch.no_grad():
            self.head.bias[0] = -5.0

    @staticmethod
    def contrast(x: torch.Tensor) -> torch.Tensor:
        """Goruntuden 31x31 yerel ortalamayi cikarir. C++ karsiligi: local_contrast."""
        # Ayrik iki adim: sonuc kare havuzla ayni, genis goruntude cok daha hizli.
        local = F.avg_pool2d(x, (31, 1), stride=1, padding=(15, 0), count_include_pad=False)
        local = F.avg_pool2d(local, (1, 31), stride=1, padding=(0, 15), count_include_pad=False)
        return (x - local) * 8.0

    def features(self, x: torch.Tensor) -> torch.Tensor:
        """Kontrast goruntusunden (B,3,H/4,W/4) isi/ofset uretir; ONNX'e yalniz bu kisim yazilir."""
        return self.head(self.blocks(self.stem(x)))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """(B,1,H,W) goruntuden (B,3,H/4,W/4) isi/ofset uretir."""
        return self.features(self.contrast(x))


def make_target(
    points: list[np.ndarray],
    h: int,
    w: int,
    sigma_px: float = 4.0,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Nokta listesinden isi, ofset ve maske hedeflerini uretir."""
    gh, gw = h // _STRIDE, w // _STRIDE
    b = len(points)
    heat = np.zeros((b, 1, gh, gw), dtype=np.float32)
    offset = np.zeros((b, 2, gh, gw), dtype=np.float32)
    mask = np.zeros((b, 1, gh, gw), dtype=np.float32)
    ys = (np.arange(gh, dtype=np.float32) + 0.5) * _STRIDE
    xs = (np.arange(gw, dtype=np.float32) + 0.5) * _STRIDE
    cx, cy = np.meshgrid(xs, ys)
    inv = 1.0 / (2.0 * float(sigma_px) ** 2)
    for i, pts in enumerate(points):
        p = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
        if p.shape[0] == 0:
            continue
        dx = p[:, 0][:, None, None] - cx[None]
        dy = p[:, 1][:, None, None] - cy[None]
        d2 = dx * dx + dy * dy
        g = np.exp(-d2 * inv)
        col = np.clip(np.floor(p[:, 0] / _STRIDE).astype(np.int64), 0, gw - 1)
        row = np.clip(np.floor(p[:, 1] / _STRIDE).astype(np.int64), 0, gh - 1)
        g[np.arange(p.shape[0]), row, col] = 1.0
        heat[i, 0] = g.max(axis=0)
        nearest = np.argmin(d2, axis=0)
        m = np.zeros((gh, gw), dtype=bool)
        for r, c in zip(row, col, strict=True):
            m[max(0, r - 1) : r + 2, max(0, c - 1) : c + 2] = True
        mask[i, 0] = m.astype(np.float32)
        rr, cc = np.nonzero(m)
        k = nearest[rr, cc]
        offset[i, 0, rr, cc] = (p[k, 0] - cx[rr, cc]) / _STRIDE
        offset[i, 1, rr, cc] = (p[k, 1] - cy[rr, cc]) / _STRIDE
    return torch.from_numpy(heat), torch.from_numpy(offset), torch.from_numpy(mask)


def loss_fn(
    out: torch.Tensor,
    heat: torch.Tensor,
    offset: torch.Tensor,
    mask: torch.Tensor,
    ignore: torch.Tensor | None = None,
) -> torch.Tensor:
    """CenterNet odak kaybi + maskeli L1 ofset kaybi."""
    pred = torch.sigmoid(out[:, :1]).clamp(_EPS, 1.0 - _EPS)
    pos = heat >= 1.0 - 1e-6
    neg = ~pos
    pos_loss = -torch.log(pred) * (1.0 - pred).pow(2.0) * pos
    neg_loss = -torch.log(1.0 - pred) * pred.pow(2.0) * (1.0 - heat).pow(4.0) * neg
    per_cell = pos_loss + neg_loss
    if ignore is not None:
        per_cell = per_cell * (~ignore.bool())
    num_pos = pos.sum().clamp(min=1).float()
    heat_loss = per_cell.sum() / num_pos
    off_loss = (torch.abs(out[:, 1:] - offset) * mask).sum() / num_pos
    return heat_loss + 0.5 * off_loss


def decode(
    out: torch.Tensor,
    k: int = 50,
    min_score: float = 0.01,
) -> list[np.ndarray]:
    """Isi haritasindan 3x3 maksimum havuzu ile tepe noktalari secer."""
    heat = torch.sigmoid(out[:, :1])
    pooled = F.max_pool2d(heat, kernel_size=3, stride=1, padding=1)
    keep = (heat == pooled) & (heat >= float(min_score))
    results: list[np.ndarray] = []
    for i in range(out.shape[0]):
        rows, cols = torch.nonzero(keep[i, 0], as_tuple=True)
        scores = heat[i, 0, rows, cols]
        order = torch.argsort(scores, descending=True)[: max(0, int(k))]
        rows, cols, scores = rows[order], cols[order], scores[order]
        dx = out[i, 1, rows, cols]
        dy = out[i, 2, rows, cols]
        x = (cols.float() + 0.5 + dx) * _STRIDE
        y = (rows.float() + 0.5 + dy) * _STRIDE
        det = torch.stack([x, y, scores], dim=1).detach().cpu().numpy().astype(np.float32)
        results.append(det.reshape(-1, 3))
    return results


class _Features(nn.Module):
    def __init__(self, model: PointNet) -> None:
        super().__init__()
        self.model = model

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.model.features(x)


def export_onnx(model: nn.Module, path: str, opset: int = 17) -> None:
    """Agi dinamik H/W ile ONNX'e yazar. Girdi ham goruntu degil PointNet.contrast ciktisidir."""
    model = _Features(model).eval()
    dummy = torch.zeros(1, 1, 64, 64)
    torch.onnx.export(
        model,
        dummy,
        path,
        opset_version=opset,
        input_names=["contrast"],
        output_names=["out"],
        dynamic_axes={"contrast": {2: "height", 3: "width"}, "out": {2: "h4", 3: "w4"}},
        dynamo=False,
    )
