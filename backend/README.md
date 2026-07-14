# AI Tennis Forehand Coach

轻量级 AI 网球正手教练 MVP：上传侧拍视频，获取生物力学指标与改进建议。

## 功能

- MediaPipe 33 点骨架提取 + **关键帧骨架叠加**
- 正手阶段切分与 10 项生物力学指标
- **测量可信度评估**（识别转播/非侧拍误报）
- 规则诊断 + LLM/本地教练建议
- **追问教练**（基于本次报告提问）
- 分析阶段进度显示
- PWA（可添加到主屏幕）
- 手机响应式 Web 界面

## 快速开始

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

浏览器访问 `http://localhost:8000`。

手机同 WiFi 访问 `http://<电脑局域网IP>:8000`。

## 可选 LLM

设置环境变量启用 OpenAI 教练文案：

```bash
set OPENAI_API_KEY=sk-...
set OPENAI_MODEL=gpt-4o-mini
```

未配置时使用内置规则化建议。

## API

- `POST /api/analyze` — 上传视频（multipart: video, dominant_hand, skill_level）
- `GET /api/analyze/{job_id}` — 轮询分析结果
- `GET /api/history` — 最近分析记录

## 项目结构

见计划文档 `tennis-coach/` monorepo。
