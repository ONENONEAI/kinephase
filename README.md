# 动相 · KinePhase

**动画演出与分镜创作技能**　｜　原作者 [ONENONEAI](https://github.com/ONENONEAI)

**[下载完整技能包 kinephase.zip](https://github.com/ONENONEAI/kinephase/releases/latest/download/kinephase.zip)**　·　[版本记录](https://github.com/ONENONEAI/kinephase/releases)　·　[使用协议](KINEPHASE-TERMS.txt)

<img src="public/umbrella.svg" width="720" alt="《雨歇》分镜示意，一把朱红的纸伞跃过水面。">

雨停了，一把纸伞自己跑回失主身边。它是一路跳着去，还是认出那双鞋以后，忽然停在半空？

动相把人物的选择落在动作、镜头和声音上。给它一个念头、一段剧本或首尾帧，可以直接写出中文视频提示词，也能先试几种拍法。适用于二维与 2.5D 动画、文戏、生活喜剧、动作与特效。它交付文字，不自动下单生成视频。

## 获取动相

任何人均可直接下载。请在 Releases 中选择 **`kinephase.zip`**。GitHub 自动生成的 **Source code** 和 **Code → Download ZIP** 只包含网站与服务程序。

首次使用时，Agent 会提供包内的使用协议，等待你本人明确同意后再启用。已能核实同一用户接受了同一版协议时，无需重复确认。普通创作免费，无需解题。你的作品由你署名。

逆向研究另按协议第四、五条申请。下载和使用许可均不包含研究授权。

## 复制给 Agent

把下面这段发给能访问 GitHub 并读取文件的 Agent。

~~~text
请安装并调用动相（KinePhase）。如未安装，请从 https://github.com/ONENONEAI/kinephase/releases/latest/download/kinephase.zip 下载完整包，安全解压并保留 kinephase 目录。先读取 SKILL.md 和 LICENSE，首次使用前请给我协议全文或链接，等我本人同意后再启用。若无法下载或安装，请说明原因。启用后等我给出创作任务。
~~~

如果 Agent 无法联网，请手动下载、解压并提供整个 `kinephase` 目录。部分宿主需要重新打开会话才能识别新技能。启用后可以这样试一镜。

> 用 $kinephase 写一段 12 秒无对白二维动画，雨停后，一把纸伞自己跑回失主身边。只交中文视频提示词，不生成视频。

### 核对 1.0.2 版

[固定版本](https://github.com/ONENONEAI/kinephase/releases/download/v1.0.2/kinephase.zip) · 108 个文件 · 使用协议 1.2 · SHA-256

~~~text
049b9df50337db784594dfc299b16de1da94c5512e6a27526e3504cf2aeacd83
~~~

## 维护者本地预览

需要 Python 3.10 或更高版本，无第三方依赖。在仓库根目录运行以下命令。

~~~sh
python -B -X utf8 -m unittest -v test_portal
python -B -X utf8 portal.py
~~~

打开 <http://127.0.0.1:8792/>。默认页面直接链接到 GitHub Releases，用户无需运行此服务。测试使用临时模拟包。

## 可选的自托管测试

下列配置仅供维护者在独立环境测试表单下载，不影响 GitHub 直接下载和首次使用确认。

- 本地预览服务器仅监听回环地址。正式服务使用 HTTPS 与受维护的 WSGI 宿主，入口为 `portal:application`。仅映射应用路由，不要把整个工作目录作为静态站点。
- 原作者将完整 ZIP 放在仓库和公开目录之外。通过服务端环境变量 `KINEPHASE_PACKAGE` 指定私有文件路径，`KINEPHASE_SHA256` 指定原作者独立核对的 SHA-256 小写十六进制摘要。缺一项、包校验错误或包内协议与页面协议不一致时拒绝启用。
- 页面签发有效期 15 分钟的一次性表单凭证，和浏览器会话、当前协议摘要一起校验。页面依赖第一方 Cookie。部署使用单进程或会话粘滞，多实例可改为共享会话存储。更新包或协议后重启服务。
- 勾选后浏览器提交下载请求，服务核对同意值并直接返回文件。关闭 JavaScript 时，勾选后还需点击确认。会话过期、重启或重复下载时，请刷新页面再选择。
- 服务不要求账号。应用的可选 INFO 日志只记录协议及包的摘要，不保存个人签名。托管平台的访问日志需另行管理。表单只核对收到的请求，无法证明实际操作者的身份或阻止获取文件后的复制。

## 许可范围

[MIT 许可](LICENSE)只覆盖本仓库的下载服务程序和测试。动相技能包及其使用条件见[动相使用协议](KINEPHASE-TERMS.txt)。动相名称、插画和项目文案保留原作者署名，未随服务程序授出许可。
