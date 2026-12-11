# Mihomo Personal Rules

轻量、模块化的 Mihomo 分流配置。订阅自行提供，规则自动更新。

| 平台 | 配置 | 适用场景 |
| --- | --- | --- |
| Windows v1.3 | [verge-script.js](dist/verge-script.js) | Clash Verge Rev 日常使用 |
| Linux v1.0 | [linux.yaml](dist/linux.yaml) | 中国大陆服务器、多机场 |

## Windows · Clash Verge Rev

1. 导入并启用机场订阅。
2. 复制 [最新版 JS](https://raw.githubusercontent.com/shuangping080-cmd/Mihomo_Personal_Rule/main/dist/verge-script.js) 内容到「全局扩展脚本」，保存并应用。
3. 在代理页面选择节点；首次使用需手动设置金融稳定组。

| 服务 | 策略组 | 默认出口 |
| --- | --- | --- |
| 国内服务 / PayPal / Windows Update | — | DIRECT |
| ChatGPT / Claude / Gemini / Codex | AI | US-AUTO |
| Telegram / WhatsApp / Instagram | SOCIAL | HK-AUTO |
| ZA Bank / HSBC | HK-FINANCE | DIRECT |
| Wise / Binance / TradingView | GLOBAL-FINANCE | SG-MANUAL |
| Spotify | SPOTIFY | DIRECT |
| 开发 / 购物 / 其他海外服务 | PROXY | GLOBAL-AUTO |

**节点选择（共 15 个基础策略组）**：GLOBAL-AUTO / GLOBAL-MANUAL 覆盖全部地区；HK / US / SG 支持自动及手动选择，JP 支持自动测速。升级后需重新选择金融稳定节点（初始 REJECT）。

订阅照常更新，规则每 24 小时刷新；仅配置结构变化时需替换 JS。保留当前订阅节点及 TUN，统一 DNS；必要的订阅依赖组按需隐藏保留。不聚合未启用订阅，首次规则下载需网络可用。

## Linux · Mihomo

| 服务 | 策略组 | 默认出口 |
| --- | --- | --- |
| 国内服务 / 国内镜像源 / 局域网 | — | DIRECT |
| 海外 AI | AI | US-AUTO |
| 其他海外服务（GitHub、Docker、Telegram、海外软件源等） | PROXY | JP-AUTO |

**节点选择（共 7 个策略组）**：AI 可选 US-AUTO / US-MANUAL，PROXY 可选 JP-AUTO / JP-MANUAL，两者均可手动切换 GLOBAL-AUTO（全部节点测速，非自动故障转移）。

**首次使用**（需要 Mihomo、Git、Python 3.10+，Ubuntu/Debian 可先安装 python3-venv）：

```bash
git clone https://github.com/shuangping080-cmd/Mihomo_Personal_Rule.git
cd Mihomo_Personal_Rule
python3 -m venv .venv
.venv/bin/pip install PyYAML
mkdir -p ~/.config/mihomo/rule-providers/linux
chmod 700 ~/.config/mihomo
cp -n templates/providers.yaml ~/.config/mihomo/providers.yaml
chmod 600 ~/.config/mihomo/providers.yaml
nano ~/.config/mihomo/providers.yaml
```

填写自己的订阅 URL。多个机场复制 provider 块，使用不同名称、路径及前缀。

```bash
cp -n rule-providers/linux/*.yaml ~/.config/mihomo/rule-providers/linux/
cp -n rule-providers/china.yaml ~/.config/mihomo/rule-providers/
.venv/bin/python scripts/merge_config.py --providers ~/.config/mihomo/providers.yaml --out ~/.config/mihomo/config.next.yaml
mihomo -t -d ~/.config/mihomo -f ~/.config/mihomo/config.next.yaml
```

校验成功后，先备份已有 config.yaml，再执行：

```bash
mv ~/.config/mihomo/config.next.yaml ~/.config/mihomo/config.yaml
mihomo -d ~/.config/mihomo
```

已有 systemd 服务时，按原方式重载或重启，不要重复启动。

默认代理地址为 `http://127.0.0.1:7890`，不接管系统 DNS 或路由。Docker 和 systemd 应用需单独设置代理。控制器仅监听本机 9090，可用兼容面板切换策略。

**更新**：订阅每 12 小时，规则每 24 小时。配置结构或订阅地址变更时，更新本地文件、重新合并、校验并重载。首次启动需订阅和 GeoIP 数据库可用；规则集经 PROXY 下载。请勿公开私有订阅或运行配置。

## 目录

```text
dist/                 Windows JS / Linux YAML
rule-providers/        Windows / Linux 规则集
profiles/              Windows 构建源
templates/             私有订阅模板
scripts/               构建与配置合并
```

Windows、Linux 独立维护，共用国内通用规则 china.yaml。Windows 结构变更后运行 `python scripts/build_verge.py`。根目录 config.yaml 是 Linux 兼容副本；旧 Apple 规则文件仅保留旧链接兼容性。Android 暂未专项适配。
