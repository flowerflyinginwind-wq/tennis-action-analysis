# iPhone 独立版使用指南

在 **iPhone 上直接分析正手**，无需电脑、无需 Python 后端。视频与骨架数据均在手机浏览器内处理。

## 两种打开方式

### 长期独立使用（不用开电脑）— GitHub Pages

1. 打开仓库 **Settings → Pages**
2. **Source** 选 **Deploy from a branch**（不是 GitHub Actions）
3. **Branch** 选 **`gh-pages`**，目录选 **`/ (root)`**，保存
4. 打开 **Actions**，等 **Deploy iPhone Pages** 变绿 ✓（失败就点 Re-run）
5. iPhone Safari 打开：  
   **https://flowerflyinginwind-wq.github.io/tennis-action-analysis/**
6. 分享 → **添加到主屏幕**（首次需联网下载模型）

### 方式 A：电脑开服务（开发 / 局域网）

1. 电脑上运行 `backend\start.ps1`
2. iPhone Safari 打开：`http://<电脑IP>:8002/iphone`
3. 分享 → **添加到主屏幕**

> 注意：电脑关机后，若主屏幕保存的是局域网地址，将无法再打开。日常独立使用请用方式 B。

### 方式 B：GitHub Pages（推荐，真正不用电脑）

将前端部署到 GitHub Pages 后，iPhone 随时通过 HTTPS 访问：

```
https://flowerflyinginwind-wq.github.io/tennis-action-analysis/iphone.html
```

（仓库启用 Pages 后，把上述 URL 中的路径换成你的实际 Pages 地址。）

首次打开需联网下载 MediaPipe 模型；之后可离线从主屏幕启动。

## 安装到主屏幕

1. 用 **Safari** 打开（Chrome 在 iOS 上无法完整安装 PWA）
2. 点击底部分享按钮
3. 选择 **添加到主屏幕**
4. 从桌面图标启动，体验接近原生 App

## 功能范围（当前 MVP）

| 功能 | 支持 |
|------|------|
| 正手分析 | ✅ |
| 反手 / 发球 | ❌（请用完整版 `/` + 电脑后端） |
| 多动作分片 | ❌ |
| 本机历史记录 | ✅（localStorage） |
| 导出长图 | ❌（后续可加） |

## 拍摄要求

与完整版相同：**正侧方 90°**，5–10 秒，全身入镜，光线充足。

## 性能说明

- 分析耗时约 **30 秒～2 分钟**（视 iPhone 型号与视频长度而定）
- 首次加载会下载 WASM + 模型（约 6 MB）
- 若 GPU 模式失败会自动切换 CPU

## 隐私

视频**不会上传**到任何服务器（GitHub Pages 静态托管时亦无后端）。历史记录仅存在本机 Safari 存储中。

## 故障排除

| 现象 | 处理 |
|------|------|
| 引擎加载失败 | 联网后刷新；检查是否用 Safari |
| 人体检测不足 | 全身入镜、换侧拍角度、缩短视频 |
| 分析很慢 | 正常现象，请勿锁屏，保持页面在前台 |
| 想分析反手/发球 | 使用完整版 + 电脑 `start.ps1` |

## 技术说明

- [MediaPipe Tasks Vision](https://developers.google.com/mediapipe) Pose Landmarker（浏览器 WASM）
- 指标与规则与后端 Python 版正手逻辑对齐（简化版）
- 源码：`frontend/js/iphone/`
