# 启动修复与精简运行包

## 最终根因：地图纹理缓冲区越界

2026-09-22 崩溃转储定位到 HOI4 1.19.3 `hoi4.exe + 0x125ffb1`，生成地图纹理时向暂存缓冲区之外写入。旧图 5632×2816×4 = 63,438,848 字节，超过该路径约 50 MiB 的缓冲区。给南极临时添加所有者的对照测试仍在同一地址崩溃，排除了无主地区猜测。

兼容版采用 5632×2304：51,904,512 字节，小于 52,428,800 字节。原世界 5632×2048 的像素和省份编号完整保留，仅将南极扩展带从 768 行收紧为 256 行。南极仍为 8 个地区、16 个战略区域，重新生成 219 个陆海省份，总省份 13633。旧 2816 高地图不再作为可运行版本。

已实际观察兼容版进入主菜单和 1936 国家选择界面，进程正常退出码 0。另修正港口 naval_base_spawn 定位：坐标在沿海陆地上，最后一列关联邻接海域，避免 no port building 警告。

## 本次修复

- 南极决议和效果中的 `has_political_power >=` 改为计划指定的 `> 199`、`> 299`、`> 49`。
- 地图生成器只读取地区/战略区域自身的 ID，忽略注释和嵌套省份 ID。原错误地区编号 11565–11572 修正为 1082–1089，消除中间一万多个缺失地区。
- 保存索引 BMP 时保留原版调色板计数字段，避免 rivers.bmp 调色板错误。
- 检查地图左右环绕处的四省交点；接缝处允许原版海域向南延伸一个像素，原版已有像素不变。
- 地图为 5632×2304，8 个南极地区、219 个新增省份；需要新开局，不能使用旧地图版本的存档。

## 手动安装

最终运行包在 `D:\Africa colonize\build\runtime`。
将其中的 `Africa colonize` 文件夹和 `africa_colonize.mod` 一起放进 HOI4 用户目录的 `mod` 文件夹。
`.mod` 使用 `path="mod/Africa colonize"`，不会指回 D 盘开发源目录。
启动器里只启用这一份「殖民地拓展」。旧 `Africa colonize.mod` 仍指向 D 盘时，应先停用旧条目，以免误加载或重复加载。
开发源目录保留备用；不要把整个开发目录、build、tools 或 Python 依赖一起拖进运行文件夹。
旧副本不自动覆盖或删除。使用干净文件夹安装，避免把旧编号地区文件合并进新包。

## 工具

在源目录运行，Python 需要 3.11+；地图构建/测试另需 Pillow、NumPy、SciPy：

```powershell
python -B tools/runtime_package.py
python -B tools/runtime_package.py --sync-userdir "$env:USERPROFILE/Documents/Paradox Interactive/Hearts of Iron IV"
python -B tools/runtime_package.py --inspect-userdir "$env:USERPROFILE/Documents/Paradox Interactive/Hearts of Iron IV"
python -B tools/build_antarctica_map.py --game-dir "D:/SteamLibrary/steamapps/common/Hearts of Iron IV"
python -B -m unittest discover -s tests -v
python -B tools/validate_hoi4.py --game-dir "D:/SteamLibrary/steamapps/common/Hearts of Iron IV" --userdir "D:/Africa colonize/build/hoi4-validation-new" --seconds 180
```

打包器仅复制 common、events、history、localisation、map 和 descriptor.mod；manifest 和便携 .mod 在运行文件夹外。内容未变时不复制地图大文件。输出目录有未知/过期文件时拒绝覆盖，需选择新的输出目录。

地图缓存保存在 `docs/antarctica/build-cache.json`，记录原版输入、生成器和海岸线哈希，以及产物哈希。脚本修改不会触发地图重建，输入变化或产物缺失/损坏会重建。`--force` 强制重建，`--output` 可以输出到独立验证目录。

验证器仅启用运行包，保存每轮日志和 report.json。HOI4 1.19.3 忽略本机测试过的 userdir 命令行形式，因此验证期间临时修改游戏 launcher-settings.json 的 gameDataPath，并在 finally 中逐字节还原；原始文件也保存在该轮报告目录。验证时应关闭游戏和启动器；异常断电/进程被强杀后可用该备份还原。
旧崩溃报告器可能占用日志文件；遇到文件占用时改用新的独立测试目录。不会清理普通用户目录的缓存或存档。

## 验收界限

日志出现 `Loaded 13633 provinces` 只代表省份加载阶段完成，不等于进入主菜单或成功开局。验证器分别记录地图时间、解析证据、错误和退出状态，未观察的主菜单/脚本完整结束状态明确标为 not_verified；界面观察结果另记于本说明。
其他 DLC 的重复音频、模型和成就警告单独保留；不能把它们一概归因于 Workshop 模组。
复制耗时与启动耗时分别记录。精简包减少复制字节数和小文件数量，不能据此承诺游戏启动按同样比例加速。移动路径是否影响缓存应由实测决定，不自动清缓存。
