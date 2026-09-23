# 启动修复与检查包（2026-09-23）

当前地图为 5632×2304：完整保留原版 2048 行，追加 256 行南极，200 个新增省份、8 个州、16 个战略区域。必须新开局，不兼容旧地图存档。

## 已确认缺陷及修复

- 旧 2048 裁切方案覆盖原版底部 192 行，使 527 个省份完全失去像素；现保留全部原版像素。
- 2240 地图在省界绘制函数只分配 22×8=176 个网格单元，却访问第 188 个，发生访问冲突。转储对应 pdxmapborders.cpp，RVA 0x1b22629。改为 256 像素整数倍的 2304 高度后进入主菜单；5632×2304×4=51,904,512 字节，低于旧大图路径约 50 MiB 的缓冲限制。
- 原版对象坐标按画布总高度增加 256；新增港口关联真实邻接陆海像素。
- 删除横跨全图的单海省接缝，仅调整新增像素解决四省交点；修复 Marie Byrd Land Sea 孤立海省归属。
- 经济按钮采用正确点击处理器，关闭按钮补齐 GFX_closebutton，两个按钮指定字体。修复前开局转储 RVA 0x22d00a6 的控件对象指向 afc_economy_close。
- 移除 ANT 九个无效规则；新增南极大陆男女随机科学家肖像池，并将 portraits 纳入运行包。
- buildings.txt 不再以空记录结尾，末尾 invalid arguments count 报错消失。
- 验证器区分正常退出、崩溃、超时和中断，保留多行错误；未观察的菜单状态不会自动标记通过。

## 当前验证结果

源目录 115 项测试通过，覆盖完整原版像素、坐标、海区连通、256 像素网格、按钮绑定与必要渲染字段、肖像池打包和验证器假成功回归。

最新实机报告：build/audit-20260923/engine-2304-gui/runs/20260923-164625-565901/report.json。加载 13614 省份，1936 单人开局完成 End RestoreDeviceObjects，运行 146.49 秒后正常退出（exit 0）。所筛选的 Mod 错误为空；完整日志仍保留音频、模型、成就和南极零人口等提示，不能称日志完全无错误。

**尚未完成全量验收。** 用户推进一天和面板开关的反馈待确认；存读档、完整玩法、AI 与 1939/1941/1945 长期回归仍待执行。测试通过或正常退出不能代替这些验证。

## 检查包与复核

检查包为 build/runtime-audited/Africa colonize，配套 build/runtime-audited/africa_colonize.mod，哈希清单为 build/runtime-audited/runtime-manifest.json。旧 build/runtime 不是本轮修复包。

手动安装时将 Mod 文件夹与 .mod 放入游戏用户目录的 mod 文件夹，只启用此 Mod；不要合并旧地图文件，不要复制 tools/build 或依赖目录。源目录已整合本轮修复，指向源目录的启动器条目也需要重新启动才能加载变更。

启动器 gameDataPath 曾指向旧测试目录 build/hoi4-validation-no-character。验证器退出时逐字节恢复启动前设置，不替用户修改永久用户目录；请核对实际日志和启用包。

复核：`python -B -m unittest discover -s tests -q`。打包：`python -B tools/runtime_package.py --output build/runtime-audited`。地图工具需要 Pillow、NumPy、SciPy；地图缓存追踪生成器、原版输入与输出哈希。

整合前备份在 build/audit-20260923/before-source-integration，整合清单见 build/audit-20260923/source-integration.json。重新生成的运行资源与刚才实测包逐文件一致。完整计划与阶段记录见 build/audit-20260923/FULL-AUDIT-PLAN.md 和 CURRENT-STATUS.md。


## 2026-09-23 经济界面改版（待用户实机验收）

- 地区 GDP 决议及地图决议入口已移除；旧文件仅保留隐藏空分类以兼容打包。
- 新增 selected_state_context / selected_state_view 地区经济卡片，附在原生地区窗口右侧（x=456、y=180，330×230），避免覆盖工厂槽和占领管理。选中地区后直接显示本地 GDP、可获得 GDP、人口、有效工厂、生产率和可获得比例；不使用决议 FROM。
- 总览改为 500×330 深色半透明面板，背景实际像素与容器一致，关闭按钮留在框内，新增红色“经济会影响一个国家的生产”。点击打开/关闭，hidden_effect 隐藏内部效果说明。
- 完整单元测试 118 项通过（6.785 秒）。运行包 119 个文件；启动器 afc.mod 指向 build/runtime-audited/Africa colonize，matches_runtime=true、different_files=[]。
- 尚未启动或控制游戏。测试不能证明引擎中的地区作用域、布局和本地化最终表现；用户手动重启后需点选两个不同地区、关闭地区窗口，并打开/关闭右上角经济总览，再检查新日志。排行榜仍为固定十国显示，并非按名次动态排序的全球全量列表。
