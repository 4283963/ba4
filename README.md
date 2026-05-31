# 高铁轨道几何状态不平顺度动态分析引擎

## 项目概述

本项目是一个高铁轨道几何状态不平顺度动态分析系统，采用 Go + Python 双服务架构：

- **Go 服务 (端口 8080)**: 负责 HTTP API 接口、文件上传、任务队列管理、状态追踪
- **Python 服务 (端口 8081)**: 负责波形数据分析、数学计算、颠簸点识别

## 系统架构

```
用户 → Go API服务 → 共享目录 → Python分析服务
         ↑                         ↓
         └────── 结果回调 ──────────┘
```

### 数据流向
1. 用户上传测速文本文件（每行一个轨道高低起伏数值）
2. Go 服务保存文件到共享目录，创建任务并入队
3. Go 服务通知 Python 服务有新任务
4. Python 服务读取文件，执行数学分析
5. Python 服务将分析结果回调给 Go 服务
6. Go 服务更新任务状态，保存结果到本地文件

## 目录结构

```
ba4/
├── go-service/              # Go 任务分发服务
│   ├── main.go             # 服务入口
│   ├── go.mod              # Go 模块依赖
│   ├── config/             # 配置加载
│   ├── models/             # 数据模型 (Task, Result, TaskStore)
│   ├── storage/            # 文件存储管理
│   ├── queue/              # 任务队列 (多worker)
│   ├── callback/           # Python 通知器
│   └── handler/            # HTTP API 处理器
├── python-analyzer/        # Python 波形分析服务
│   ├── main.py             # 服务入口
│   ├── requirements.txt    # Python 依赖
│   ├── config/             # 配置模块
│   ├── analyzer/           # 波形分析核心算法
│   └── communicator/       # Go 回调客户端
├── shared/                 # 共享目录
│   ├── uploads/            # 上传的原始数据文件
│   └── results/            # 分析结果文件
├── config/                 # 公共配置
├── scripts/                # 启动脚本和工具
└── logs/                   # 运行日志
```

## 核心功能

### Go 服务功能
- ✅ 大文件上传 (最大 1GB)
- ✅ 任务队列管理 (多 worker 并发)
- ✅ 任务状态追踪 (pending → queued → processing → completed/failed)
- ✅ Python 分析器通知
- ✅ 分析结果接收与存储
- ✅ JSON 结果下载
- ✅ 格式化分析报告生成
- ✅ RESTful API

### Python 分析功能
- ✅ 大文件分块读取 (百万级数据点)
- ✅ **数学统计计算**: 均值、方差、标准差、极值
- ✅ **FFT 频谱分析**: 检测波形主周期
- ✅ **颠簸点识别**: 滑动窗口检测异常值
- ✅ **严重程度分级**: 轻微/中等/严重/极度严重
- ✅ 邻近颠簸点合并去重
- ✅ 分析结果本地存储
- ✅ Go 服务结果回调 (带重试机制)

## 数学分析原理

### 1. 方差计算
```
方差 σ² = Σ(xi - μ)² / N
标准差 σ = √σ²
```
用于衡量轨道整体不平顺程度。

### 2. 波形周期检测
使用 **快速傅里叶变换 (FFT)** 对去趋势后的数据进行频谱分析，找到幅值最大的频率分量对应的周期：
```
周期 T = 1 / f (米)
```
其中 f 是主频率分量 (Hz，按采样间隔转换为米)。

### 3. 颠簸点识别
1. 对数据进行去趋势处理 (消除缓慢漂移)
2. 滑动窗口计算局部极值
3. 超过 `3σ` 阈值的点标记为颠簸点
4. 按振幅排序，合并相近点
5. 输出 Top N 最严重颠簸点

## 快速开始

### 1. 启动服务

```bash
# 一键启动两个服务
bash scripts/start_all.sh

# 或者分别启动
bash scripts/start_python.sh    # 先启动 Python
bash scripts/start_go.sh        # 再启动 Go
```

### 2. 生成测试数据

```bash
# 生成 1 公里轨道测试数据 (约 4 万个点，~3MB)
python3 scripts/generate_test_data.py --km 1

# 生成 10 公里数据 (约 40 万个点，~30MB)
python3 scripts/generate_test_data.py --km 10

# 生成 100 公里数据 (约 400 万个点，~300MB)
python3 scripts/generate_test_data.py --km 100 --bumps 100
```

