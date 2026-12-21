# firmme Scoop bucket

Windows x64 packages built from the original GitHub Release ZIPs. Each manifest pins its archive SHA-256.

## Install

With Scoop and Git available:

~~~powershell
scoop bucket add firmme https://github.com/firmme/scoop-bucket
scoop install firmme/gimage firmme/g-terminal
~~~

Run `gimage` or `g-terminal` from PowerShell. To update, run `scoop update` followed by `scoop update gimage g-terminal`. Prefer Scoop for updates to Scoop-managed copies.

| Package | Project |
| --- | --- |
| `gimage` | [GImage](https://github.com/firmme/GImage) |
| g-terminal | [G-Terminal](https://github.com/firmme/G-Terminal) |
| epo-berth | [Repo Berth](https://github.com/firmme/repo-berth) |

When publishing a new version, update the manifest version, release URL, extracted folder, and SHA-256 together; test installation before pushing the change.

Scoop adds both launchers to **Start > Scoop Apps**. It does not create desktop shortcuts.

### Repo Berth (Windows x64)

The bucket references the original v0.2.20 archive with its published checksum. WinGet's dynamic installation check is [still under investigation](https://github.com/microsoft/winget-pkgs/pull/502167); this is not a WinGet approval. Keep Windows security protections enabled and do not bypass warnings. Repo Berth requires Git and the Microsoft Edge WebView2 Runtime.

~~~powershell
scoop install firmme/repo-berth
~~~

The Start menu shortcut is **Repo Berth**. The command is `repo-berth`.

### GDesk (Windows x64)

~~~powershell
scoop install firmme/gdesk
~~~

Scoop installs the app without installing a Windows service. To accept incoming connections, install or update the service in GDesk Diagnostics.
