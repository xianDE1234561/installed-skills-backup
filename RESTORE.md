# 恢复说明

1. 校验 ZIP 的 SHA-256 与同目录 SHA256SUMS.txt 一致。解压到临时目录，按 manifest.json 核对文件。
2. 备份现有安装后，按需复制 codex-skills 和 agents-skills 下的技能到用户目录的 .codex/skills 和 .agents/skills。保留 .system 的目录层级。
3. 原有目录联接已展开为普通文件。需要继续使用 Magpie 时，参考 skill-index.json 的 links 字段，将对应内容恢复到 Magpie 技能库后再建立联接。
4. 插件技能以源码形式存档。通过应用安装插件并重新连接账户。Verilog 生成器可运行 python scripts/setup_environment.py --check 检查环境。

归档包含技能说明、脚本和参考资料。PPT Master 仅备份技能源码，恢复模板、图标和音效时需从原安装包补齐 templates 目录。运行时、虚拟环境、依赖安装目录、缓存、账户设置及凭据均已排除。文档作者信息已清除，个人路径使用占位符。
