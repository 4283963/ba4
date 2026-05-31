import numpy as np
from scipy import signal
from scipy.fft import fft, fftfreq
from typing import List, Dict, Tuple, Optional
import logging
import heapq
from config.config import config

logger = logging.getLogger(__name__)


class StreamingStats:
    """流式统计计算器 - 使用 Welford 算法在线计算均值和方差"""
    def __init__(self):
        self.n = 0
        self.mean = 0.0
        self.M2 = 0.0
        self.max_val = float('-inf')
        self.min_val = float('inf')

    def update(self, value: float):
        self.n += 1
        delta = value - self.mean
        self.mean += delta / self.n
        delta2 = value - self.mean
        self.M2 += delta * delta2

        if value > self.max_val:
            self.max_val = value
        if value < self.min_val:
            self.min_val = value

    def update_chunk(self, chunk: np.ndarray):
        """批量更新统计 - 使用分治Welford算法合并"""
        chunk_n = len(chunk)
        if chunk_n == 0:
            return

        chunk_mean = np.mean(chunk)
        chunk_M2 = np.sum((chunk - chunk_mean) ** 2)

        if self.n == 0:
            self.n = chunk_n
            self.mean = chunk_mean
            self.M2 = chunk_M2
            self.max_val = float(np.max(chunk))
            self.min_val = float(np.min(chunk))
        else:
            delta = chunk_mean - self.mean
            new_n = self.n + chunk_n
            new_mean = (self.n * self.mean + chunk_n * chunk_mean) / new_n
            self.M2 = self.M2 + chunk_M2 + delta * delta * self.n * chunk_n / new_n
            self.n = new_n
            self.mean = new_mean
            self.max_val = max(self.max_val, float(np.max(chunk)))
            self.min_val = min(self.min_val, float(np.min(chunk)))

    def get_stats(self) -> Dict:
        if self.n < 2:
            variance = 0.0
        else:
            variance = self.M2 / self.n
        return {
            'n': self.n,
            'mean': self.mean,
            'variance': variance,
            'std_dev': np.sqrt(variance),
            'max': self.max_val,
            'min': self.min_val,
        }


class BumpHeap:
    """颠簸点最小堆 - 始终保留Top N个最严重的颠簸点"""
    def __init__(self, max_size: int):
        self.max_size = max_size
        self.heap = []

    def add(self, index: int, position_meters: float, amplitude_mm: float, 
            detrended_value: float = 0.0, defect_type: str = "unknown"):
        entry = (amplitude_mm, index, position_meters, detrended_value, defect_type)
        if len(self.heap) < self.max_size:
            heapq.heappush(self.heap, entry)
        elif amplitude_mm > self.heap[0][0]:
            heapq.heappop(self.heap)
            heapq.heappush(self.heap, entry)

    def get_all(self) -> List[Dict]:
        bumps = []
        for amplitude, index, position, detrended, defect_type in sorted(self.heap, key=lambda x: -x[0]):
            bumps.append({
                'index': index,
                'position_meters': position,
                'amplitude_mm': amplitude,
                'detrended_value': detrended,
                'defect_type': defect_type,
            })
        return bumps


