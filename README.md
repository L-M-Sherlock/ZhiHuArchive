# 介绍

本项目是我的两个知乎账号（[@Thoughts Memo](https://www.zhihu.com/people/L.M.Sherlock) 和 [@Jarrett Ye](https://www.zhihu.com/people/JarrettYe)）的文章和回答的存档。

译文索引：[译文摘要与关键词](https://l-m-sherlock.github.io/tm-index/)。

# 更新备份

在仓库根目录依次运行 `uv run python get_list.py`、`uv run python csv2path.py`、`uv run python download.py` 和 `uv run python radar.py`。下载依赖本地 `.env` 中配置的归档 API。

`radar.py` 检查屏蔽状态后，会从全部已归档回答中按问题 ID 去重，检查知乎是否暂不支持新增和更新回答。确认受限和解除限制的结果写入 `question_locks.json`，无法判定时沿用旧记录。默认用 `COOKIE_B` 检查，可用 `--lock-cookie-key COOKIE_A` 切换账号。

将本次新增或更新的备份、路径清单和状态文件（包括有变化的 `question_locks.json`）一同提交并推送到 `main`。GitHub Actions 会生成并发布带有最新标记的网站。

# 站内搜索

首页支持搜索标题、摘录和正文，回答还会匹配问题描述。连续文字按原文匹配，空格分隔的关键词必须同时出现。用英文双引号可以搜索含空格的完整短语，如 `"spaced repetition"`。

`summary.py` 生成首页和 `html/search/` 下的索引分片。浏览器按查询加载分片，再按需读取匹配页面的文本。旧版的 `search-index.json` 保留供兼容使用。部署时应同时更新首页和分片，以免文档位置不一致。

本地依次运行 `uv run python render.py` 和 `uv run python summary.py` 后，可用 `uv run python -m http.server 8764 --bind 127.0.0.1 --directory html` 预览。有 Chrome 的环境可运行 `uv run --with playwright python -m unittest discover -s tests` 验证搜索、下载量和阅读交互。

# 致谢

本项目参考了 [fxzhihu](https://github.com/frostming/fxzhihu) 的数据抓取思路和页面渲染模板，非常感谢开发者的辛勤付出。

# 协议

除非文件中另有说明，本项目中由项目维护者享有权利的内容以 [CC0 1.0 Universal](LICENSE) 方式贡献给公共领域。

本仓库中的第三方内容、商标、图片及依赖不因此受 CC0 约束，其权利仍归原权利人所有。
