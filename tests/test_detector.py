"""Tests for gokgoz.detector: tiny fully convolutional point detector."""

import math

import numpy as np
import pytest
import torch

from gokgoz.detector import PointNet, decode, export_onnx, loss_fn, make_target


def _logit(p):
    p = torch.clamp(torch.as_tensor(p, dtype=torch.float32), 1e-6, 1 - 1e-6)
    return torch.log(p / (1 - p))


def test_output_shape():
    model = PointNet()
    x = torch.rand(2, 1, 64, 96)
    out = model(x)
    assert out.shape == (2, 3, 16, 24)
    assert torch.isfinite(out).all()
    assert PointNet(width=8)(torch.rand(1, 1, 32, 40)).shape == (1, 3, 8, 10)


def test_parameter_count_below_400k():
    n = sum(p.numel() for p in PointNet().parameters())
    assert 0 < n < 400_000


def test_make_target_peak_mask_and_offsets():
    pts = [np.array([[10.3, 20.7]], dtype=np.float32)]
    heat, offset, mask = make_target(pts, 64, 64)
    assert heat.shape == (1, 1, 16, 16) and offset.shape == (1, 2, 16, 16)
    assert mask.shape == (1, 1, 16, 16)
    # cell containing the point: col=2, row=5
    assert heat[0, 0, 5, 2].item() == pytest.approx(1.0, abs=1e-6)
    # Gaussian of pixel distance from the neighbouring cell centre (14.0, 22.0)
    d2 = (14.0 - 10.3) ** 2 + (22.0 - 20.7) ** 2
    assert heat[0, 0, 5, 3].item() == pytest.approx(math.exp(-d2 / (2 * 4.0**2)), abs=1e-5)
    # mask is the 3x3 block around the point cell
    assert mask[0, 0, 4:7, 1:4].sum().item() == 9.0 and mask.sum().item() == 9.0
    # offsets are in cells relative to the cell centre
    dx, dy = (10.3 - 2.5 * 4) / 4, (20.7 - 5.5 * 4) / 4
    np.testing.assert_allclose(offset[0, :, 5, 2].numpy(), [dx, dy], atol=1e-5)


def test_perfect_output_decodes_to_points():
    pts = [np.array([[10.3, 20.7], [50.1, 12.9]], dtype=np.float32)]
    heat, offset, mask = make_target(pts, 64, 64)
    out = torch.cat([_logit(heat), offset], dim=1)
    dets = decode(out, k=50, min_score=0.01)
    assert isinstance(dets, list) and len(dets) == 1
    d = dets[0]
    assert d.shape[1] == 3 and d.shape[0] >= 2
    for px, py in pts[0]:
        dist = np.hypot(d[:, 0] - px, d[:, 1] - py)
        assert dist.min() < 1e-4


def test_decode_ordering_k_limit_and_nms():
    out = torch.full((2, 3, 16, 16), -20.0)
    out[:, 1:] = 0.0
    peaks = {
        (2, 2): 0.9,
        (2, 3): 0.85,  # adjacent to (2, 2): suppressed by 3x3 max-pool NMS
        (5, 7): 0.5,
        (10, 3): 0.7,
        (12, 12): 0.3,
        (14, 14): 0.005,  # below min_score
    }
    for (r, c), s in peaks.items():
        out[0, 0, r, c] = float(_logit(s))
    dets = decode(out, k=50, min_score=0.01)
    assert len(dets) == 2
    d = dets[0]
    assert d.shape == (4, 3)
    np.testing.assert_allclose(d[:, 2], [0.9, 0.7, 0.5, 0.3], atol=1e-4)
    np.testing.assert_allclose(d[:, 0], [10.0, 14.0, 30.0, 50.0], atol=1e-4)
    np.testing.assert_allclose(d[:, 1], [10.0, 42.0, 22.0, 50.0], atol=1e-4)
    d2 = decode(out, k=2, min_score=0.01)[0]
    assert d2.shape == (2, 3)
    np.testing.assert_allclose(d2[:, 2], [0.9, 0.7], atol=1e-4)
    assert dets[1].shape == (0, 3)


