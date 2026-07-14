# 离线使用指南

本项目的**核心分析**（骨架提取、指标、诊断、本地教练建议）可在无互联网环境下运行，但需要在本地或局域网内运行 Python 后端服务。

## 架构说明

```
手机/电脑浏览器  →  本机 FastAPI (8002)  →  MediaPipe + 规则引擎
```

- 浏览器**不**在本地跑 AI 模型，只负责上传视频与展示报告。
- 手机单独断网、不连电脑：**当前不支持**（需未来 MediaPipe.js 方案）。

## 一次性准备（需联网）

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python scripts\download_models.py
```

或直接运行 `start.ps1`，首次启动会自动尝试下载模型（约 6 MB）。

模型保存路径：`backend/models/pose_landmarker_lite.task`（已加入 `.gitignore`）。

## 日常离线使用

1. **断网也可以**，在电脑上执行：

   ```powershell
   cd backend
   .\start.ps1
   ```

2. 本机浏览器打开：http://127.0.0.1:8002  
   页面顶部应显示 **「离线模式（无需互联网）」** 或 **「已连接本机服务」**。

3. **手机同 WiFi**（无需公网）：  
   `http://<电脑局域网IP>:8002`

## 无需 OpenAI

不配置 `OPENAI_API_KEY` 时：

| 功能 | 离线 |
|------|------|
| 视频分析、指标、诊断 | ✅ 本地规则 |
| 教练报告、推荐练习 | ✅ 本地模板 |
| 追问聊天 | ✅ 本地关键词回复 |
| OpenAI 润色 | ❌ 跳过 |

可选配置见 `backend/.env.example`。

## 已本地化的前端资源

- `html2canvas`：已放入 `frontend/vendor/`，导出长图不依赖 CDN。
- **Service Worker**：缓存页面与静态脚本，弱网/断网时可打开界面（分析仍须连本机服务）。

## 检查离线状态

```http
GET /api/offline/status
```

返回示例：

```json
{
  "pose_model_ready": true,
  "openai_configured": false,
  "offline_capable": true,
  "internet_required_for": [],
  "notes": ["骨架模型已就绪，核心分析无需互联网。", "..."]
}
```

## 常见问题

**Q: 断网后分析失败？**  
确认 `backend/models/pose_landmarker_lite.task` 存在，且 `start.ps1` 正在运行。

**Q: 手机打不开页面？**  
手机与电脑须在同一 WiFi；Windows 防火墙需允许 8002 端口入站。

**Q: 能否装到手机上当独立 App 离线用？**  
当前 PWA 仅缓存界面；完整离线需后续「浏览器端 MediaPipe」版本。
