# firmme Scoop bucket

Windows x64 软件源，使用各项目正式 GitHub Release 安装包及 SHA-256 校验。

## 安装

在开始菜单打开普通 **PowerShell**（无需以管理员身份运行）。首次安装 Scoop 和 Git：

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
irm https://get.scoop.sh | iex
scoop install git
```

已安装的用户可跳过。找不到 `scoop` 命令时，关闭并重新打开 PowerShell；如果组织策略限制脚本执行，请联系管理员。

添加软件源，再选择需要的软件：

```powershell
scoop bucket add firmme https://github.com/firmme/scoop-bucket
scoop install firmme/gdesk
scoop install firmme/gimage
scoop install firmme/g-terminal
scoop install firmme/repo-berth
```

| 软件 | 项目 |
| --- | --- |
| GDesk | [下载及使用](https://github.com/firmme/gdesk-client) |
| GImage | [下载及使用](https://github.com/firmme/GImage) |
| G-Terminal | [下载及使用](https://github.com/firmme/G-Terminal) |
| Repo Berth | [下载及使用](https://github.com/firmme/repo-berth) |

已添加软件源时，直接使用安装命令即可。更新已安装软件：

```powershell
scoop update
scoop update gdesk gimage g-terminal repo-berth
```

可在开始菜单的 Scoop Apps 中找到软件。GDesk 被控端需在诊断页安装或更新服务；Repo Berth 需要 Git 和 Microsoft Edge WebView2 Runtime。如遇系统安全告警，请核对官方包和哈希，勿绕过防护。

## 发布维护

发布稳定版后更新 `bucket/*.json` 中的版本、下载地址、解压目录及 SHA-256。WinGet 工作流会在清单推送后及每天检查已收录软件，验证官方 ZIP、哈希、可执行文件路径及清单，跳过已收录版本和审核中的 PR。

首次收录需明确提交。在 Windows 上使用已登录 firmme 的 GitHub CLI：

```powershell
python scripts/sync-winget.py --submit
```

自动提交需在仓库 Actions Secrets 中设置专用 `WINGET_GITHUB_TOKEN`（GitHub classic PAT，`public_repo` 权限；不需要私有仓库权限）。未配置时工作流仅验证，不会提交 PR。微软审核通过后版本才会进入 WinGet 安装源。
