#!/usr/bin/env python3
"""
高铁轨道几何状态不平顺度测试数据生成器

生成模拟的轨道高低起伏检测数据，包含：
- 基础噪声
- 周期性波形
- 随机颠簸点
- 趋势漂移
"""

import numpy as np
import argparse
import os
from pathlib import Path


def generate_track_data(
    duration_km: float = 1.0,
    sample_interval_mm: float = 25.0,
    noise_std: float = 1.5,
    period_meters: float = 20.0,
    amplitude_mm: float = 3.0,
    num_bumps: int = 10,
    bump_amplitude_range: tuple = (5.0, 15.0),
    drift_slope: float = 0.001,
    seed: int = 42,
) -> np.ndarray:
    np.random.seed(seed)

    total_meters = duration_km * 1000
    sample_interval_m = sample_interval_mm / 1000.0
    num_samples = int(total_meters / sample_interval_m)

    print(f"Generating {num_samples} data points...")
    print(f"Total distance: {total_meters:.1f} meters")
    print(f"Sample interval: {sample_interval_mm} mm")

    x = np.arange(num_samples) * sample_interval_m

    noise = np.random.normal(0, noise_std, num_samples)

    if period_meters > 0:
        frequency = 1.0 / period_meters
        periodic = amplitude_mm * np.sin(2 * np.pi * frequency * x + np.random.uniform(0, 2 * np.pi))
    else:
        periodic = np.zeros_like(x)

    drift = drift_slope * x

    bumps = np.zeros_like(x)
    bump_positions = np.sort(np.random.uniform(100, total_meters - 100, num_bumps))

    for pos in bump_positions:
        bump_amp = np.random.uniform(*bump_amplitude_range)
        bump_width = np.random.uniform(0.5, 3.0)
        bump_sign = np.random.choice([-1, 1])
        bumps += bump_sign * bump_amp * np.exp(-((x - pos) ** 2) / (2 * bump_width ** 2))

    data = noise + periodic + drift + bumps

    return data


def save_to_file(data: np.ndarray, filepath: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w') as f:
        for value in data:
            f.write(f"{value:.6f}\n")
    file_size = os.path.getsize(filepath)
    print(f"\nData saved to: {filepath}")
    print(f"File size: {file_size / 1024 / 1024:.2f} MB")


def main():
    parser = argparse.ArgumentParser(description='Generate track geometry test data')
    parser.add_argument('--km', type=float, default=1.0,
                        help='Track length in kilometers (default: 1.0)')
    parser.add_argument('--interval', type=float, default=25.0,
                        help='Sample interval in millimeters (default: 25)')
    parser.add_argument('--bumps', type=int, default=10,
                        help='Number of simulated bumps (default: 10)')
    parser.add_argument('--period', type=float, default=20.0,
                        help='Dominant period in meters, 0 for no periodic component (default: 20)')
    parser.add_argument('--output', type=str, default=None,
                        help='Output file path (default: shared/uploads/test_track_<km>km.txt)')
    parser.add_argument('--seed', type=int, default=42,
                        help='Random seed (default: 42)')

    args = parser.parse_args()

    data = generate_track_data(
        duration_km=args.km,
        sample_interval_mm=args.interval,
        num_bumps=args.bumps,
        period_meters=args.period,
        seed=args.seed,
    )

    if args.output is None:
        script_dir = Path(__file__).resolve().parent
        project_dir = script_dir.parent
        output_dir = project_dir / "shared" / "uploads"
        output_path = output_dir / f"test_track_{args.km}km.txt"
    else:
        output_path = Path(args.output)

    save_to_file(data, str(output_path))

    print(f"\nData statistics:")
    print(f"  Mean:     {np.mean(data):.4f} mm")
    print(f"  Std Dev:  {np.std(data):.4f} mm")
    print(f"  Variance: {np.var(data):.4f} mm²")
    print(f"  Max:      {np.max(data):.4f} mm")
    print(f"  Min:      {np.min(data):.4f} mm")


if __name__ == '__main__':
    main()
