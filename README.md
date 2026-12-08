# 字符画工作流

把图片转换成字符画，支持人脸检测定位、微信手机模式排版与一键脚本。

## 仓库内容

| 文件 | 说明 |
|---|---|
| `char_image.py` | 图片 → 字符画核心逻辑（灰度映射、字符集、对比度） |
| `convert.py` | 命令行转换入口 |
| `phone_mode.py` | 微信手机模式排版（按聊天宽度换行） |
| `一键转换.bat` / `.ps1` | 一键转换 |
| `一键手机微信.bat` / `.ps1` | 手机微信模式输出 |
| `校准微信宽度.bat` / `.ps1` | 校准聊天窗口宽度 |
| `生成字符画图片.bat` / `.ps1` | 生成字符画图片 |
| `使用说明.txt` | 使用说明 |
| `package.json` / `package-lock.json` | Node 依赖（asciiloom、sharp） |

## 依赖

- Python 3.10+：`pip install -r requirements.txt`
- Node.js 18+：`npm install`（生成 `node_modules`，已忽略）
- 人脸检测模型 `face_landmarker.task` 未随仓库分发（体积大且有独立许可证），
  请从 MediaPipe 官方下载后放到仓库根目录：
  <https://developers.google.com/mediapipe/solutions/vision/face_landmarker>

## 使用

```bash
python convert.py input.jpg -o out.txt
一键转换.bat            # Windows 一键转换
一键手机微信.bat        # 输出适配手机微信的字符画
```

## 许可证

MIT，见 [LICENSE](LICENSE)。
