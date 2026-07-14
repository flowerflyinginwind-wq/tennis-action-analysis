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

## 离线使用

模型下载后可在**无互联网**环境下分析（须本机运行 `backend\start.ps1`）。  
详见 **[docs/OFFLINE.md](docs/OFFLINE.md)**。

要点：

- 首次运行 `start.ps1` 会自动下载 MediaPipe 模型（约 6 MB，仅需一次）
- 不配置 `OPENAI_API_KEY` 时，报告与追问均为本地规则，可完全离线
- 手机通过局域网访问电脑 IP，无需公网

## iPhone 独立版（无需电脑）

在 iPhone 上**本机分析正手**，不依赖 Python 后端：

- 开发/局域网：`http://127.0.0.1:8002/iphone` 或 `http://<电脑IP>:8002/iphone`
- 长期独立使用：部署到 **GitHub Pages** 后，Safari 打开并「添加到主屏幕」

详见 **[docs/IPHONE.md](docs/IPHONE.md)**。

## 架构

多 Agent 串行流水线：Perception → Classifier → Biomechanics → Diagnostician → Coach → Critic

详见 `docs/forehand-metrics.md` 与 `backend/README.md`。
