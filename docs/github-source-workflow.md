# GitHub 源码与启动器工作流

GitHub 只保存源码和可复现构建所需的文件。`build/`、地图测试输出、崩溃转储和本地依赖缓存不上传；这些内容已经由 `.gitignore` 排除。

## 第一次上传

在 VS Code 终端打开项目根目录，人工检查改动后执行：

```powershell
git status
git add .
git diff --cached --stat
git commit -m "Initial mod source"
git push -u origin main
```

以后每次上传前先检查差异：

```powershell
git status
git diff
git add <你确认要上传的文件>
git diff --cached
git commit -m "Describe the change"
git push
```

不要使用 `git add build`。如果 GitHub 报告单个文件超过 100MB，再单独评估 Git LFS；目前核心模组文件不需要 LFS。

## 同步启动器

源码修改完成后，在 VS Code 的任务面板运行“同步模组到 HOI4 启动器”，或执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\sync_launcher.ps1
```

脚本默认生成指向当前源码目录的绝对路径 descriptor。这样修改 `D:\Africa colonize` 后，重启游戏即可读取最新文件，不需要再复制一份运行包：

```text
Documents/Paradox Interactive/Hearts of Iron IV/mod/Africa colonize.mod
```

如果需要安装便携运行包，使用 `tools/runtime_package.py --sync-userdir`；它会复制精简运行目录，并使用相对路径 descriptor。同步脚本不会自动提交、推送 GitHub，也不会删除启动器中的其他模组。