def test_ignore_mask_removes_masked_cells():
    out = torch.zeros(1, 3, 16, 16)
    heat0 = torch.zeros(1, 1, 16, 16)
    offset = torch.zeros(1, 2, 16, 16)
    mask = torch.zeros(1, 1, 16, 16)
    mask[0, 0, 4:7, 1:4] = 1.0
    ignore = mask.bool()
    full = loss_fn(out, heat0, offset, mask, ignore=None)
    part = loss_fn(out, heat0, offset, mask, ignore=ignore)
    assert full.item() > 0
    assert part.item() == pytest.approx(full.item() * (256 - 9) / 256, rel=1e-4)
    # ignoring every cell removes the heat loss entirely
    none = loss_fn(out, heat0, offset, mask, ignore=torch.ones_like(mask, dtype=torch.bool))
    assert none.item() == pytest.approx(0.0, abs=1e-6)
    # the positive cell's loss is removed too
    heat1 = heat0.clone()
    heat1[0, 0, 5, 2] = 1.0
    part1 = loss_fn(out, heat1, offset, mask, ignore=ignore)
    assert part1.item() == pytest.approx(part.item(), rel=1e-4)
    # the offset loss is not affected by the ignore mask
    off = torch.ones(1, 2, 16, 16)
    d_full = loss_fn(out, heat0, off, mask).item() - full.item()
    d_part = loss_fn(out, heat0, off, mask, ignore=ignore).item() - part.item()
    assert d_full > 0 and d_full == pytest.approx(d_part, rel=1e-4)


def _adam_step(params, state, lr=0.02, b1=0.9, b2=0.999, eps=1e-8):
    # hand-rolled Adam: torch.optim costs several seconds to import on first use
    state["t"] += 1
    t = state["t"]
    with torch.no_grad():
        for i, p in enumerate(params):
            if p.grad is None:
                continue
            g = p.grad
            m, v = state["m"][i], state["v"][i]
            m.mul_(b1).add_(g, alpha=1 - b1)
            v.mul_(b2).addcmul_(g, g, value=1 - b2)
            p.addcdiv_(m / (1 - b1**t), (v / (1 - b2**t)).sqrt().add_(eps), value=-lr)


def test_overfit_single_dot_decreases_loss_and_finds_dot():
    torch.manual_seed(0)
    h = w = 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.exp(-((xx + 0.5 - 30.0) ** 2 + (yy + 0.5 - 26.0) ** 2) / (2 * 1.2**2))
    x = torch.from_numpy(img[None, None].astype(np.float32))
    pts = [np.array([[30.0, 26.0]], dtype=np.float32)]
    heat, offset, mask = make_target(pts, h, w)
    model = PointNet(width=8)
    params = list(model.parameters())
    zeros = [torch.zeros_like(p) for p in params]
    state = {"t": 0, "m": [z.clone() for z in zeros], "v": [z.clone() for z in zeros]}
    losses = []
    for _ in range(150):
        model.zero_grad()
        loss = loss_fn(model(x), heat, offset, mask)
        loss.backward()
        _adam_step(params, state)
        losses.append(loss.item())
    assert losses[-1] < losses[0] * 0.5
    model.eval()
    with torch.no_grad():
        dets = decode(model(x), k=50, min_score=0.01)[0]
    assert dets.shape[0] >= 1
    assert np.hypot(dets[0, 0] - 30.0, dets[0, 1] - 26.0) < 2.0


def test_onnx_export_runs_in_onnxruntime(tmp_path):
    ort = pytest.importorskip("onnxruntime")
    torch.manual_seed(0)
    model = PointNet(width=8).eval()
    path = tmp_path / "detector.onnx"
    export_onnx(model, str(path), opset=17)
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    assert sess.get_inputs()[0].name == "image"
    assert sess.get_outputs()[0].name == "out"
    for h, w in [(64, 64), (96, 128)]:
        x = torch.rand(1, 1, h, w)
        with torch.no_grad():
            ref = model(x).numpy()
        got = sess.run(["out"], {"image": x.numpy()})[0]
        assert got.shape == ref.shape == (1, 3, h // 4, w // 4)
        assert np.abs(got - ref).max() < 1e-4


def test_local_mean_matches_square_pool():
    torch.manual_seed(0)
    x = torch.rand(1, 1, 64, 96)
    m = PointNet().eval()
    seen = []
    m.stem.register_forward_pre_hook(lambda _, a: seen.append(a[0]))
    m(x)
    kare = torch.nn.functional.avg_pool2d(x, 31, stride=1, padding=15, count_include_pad=False)
    assert torch.allclose(seen[0], (x - kare) * 8.0, atol=1e-5)
