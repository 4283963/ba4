import json
import time
import requests
import logging
from typing import Dict, Any
from config.config import config

logger = logging.getLogger(__name__)


class GoCallbackClient:
    def __init__(self):
        self.callback_url = config.go_callback_url
        self.timeout = 30
        self.max_retries = 3
        self.retry_delay = 2

    def send_result(self, task_id: str, analysis_result: Dict[str, Any], analysis_time: float) -> bool:
        payload = {
            'task_id': task_id,
            'total_points': analysis_result['total_points'],
            'mean': analysis_result['mean'],
            'variance': analysis_result['variance'],
            'std_dev': analysis_result['std_dev'],
            'max_value': analysis_result['max_value'],
            'min_value': analysis_result['min_value'],
            'dominant_period_meters': analysis_result['dominant_period_meters'],
            'max_bump_points': analysis_result['max_bump_points'],
            'analysis_time_seconds': analysis_time,
        }

        for attempt in range(self.max_retries):
            try:
                logger.info(f"Sending result for task {task_id} (attempt {attempt + 1}/{self.max_retries})")
                response = requests.post(
                    self.callback_url,
                    json=payload,
                    headers={'Content-Type': 'application/json'},
                    timeout=self.timeout
                )

                if response.status_code in (200, 201, 202):
                    logger.info(f"Successfully sent result for task {task_id}")
                    return True
                else:
                    logger.warning(
                        f"Unexpected status code {response.status_code} for task {task_id}: {response.text}"
                    )

            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed for task {task_id}: {e}")

            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay * (attempt + 1))

        logger.error(f"Failed to send result for task {task_id} after {self.max_retries} attempts")
        return False

    def send_failure(self, task_id: str, error_message: str) -> bool:
        payload = {
            'task_id': task_id,
            'status': 'failed',
            'error': error_message,
        }

        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    self.callback_url,
                    json=payload,
                    headers={'Content-Type': 'application/json'},
                    timeout=self.timeout
                )

                if response.status_code in (200, 201, 202):
                    logger.info(f"Successfully sent failure notification for task {task_id}")
                    return True

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to send failure notification: {e}")

            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay * (attempt + 1))

        return False

    def save_local_result(self, task_id: str, result: Dict[str, Any]) -> str:
        result_path = config.result_dir / f"{task_id}_py_result.json"
        with open(result_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        logger.info(f"Local result saved to: {result_path}")
        return str(result_path)