### 3. 上传文件并分析

```bash
# 上传文件
curl -X POST -F "file=@shared/uploads/test_track_1km.txt" http://localhost:8080/api/upload

# 返回结果示例:
# {"task_id": "550e8400-e29b-41d4-a716-446655440000", "status": "queued"}
```

### 4. 查询任务状态

```bash
# 用返回的 task_id 查询
curl http://localhost:8080/api/task/550e8400-e29b-41d4-a716-446655440000
```

### 5. 下载分析结果

```bash
# 下载 JSON 格式结果
curl -o result.json http://localhost:8080/api/task/<task_id>/result

# 下载格式化分析报告
curl -o analysis.txt http://localhost:8080/api/task/<task_id>/analysis
```

## API 文档

### Go 服务 (端口 8080)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传数据文件 (multipart/form-data) |
| GET  | `/api/task/:id` | 获取任务状态 |
| GET  | `/api/tasks` | 获取所有任务列表 |
| GET  | `/api/task/:id/result` | 下载 JSON 结果 |
| GET  | `/api/task/:id/analysis` | 下载分析报告 |
| GET  | `/api/task/:id/stream` | 流式获取结果 |
| GET  | `/api/health` | 健康检查 |

### Python 服务 (端口 8081)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/task` | 接收任务通知 (Go 调用) |
| POST | `/analyze` | 同步分析 (调试用) |
| GET  | `/task/:id` | 获取 Python 端任务状态 |
| GET  | `/tasks` | 获取所有 Python 任务 |
| GET  | `/health` | 健康检查 |

## 分析结果字段说明

```json
{
  "task_id": "uuid",
  "total_points": 40000,
  "mean": 0.0123,
  "variance": 2.345,
  "std_dev": 1.531,
  "max_value": 15.234,
  "min_value": -12.345,
  "dominant_period_meters": 20.5,
  "max_bump_points": [
    {
      "position_meters": 1234.5,
      "amplitude_mm": 12.34,
      "severity": "严重"
    }
  ],
  "analysis_time_seconds": 2.34
}
```

### 严重程度分级

| 级别 | 阈值 (标准差倍数) | 说明 |
|------|------------------|------|
| 极度严重 | ≥ 5.0σ | 需要立即维修 |
| 严重 | ≥ 4.0σ | 计划内维修 |
| 中等 | ≥ 3.0σ | 持续监测 |
| 轻微 | < 3.0σ | 正常波动 |

## 配置参数

可以通过环境变量修改以下配置：

### Go 服务
- `SERVER_PORT`: 服务端口 (默认 8080)
- `UPLOAD_DIR`: 上传目录
- `RESULT_DIR`: 结果目录
- `PYTHON_NOTIFY_URL`: Python 通知地址

### Python 服务
- `PYTHON_PORT`: 服务端口 (默认 8081)
- `SAMPLE_INTERVAL_MM`: 采样间隔毫米 (默认 25mm)
- `BUMP_THRESHOLD_STD`: 颠簸阈值标准差倍数 (默认 3.0)
- `MAX_BUMP_POINTS`: 最大输出颠簸点数 (默认 50)
- `CHUNK_SIZE`: 文件读取块大小 (默认 100万点)

## 停止服务

```bash
bash scripts/stop_all.sh
```

## 查看日志

```bash
# Go 服务日志
tail -f logs/go.log

# Python 服务日志
tail -f logs/python.log
```

## 技术栈

- **Go 1.21+**: Gin Web 框架, UUID
- **Python 3.8+**: Flask, NumPy, SciPy, Requests

## 性能说明

- 1 公里数据 (4 万点): 分析约 1-2 秒
- 10 公里数据 (40 万点): 分析约 3-5 秒
- 100 公里数据 (400 万点): 分析约 20-30 秒
- 内存占用: 约为数据文件大小的 2-3 倍

## 数据文件格式

纯文本文件，每行一个浮点数，表示轨道高低起伏的毫米值：

```
0.1234
-0.0567
0.2345
...
```

采样间隔默认为 25mm，可通过 `SAMPLE_INTERVAL_MM` 配置。
