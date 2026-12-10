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
| `g-terminal` | [G-Terminal](https://github.com/firmme/G-Terminal) |

When publishing a new version, update the manifest version, release URL, extracted folder, and SHA-256 together; test installation before pushing the change.

Scoop adds both launchers to **Start > Scoop Apps**. It does not create desktop shortcuts.
