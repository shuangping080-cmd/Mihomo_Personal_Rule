# Mihomo Personal Rules

由 [Shadowrocket_Personal_Rule](https://github.com/shuangping080-cmd/Shadowrocket_Personal_Rule)（v1.2.1）转换而来，保留原项目的模块化分流结构、规则顺序和默认出口，适配 Mihomo（Clash Meta）内核。

上游同步基线：[c440fe1](https://github.com/shuangping080-cmd/Shadowrocket_Personal_Rule/commit/c440fe1878890e50edeb52b3d4e1623deba3a686)（2026-12-11，北京时间）。

## 使用说明

1. **整个文件夹放到 Mihomo 客户端的配置目录下。** `config.yaml` 和 `rule-providers/` 必须在一起，rule-provider 的相对路径是按 Mihomo 的 home 目录解析的，只拷走 `config.yaml` 一个文件会报错。
2. **填节点。** 本项目不提供代理节点。在 `config.yaml` 的 `proxies:` 里加自己的节点，或取消注释 `proxy-providers:` 填订阅链接。
3. **手动选稳定节点。** 首次导入后，去策略组里点开 `🇭🇰 香港 · 稳定`、`🇸🇬 新加坡 · 稳定`、`🇺🇸 美国 · 稳定` 各选一个节点。这三个组默认是 REJECT，不选的话走它们的流量会被拒绝，特别是 `💳 国际金融` 默认走 `🇸🇬 新加坡 · 稳定`。
4. **首次启动会自动下载 GeoIP 数据库**，需要联网，下载一次后缓存使用。
5. **TUN 默认开启。** 不支持 TUN 的客户端可以把 `config.yaml` 里的 `tun:` 整段注释掉，改用系统代理。

## 分流速览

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

## 更新方法

改 Shadowrocket 仓库里的 `config/`、`modules/`、`sources/` 后，重新跑生成脚本：

```bash
python3 scripts/build_mihomo.py --repo /path/to/Shadowrocket_Personal_Rule
```

脚本会重新下载锁定的远程规则版本、校验 SHA-256、转换并重写 `config.yaml` 和 `rule-providers/`。

## 注意

- Apple 补充规则里的 23 条 `USER-AGENT` 规则去掉了，Mihomo 没有这种规则类型。
- 地区识别比原来宽松一点：节点名同时带两个地区词（比如“香港-美国中转”）会同时进两个地区组，选的时候留意一下。
