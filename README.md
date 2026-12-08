# 介绍

本项目是我的两个知乎账号（[@Thoughts Memo](https://www.zhihu.com/people/L.M.Sherlock) 和 [@Jarrett Ye](https://www.zhihu.com/people/JarrettYe)）的文章和回答的存档。

译文索引：[译文摘要与关键词](https://l-m-sherlock.github.io/tm-index/)。

# 更新备份

在仓库根目录依次运行 `uv run python get_list.py`、`uv run python csv2path.py`、`uv run python download.py` 和 `uv run python radar.py`。下载依赖本地 `.env` 中配置的归档 API。

`radar.py` 检查屏蔽状态后，会从全部已归档回答中按问题 ID 去重，检查知乎是否暂不支持新增和更新回答。确认受限和解除限制的结果写入 `question_locks.json`，无法判定时沿用旧记录。默认用 `COOKIE_B` 检查，可用 `--lock-cookie-key COOKIE_A` 切换账号。

将本次新增或更新的备份、路径清单和状态文件（包括有变化的 `question_locks.json`）一同提交并推送到 `main`。GitHub Actions 会生成并发布带有最新标记的网站。

# 致谢

本项目参考了 [fxzhihu](https://github.com/frostming/fxzhihu) 的数据抓取思路和页面渲染模板，非常感谢开发者的辛勤付出。

# 协议

除非文件中另有说明，本项目中由项目维护者享有权利的内容以 [CC0 1.0 Universal](LICENSE) 方式贡献给公共领域。

本仓库中的第三方内容、商标、图片及依赖不因此受 CC0 约束，其权利仍归原权利人所有。
