"""Procedural equirectangular day sky (blue gradient + cumulus fields + sun glow)
-> assets/sky/day_sky.png (2048x1024).  Pure numpy; periodic spectral noise layers
combined with a warped cloud deck for crisp cumulus edges."""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 2048, 1024
sun_az_deg, sun_el_deg = 205.0, 42.0


def spectral_fbm(nx, ny, seed, beta=1.9):
    rng = np.random.default_rng(seed)
    white = rng.normal(size=(ny, nx))
    F = np.fft.fft2(white)
    ky = np.fft.fftfreq(ny)[:, None] * ny
    kx = np.fft.fftfreq(nx)[None, :] * nx
    k = np.sqrt(kx * kx + ky * ky)
    k[0, 0] = 1.0
    amp = k ** (-beta)
    amp[0, 0] = 0
    f = np.real(np.fft.ifft2(F * amp))
    f = (f - f.min()) / (f.max() - f.min())
    return f.astype(np.float32)


def sample_bilinear(f, cx, cy):
    h, w = f.shape
    cx = np.mod(cx, w)
    cy = np.clip(cy, 0, h - 1.001)
    ix = np.floor(cx).astype(int) % w
    iy = np.floor(cy).astype(int)
    tx = cx - np.floor(cx)
    ty = cy - iy
    ix2 = (ix + 1) % w
    return (f[iy, ix] * (1 - tx) * (1 - ty) + f[iy, ix2] * tx * (1 - ty) +
            f[iy + 1, ix] * (1 - tx) * ty + f[iy + 1, ix2] * tx * ty)


def main():
    u = (np.arange(W, dtype=np.float32) + 0.5) / W
    v = (np.arange(H, dtype=np.float32) + 0.5) / H
    phi = (u - 0.5) * 2 * np.pi
    el = (v - 0.5) * np.pi
    PHI, EL = np.meshgrid(phi, el)
    sin_el = np.sin(EL)
    up = np.clip(sin_el, 0, 1)
    eln = np.clip(EL / (np.pi / 2), 0, 1)

    # --- sky gradient -------------------------------------------------------
    zen = np.array([0.075, 0.275, 0.66], dtype=np.float32)
    mid = np.array([0.24, 0.50, 0.86], dtype=np.float32)
    hor = np.array([0.70, 0.84, 0.96], dtype=np.float32)
    t = up ** 0.55
    low = np.clip(t / 0.38, 0, 1) ** 0.8
    high = np.clip((t - 0.38) / 0.62, 0, 1)
    sky = hor[None, None, :] * (1 - low[..., None]) + mid[None, None, :] * low[..., None]
    sky = sky * (1 - high[..., None]) + zen[None, None, :] * high[..., None]
    sun_az = np.radians(sun_az_deg)
    haze = np.exp(-(up / 0.075)) * (0.55 + 0.45 * np.cos(PHI - sun_az))
    sky = sky * (1 - haze[..., None] * 0.30) + np.array([0.95, 0.93, 0.88], dtype=np.float32)[None, None, :] * (haze[..., None] * 0.30)
    below = np.clip(-sin_el * 8.0, 0, 1)
    ground = np.array([0.34, 0.42, 0.34], dtype=np.float32)
    sky = sky * (1 - below[..., None]) + ground[None, None, :] * below[..., None]

    # --- clouds: soft cumulus layers mapped in equirect space -----------------
    f1 = spectral_fbm(1024, 512, 11, beta=1.75)
    f2 = spectral_fbm(1024, 512, 29, beta=1.30)
    f3 = spectral_fbm(1024, 512, 53, beta=1.55)
    cx = (u * 1024.0)[None, :] * np.ones((H, 1), dtype=np.float32)
    cy = ((1.0 - eln) ** 1.32) * 470.0 + 14.0 * np.sin(PHI * 3.0 + 0.7)
    cy = np.clip(cy, 0.0, 510.0)
    c1 = sample_bilinear(f1, cx, cy)
    c2 = sample_bilinear(f2, cx, cy * 1.15 + 12.0)
    c3 = sample_bilinear(f3, cx * 1.7 + 200.0, cy)
    cover = c1 * 0.66 + c2 * 0.24 + c3 * 0.10
    band = np.clip((EL - 0.060) / 0.12, 0, 1) ** 0.5 * np.clip((1.46 - EL) / 0.55, 0, 1)
    dens = np.clip((cover - 0.425) / 0.20, 0, 1) ** 1.0 * band
    dens = dens * np.clip(1.15 - eln * 0.50, 0.45, 1.0)
    # shading: bright top, slightly grey-blue base
    lit = np.clip((c2 - 0.45) * 1.9 + 0.58, 0.0, 1.0)
    thick = np.clip((cover - 0.56) / 0.26, 0, 1)
    shade = np.clip(0.84 + 0.16 * lit - 0.20 * thick, 0.50, 1.0)
    warm = np.clip(np.cos(PHI - sun_az), 0, 1)
    ccol = np.stack([shade * (0.97 + 0.03 * warm), shade * 0.975, shade * (0.955 + 0.02 * warm)], axis=-1)
    sky = sky * (1 - dens[..., None] * 0.94) + ccol * (dens[..., None] * 0.94)

    # --- sun glow ------------------------------------------------------------
    el_s, az_s = np.radians(sun_el_deg), np.radians(sun_az_deg)
    sx, sy, sz = np.cos(el_s) * np.cos(az_s), np.cos(el_s) * np.sin(az_s), np.sin(el_s)
    cosang = np.clip(np.cos(EL) * np.cos(PHI) * sx + np.cos(EL) * np.sin(PHI) * sy + np.sin(EL) * sz, -1, 1)
    ang = np.arccos(cosang)
    glow = np.exp(-(ang / 0.15) ** 2) * 0.28 + np.exp(-(ang / 0.032) ** 2) * 1.25
    disk = (ang < 0.0115).astype(np.float32) * 2.6
    sky = sky + (glow + disk)[..., None] * np.array([1.0, 0.94, 0.82], dtype=np.float32)[None, None, :]

    out = np.clip(sky, 0, 1) ** (1 / 2.2)
    out = out[::-1]
    img = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    os.makedirs(os.path.join(ROOT, "assets", "sky"), exist_ok=True)
    dst = os.path.join(ROOT, "assets", "sky", "day_sky.png")
    Image.fromarray(img).save(dst)
    print("wrote", dst, img.shape)


if __name__ == "__main__":
    main()