class WaveformAnalyzer:
    def __init__(self):
        self.sample_interval = config.sample_interval_m
        self.sample_rate = 1.0 / self.sample_interval
        self.bump_window = config.bump_window_size
        self.bump_threshold = config.bump_threshold_std
        self.max_bump_points = config.max_bump_points
        self.chunk_size = config.chunk_size

        self.fft_sample_rate = 100000
        self.fft_min_points = 10000

    def analyze_file(self, filepath: str) -> Dict:
        logger.info(f"Starting analysis of file: {filepath}")
        logger.info(f"Using streaming analysis (chunk size: {self.chunk_size})")

        logger.info("Pass 1/3: Computing statistics...")
        stats = self._compute_statistics_streaming(filepath)
        total_points = stats['n']
        std_dev = stats['std_dev']

        if total_points == 0:
            raise ValueError("No valid data found in file")

        logger.info(f"  Total points: {total_points}")
        logger.info(f"  Mean: {stats['mean']:.4f}")
        logger.info(f"  Std dev: {std_dev:.4f}")

        logger.info("Pass 2/3: Computing dominant period (with downsampling)...")
        dominant_period = self._find_dominant_period_streaming(filepath, total_points)
        logger.info(f"  Dominant period: {dominant_period:.2f} meters")

        logger.info("Pass 3/3: Finding bump points (sliding window)...")
        bump_points = self._find_bump_points_streaming(filepath, total_points, std_dev)
        logger.info(f"  Found {len(bump_points)} significant bump points")

        return {
            'total_points': total_points,
            'mean': stats['mean'],
            'variance': stats['variance'],
            'std_dev': stats['std_dev'],
            'max_value': stats['max'],
            'min_value': stats['min'],
            'dominant_period_meters': dominant_period,
            'max_bump_points': bump_points,
        }

    def _iter_file_chunks(self, filepath: str):
        """迭代器：分块读取文件"""
        with open(filepath, 'r') as f:
            chunk_data = []
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    value = float(line)
                    chunk_data.append(value)
                except ValueError:
                    continue

                if len(chunk_data) >= self.chunk_size:
                    yield np.array(chunk_data, dtype=np.float32)
                    chunk_data = []

            if chunk_data:
                yield np.array(chunk_data, dtype=np.float32)

    def _compute_statistics_streaming(self, filepath: str) -> Dict:
        """第一遍：流式计算统计量"""
        stats = StreamingStats()

        for i, chunk in enumerate(self._iter_file_chunks(filepath)):
            stats.update_chunk(chunk)
            if (i + 1) % 5 == 0:
                logger.info(f"  Processed chunk {i + 1}, "
                           f"{stats.n} points, "
                           f"mean={stats.mean:.4f}, "
                           f"std={np.sqrt(stats.M2 / max(1, stats.n)):.4f}")

        return stats.get_stats()

    def _find_dominant_period_streaming(self, filepath: str, total_points: int) -> float:
        """第二遍：降采样后做FFT周期检测"""
        if total_points < self.fft_min_points:
            return self._find_dominant_period_full(filepath)

        sample_ratio = min(1.0, self.fft_sample_rate / total_points)
        logger.info(f"  Downsampling ratio: {sample_ratio:.4f} "
                   f"({total_points} -> {int(total_points * sample_ratio)} points)")

        sampled_data = []
        sample_count = 0

        for chunk in self._iter_file_chunks(filepath):
            n = len(chunk)
            indices = np.arange(n)
            keep_mask = np.random.random(n) < sample_ratio
            sampled_data.extend(chunk[keep_mask].tolist())
            sample_count += n

        if len(sampled_data) < self.fft_min_points:
            return self._find_dominant_period_full(filepath)

        data = np.array(sampled_data, dtype=np.float32)
        n = len(data)

        detrended = data - np.mean(data)
        window = np.hanning(n)
        windowed = detrended * window

        fft_result = fft(windowed)
        freqs = fftfreq(n, d=self.sample_interval / sample_ratio)

        positive_mask = (freqs > 0) & (freqs < 1.0 / 0.5)
        positive_freqs = freqs[positive_mask]
        magnitude = np.abs(fft_result[positive_mask])

        if len(magnitude) == 0:
            return 0.0

        peak_idx = np.argmax(magnitude)
        dominant_freq = positive_freqs[peak_idx]

        if dominant_freq == 0:
            return 0.0

        period_meters = 1.0 / dominant_freq
        return float(period_meters)

    def _find_dominant_period_full(self, filepath: str) -> float:
        """小文件：全部加载做FFT"""
        all_data = []
        for chunk in self._iter_file_chunks(filepath):
            all_data.extend(chunk.tolist())

        if len(all_data) < 2:
            return 0.0

        data = np.array(all_data, dtype=np.float32)
        n = len(data)

        detrended = data - np.mean(data)
        window = np.hanning(n)
        windowed = detrended * window

        fft_result = fft(windowed)
        freqs = fftfreq(n, d=self.sample_interval)

        positive_mask = freqs > 0
        positive_freqs = freqs[positive_mask]
        magnitude = np.abs(fft_result[positive_mask])

        if len(magnitude) == 0:
            return 0.0

        peak_idx = np.argmax(magnitude)
        dominant_freq = positive_freqs[peak_idx]

        if dominant_freq == 0:
            return 0.0

        period_meters = 1.0 / dominant_freq
        return float(period_meters)

    def _find_bump_points_streaming(self, filepath: str, total_points: int, std_dev: float) -> List[Dict]:
        """第三遍：流式滑动窗口检测颠簸点"""
        if total_points < self.bump_window * 2:
            logger.warning(f"Data too short for bump detection: {total_points} points")
            return []

        threshold = self.bump_threshold * std_dev
        logger.info(f"  Threshold: {threshold:.4f} mm ({self.bump_threshold}σ)")

        bump_heap = BumpHeap(self.max_bump_points * 2)

        half_window = self.bump_window // 2
        overlap = half_window

        global_index = 0
        prev_chunk_tail = np.array([], dtype=np.float32)

        for chunk_idx, chunk in enumerate(self._iter_file_chunks(filepath)):
            chunk_with_overlap = np.concatenate([prev_chunk_tail, chunk])
            chunk_len = len(chunk_with_overlap)

            if chunk_len < self.bump_window:
                prev_chunk_tail = chunk_with_overlap
                global_index += len(chunk)
                continue

            detrended = signal.detrend(chunk_with_overlap)
            amplitude = np.abs(detrended)

            chunk_global_start = global_index - len(prev_chunk_tail)

            for i in range(half_window, chunk_len - half_window, max(1, half_window // 4)):
                window_data = amplitude[i - half_window:i + half_window]
                window_detrended = detrended[i - half_window:i + half_window]
                local_max_idx = np.argmax(window_data)
                local_amplitude = window_data[local_max_idx]
                local_detrended = window_detrended[local_max_idx]

                if local_amplitude > threshold:
                    defect_type = self._classify_defect_type(local_detrended)

                    global_idx = chunk_global_start + i - half_window + local_max_idx
                    position_meters = global_idx * self.sample_interval
                    bump_heap.add(
                        global_idx, 
                        float(position_meters), 
                        float(local_amplitude),
                        float(local_detrended),
                        defect_type
                    )

            prev_chunk_tail = chunk_with_overlap[-overlap:]
            global_index += len(chunk)

            if (chunk_idx + 1) % 5 == 0:
                logger.info(f"  Processed chunk {chunk_idx + 1}, "
                           f"candidate bumps collected: {len(bump_heap.heap)}")

        candidate_bumps = bump_heap.get_all()

        unique_bumps = self._merge_close_bumps(candidate_bumps, min_distance=5.0)

        top_bumps = unique_bumps[:self.max_bump_points]

        for bump in top_bumps:
            bump['severity'] = self._classify_severity(bump['amplitude_mm'], std_dev)
            bump['urgency_level'] = self._classify_urgency_level(bump['amplitude_mm'], std_dev)
            bump['repair_suggestion'] = self._get_repair_suggestion(
                bump['defect_type'], 
                bump['urgency_level']
            )
            bump.pop('index', None)
            bump.pop('detrended_value', None)

        return top_bumps

    def _merge_close_bumps(self, bumps: List[Dict], min_distance: float = 5.0) -> List[Dict]:
        if not bumps:
            return []

        selected = []
        used_indices = set()

        for bump in bumps:
            if bump['index'] in used_indices:
                continue

            current_pos = bump['position_meters']
            current_amp = bump['amplitude_mm']
            best_bump = bump

            for other in bumps:
                if other['index'] in used_indices:
                    continue
                if other['index'] == bump['index']:
                    continue

                distance = abs(other['position_meters'] - current_pos)
                if distance < min_distance:
                    if other['amplitude_mm'] > best_bump['amplitude_mm']:
                        best_bump = other
                    used_indices.add(other['index'])

            used_indices.add(best_bump['index'])
            selected.append(best_bump)

        return selected

    def _classify_defect_type(self, detrended_value: float) -> str:
        """判断缺陷类型
        - 负值（凹陷）: 轨道下沉
        - 正值（凸起）: 钢轨磨损/波磨
        """
        if detrended_value < -0.5:
            return "轨道下沉"
        elif detrended_value > 0.5:
            return "钢轨磨损"
        else:
            return "其他缺陷"

    def _classify_urgency_level(self, amplitude: float, std_dev: float) -> str:
        """根据颠簸数值划分紧急程度（一、二、三级）"""
        ratio = amplitude / std_dev
        if ratio >= 5.0:
            return "一级"
        elif ratio >= 3.5:
            return "二级"
        elif ratio >= 2.0:
            return "三级"
        else:
            return "观察"

    def _get_repair_suggestion(self, defect_type: str, urgency_level: str) -> str:
        """获取修补建议"""
        if defect_type == "轨道下沉":
            machine = "捣固机"
        elif defect_type == "钢轨磨损":
            machine = "打磨机"
        else:
            machine = "综合维修车"

        if urgency_level == "一级":
            priority = "立即处理"
        elif urgency_level == "二级":
            priority = "计划内处理"
        else:
            priority = "例行维护"

        return f"需要带{machine} ({priority})"

    def _classify_severity(self, amplitude: float, std_dev: float) -> str:
        ratio = amplitude / std_dev
        if ratio >= 5.0:
            return "极度严重"
        elif ratio >= 4.0:
            return "严重"
        elif ratio >= 3.0:
            return "中等"
        else:
            return "轻微"
