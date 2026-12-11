# Mihomo Personal Rules

面向 Windows、Linux、Android 的 Mihomo 分流项目，独立于 iPhone Shadowrocket 维护。订阅与规则独立更新。

历史转换基线（Linux 配置）： [c440fe1](https://github.com/shuangping080-cmd/Shadowrocket_Personal_Rule/commit/c440fe1878890e50edeb52b3d4e1623deba3a686)

## Windows · Clash Verge Rev

1. 正常导入并启用机场订阅。
2. 打开全局扩展脚本（或当前订阅的扩展脚本），复制 [verge-script.js](dist/verge-script.js) 全部内容并保存。
3. 查看代理页面：全部节点、地区自动测速、金融稳定组。
4. 首次升级到 Windows v1.2 时替换一次 JS；之后订阅照常更新，已有远程规则集每 24 小时自动刷新。仅策略组、测速参数、规则集引用或优先级变化时需要重新导入 JS。

脚本保留当前订阅的 proxies、proxy-providers 和 DNS/TUN 设置，替换策略组与分流规则；远程规则集由内核每日更新。不会自动读取其他未启用的订阅；多机场使用包含多个 proxy-providers 的主配置。原订阅若有依赖旧策略组的 dialer-proxy 等特殊设置，需要自行适配。

Windows 专项：删除 Apple 策略组与规则集，新增开发服务；AI 美国优先、Spotify 多地区可选、WebRTC 默认代理。地区测速 600 秒、50 ms 容差、5000 ms 超时、lazy，空自动组 REJECT。DNS/TUN 保留订阅设置。已有稳定组选项需手动确认；已有 WebRTC 选择可能被客户端缓存。

Windows 配置源：`profiles/windows.json`，独立于 Linux 配置生成。业务规则维护在 `rule-providers/windows/`，所有远程规则集 interval=86400。局域网、WebRTC、GEOIP、MATCH 保留在 JS；Telegram IP 单独使用 ipcidr 规则集并保留 no-resolve。首次加载需能访问 GitHub Raw；更新失败时应检查客户端规则集状态，不保证首次离线可用。

## Linux / 原生 Mihomo

安装 Python 3.10+ 和 PyYAML（建议虚拟环境），克隆仓库。将 [订阅模板](templates/subscriptions.yaml) 复制到仓库外的私有目录并填写订阅 URL。

```bash
python -m pip install PyYAML
python scripts/merge_config.py --subscriptions ~/.config/mihomo/subscriptions.yaml --out ~/.config/mihomo/config.yaml
cp -r rule-providers ~/.config/mihomo/
mihomo -t -d ~/.config/mihomo
```

更新规则：git pull 后重新运行合并与复制命令，检查通过后重载内核。订阅由 provider 独立定时刷新，私有订阅文件不受覆盖。配置目录应限制访问权限；不要提交真实订阅地址。也可直接使用根目录 config.yaml 并自行配置节点。

首次使用需手动选择香港、新加坡、美国稳定组，默认 REJECT。TUN、DNS 根据运行环境调整。

## Linux 配置分流速览


| 服务 | 默认出口 |
| --- | --- |
| 🏠 国内服务 | DIRECT |
| 🤖 ChatGPT / Claude / Gemini | 🇺🇸 美国 |
| 💬 Telegram / WhatsApp / Discord | 🇭🇰 香港 |
| 🏦 ZA Bank / HSBC | DIRECT |
| 💰 PayPal CN | DIRECT |
| 🛍️ Amazon / eBay / Nike / Gymshark | DIRECT · 可手动选择地区 |
| 💳 Wise / Binance / TradingView | 🇸🇬 新加坡 · 稳定 |
| 🎵 Spotify | DIRECT |
| 🧠 Apple Intelligence / Siri AI | 🇺🇸 美国 |
| 🍏 Apple 普通服务 | DIRECT |
| 🍎 Apple 推送 | 节点选择 |
| 🎬 YouTube / Netflix / X 等 | 节点选择 |
| 🛡️ WebRTC 隐私 | REJECT（指定 STUN UDP 端口） |

## 维护规则

Windows：已有模块新增域名/IP 时直接编辑对应 `rule-providers/windows/*.yaml`，无需重新生成 JS。修改配置结构时编辑 `profiles/windows.json` 并运行 `python scripts/build_verge.py`。Linux：现有 `config.yaml` 独立维护，历史转换脚本暂保留，不用于 Windows 构建。Android 尚未实测。

提交生成后的 config.yaml、rule-providers/ 和 dist/verge-script.js。Apple USER-AGENT 规则因内核不支持而省略；地区识别使用 RE2。
