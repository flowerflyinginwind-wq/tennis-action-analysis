# AI 网球教练

轻量级网球动作分析工具：手机浏览器上传侧拍视频，分析**正手 / 反手 / 发球**，获取生物力学指标与教练建议。

## 快速开始

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

或运行 `backend\start.ps1` 一键启动。

打开 **http://127.0.0.1:8002**

> 若 8001 出现 `{"detail":"Not Found"}` 或 PWA/追问报错，说明端口上有旧进程残留，请改用 **8002** 或运行 `backend\start.ps1`。

## 架构

多 Agent 串行流水线：Perception → Classifier → Biomechanics → Diagnostician → Coach → Critic

详见 `docs/forehand-metrics.md` 与 `backend/README.md`。
