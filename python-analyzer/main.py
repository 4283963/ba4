import logging
import threading
import time
import json
from pathlib import Path
from queue import Queue
from flask import Flask, request, jsonify

from config.config import config
from analyzer.waveform_analyzer import WaveformAnalyzer
from communicator.go_client import GoCallbackClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("track-analysis-python")

app = Flask(__name__)

config.ensure_dirs()

analyzer = WaveformAnalyzer()
go_client = GoCallbackClient()
task_queue = Queue()

active_tasks = {}
active_tasks_lock = threading.Lock()


class TaskWorker(threading.Thread):
    def __init__(self, worker_id):
        super().__init__(daemon=True)
        self.worker_id = worker_id

    def run(self):
        logger.info(f"Worker {self.worker_id} started")
        while True:
            try:
                task = task_queue.get()
                if task is None:
                    break
                self.process_task(task)
            except Exception as e:
                logger.error(f"Worker {self.worker_id} error: {e}")
            finally:
                task_queue.task_done()

    def process_task(self, task):
        task_id = task['task_id']
        filepath = task['filepath']
        filename = task['filename']

        logger.info(f"Worker {self.worker_id}: Processing task {task_id} for file {filename}")

        with active_tasks_lock:
            active_tasks[task_id] = {
                'status': 'processing',
                'start_time': time.time(),
                'filename': filename,
            }

        start_time = time.time()

        try:
            if not Path(filepath).exists():
                raise FileNotFoundError(f"File not found: {filepath}")

            result = analyzer.analyze_file(filepath)

            analysis_time = time.time() - start_time
            result['analysis_time_seconds'] = analysis_time

            logger.info(f"Task {task_id} completed in {analysis_time:.2f} seconds")

            go_client.save_local_result(task_id, result)

            callback_success = go_client.send_result(task_id, result, analysis_time)

            with active_tasks_lock:
                active_tasks[task_id] = {
                    'status': 'completed' if callback_success else 'completed_local',
                    'end_time': time.time(),
                    'duration': analysis_time,
                    'filename': filename,
                }

        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            analysis_time = time.time() - start_time

            with active_tasks_lock:
                active_tasks[task_id] = {
                    'status': 'failed',
                    'end_time': time.time(),
                    'duration': analysis_time,
                    'error': str(e),
                    'filename': filename,
                }

            go_client.send_failure(task_id, str(e))

        logger.info(f"Worker {self.worker_id}: Finished task {task_id}")


@app.route('/task', methods=['POST'])
def receive_task():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data'}), 400

        required_fields = ['task_id', 'filepath', 'filename']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing field: {field}'}), 400

        task_id = data['task_id']

        with active_tasks_lock:
            if task_id in active_tasks and active_tasks[task_id]['status'] == 'processing':
                return jsonify({
                    'status': 'already_processing',
                    'task_id': task_id
                }), 202

            active_tasks[task_id] = {
                'status': 'queued',
                'queued_time': time.time(),
                'filename': data['filename'],
            }

        task_queue.put({
            'task_id': task_id,
            'filepath': data['filepath'],
            'filename': data['filename'],
            'file_size': data.get('file_size', 0),
        })

        logger.info(f"Task {task_id} queued for file: {data['filename']}")
        logger.info(f"Queue size: {task_queue.qsize()}")

        return jsonify({
            'status': 'accepted',
            'task_id': task_id,
            'queue_position': task_queue.qsize(),
        }), 202

    except Exception as e:
        logger.error(f"Error receiving task: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/task/<task_id>', methods=['GET'])
def get_task_status(task_id):
    with active_tasks_lock:
        task_info = active_tasks.get(task_id)

    if not task_info:
        return jsonify({'error': 'Task not found'}), 404

    return jsonify({
        'task_id': task_id,
        **task_info,
        'queue_size': task_queue.qsize(),
    })


@app.route('/tasks', methods=['GET'])
def list_tasks():
    with active_tasks_lock:
        tasks_list = [
            {'task_id': tid, **info}
            for tid, info in active_tasks.items()
        ]

    return jsonify({
        'tasks': tasks_list,
        'queue_size': task_queue.qsize(),
        'active_workers': sum(
            1 for t in tasks_list if t.get('status') == 'processing'
        ),
    })


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'ok',
        'service': 'track-analysis-python',
        'queue_size': task_queue.qsize(),
        'time': time.time(),
    })


@app.route('/analyze', methods=['POST'])
def analyze_sync():
    try:
        data = request.get_json()
        filepath = data.get('filepath')

        if not filepath or not Path(filepath).exists():
            return jsonify({'error': 'Invalid file path'}), 400

        result = analyzer.analyze_file(filepath)
        return jsonify(result)

    except Exception as e:
        logger.error(f"Sync analysis error: {e}")
        return jsonify({'error': str(e)}), 500


def start_workers(num_workers=2):
    for i in range(num_workers):
        worker = TaskWorker(i + 1)
        worker.start()
    logger.info(f"Started {num_workers} worker threads")


if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("高铁轨道几何状态不平顺度分析引擎 - Python 分析服务")
    logger.info("=" * 60)
    logger.info(f"Server port: {config.server_port}")
    logger.info(f"Upload directory: {config.upload_dir}")
    logger.info(f"Result directory: {config.result_dir}")
    logger.info(f"Go callback URL: {config.go_callback_url}")
    logger.info(f"Sample interval: {config.sample_interval_m} meters")
    logger.info(f"Chunk size: {config.chunk_size} points")
    logger.info("=" * 60)

    start_workers(num_workers=2)

    app.run(
        host='0.0.0.0',
        port=config.server_port,
        debug=False,
        threaded=True
    )
