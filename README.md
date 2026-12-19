# 述影新 UI 2

第二代创作界面和本地处理原型。包含浏览器工作区、Node.js 服务、字幕识别与 Python 处理模块，方便独立试验新功能。

**分类**　界面实验　·　公开源码　·　主分支 `main`

## 获取代码

在准备存放项目的目录打开 PowerShell。已安装 Git 就能克隆。只想读源码，可在仓库首页点 Code → Download ZIP。

```powershell
git clone https://github.com/yihaizhigui-eng/shuying-ui-lab.git
cd shuying-ui-lab
```


## 从哪里开始

这是述影的第二代界面实验项目。可以在浏览器里修改栏目、操作流程和样式，也可以继续开发本机任务、素材库、数据反馈和视频识别。它与桌面版分别维护，两个仓库不需要合并。界面共 15 个栏目，初次打开从「寻找对标」开始。

### 启动界面

安装 Node.js 20 或更高版本，在仓库根目录执行以下命令。

```powershell
npm ci
npm start
```

浏览器访问 http://127.0.0.1:5188 。如果端口已占用，在 PowerShell 执行 `$env:PORT="5190"` 再运行 `npm start`。修改 `app.js`、`index.html` 或 `styles.css` 后刷新浏览器。修改 `server.js` 后按 Ctrl+C 停止并重新启动进程。

### 换成自己的模型服务

打开「设置」，填写兼容 OpenAI 的基础地址、真实模型标识和该服务的令牌。基础地址示例为 `https://example.invalid/v1`，请替换成你在用的服务地址，不要拼上 `/models` 或 `/chat/completions`。远程服务使用 HTTPS，本机开发可用 HTTP 回环地址。

先点「测试连接」，再点「保存设置」。测试只请求模型列表，不能证明该模型支持图像或视频。令牌保留在服务进程内，重启进程或更换地址后需要重填。调用模型时，相应输入会发送给你选定的服务，费用由服务商决定。

### 启用本地媒体处理

仅修改页面和 Node 路由可跳过本节。建议使用 Python 3.11。请安装 FFmpeg 和 ffprobe 并加入 PATH，在项目根目录执行以下命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

服务优先识别 `SHUYING_PYTHON` 指定的 Python 程序，再找仓库内的虚拟环境。可用 `SHUYING_FFMPEG_PATH` 指向 FFmpeg。中文路径遇到硬链接错误时，将 `SHUYING_MEDIA_CACHE_DIR` 设为与视频同盘、可写的纯英文目录。

- 语音识别需再安装 `faster-whisper`，用 `SHUYING_FAST_ASR_MODEL` 指向已准备好的模型目录。FunASR、OCR 和 GPU 推理依各自的运行器单独安装。字幕 OCR 通过 `SHUYING_SUBOCR_DIR` 指定本机运行目录。
- 当前仓库提供界面、任务管理和媒体处理代码。部分栏目用于交互预览，独立配音服务、第三方模型、显卡运行库和个人素材没有随源码发布。页面能打开不代表这些引擎已经安装。
- 本机任务和上传的视频位于 `work/`，部分界面状态存放在浏览器中。旧账户和远程会员服务不参与启动。避免将这个开发服务暴露到公网。

## 继续修改与验证

| 目标 | 入口 | 改完怎样检查 |
| --- | --- | --- |
| 导航、表单、展示 | `app.js`、`styles.css` | 刷新页面，切换栏目并修改表单 |
| 本机路由、任务状态 | `server.js` | 重启后检查 `/api/bootstrap` 和任务列表 |
| 视频入库与模型调用 | `shuying_app/services/video_recognition_bridge.py` | 用自己的小样本在本机启动识别，查看任务状态 |
| 断句、字幕、语音 | `dialogue_proof_runner.py`、`subocr_runner.py`、`faster_whisper_runner.py` | 安装对应引擎后逐个运行，检查生成内容 |

运行 `npm run check` 和 `npm test`。测试会临时开启两个回环端口，使用模拟模型验证设置和令牌隔离，不消耗付费额度。Python 的单元测试按上面的命令单独运行。

## 怎么继续开发

可以先在 GitHub 上点 **Fork** 建立自己的副本，再将下方拉取命令中的账号换成你的账号。向原项目提交修改时，从自己的分支发起 Pull Request。

```powershell
git switch main
git pull --ff-only
git switch -c dev/my-change
```

改完后运行上面的测试，确认实际修改，再提交本次需要的文件。下面用修改说明书举例，改代码时把文件名换成对应的源码路径。

```powershell
git status --short
git add -- README.md
git diff --cached
git commit -m "补充中文开发步骤"
git push -u origin HEAD
```

`git pull --ff-only` 只会在能直接前进时更新。遇到本地修改或分支分叉先保留自己的工作，避免覆盖。从 ZIP 下载的文件没有 Git 历史，长期开发建议一开始使用 git clone。

[六项目入口与批量拉取](https://github.com/yihaizhigui-eng/shuying-desktop/tree/main/tools/workspace) · [参与开发](CONTRIBUTING.md) · [更新说明](更新说明.md) · [安全说明](SECURITY.md)

## 使用许可

本项目自有代码按 [MIT 许可证](LICENSE) 开放。Lucide 图标按 [原许可](vendor/LICENSE) 分发。独立安装的第三方媒体工具和模型按各自许可使用。
