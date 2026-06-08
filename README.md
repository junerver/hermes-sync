# hermes-sync

Hermes Agent 配置同步工具 — 在多台电脑之间备份和恢复 Hermes 的配置、技能、记忆等。

## 安装

```bash
# 克隆项目
git clone <repo-url>
cd hermes_migration_backup

# 使用 uv 安装
uv sync

# 验证安装
uv run hermes-sync --version
```

## 使用

### 备份

将当前机器的 Hermes 配置打包为 zip 归档：

```bash
# 基本备份（自动检测 ~/.hermes）
uv run hermes-sync backup

# 指定输出路径
uv run hermes-sync backup --output my-backup.zip

# 排除敏感文件（适合分享给他人）
uv run hermes-sync backup --exclude-env --exclude-auth

# 指定 Hermes 目录
uv run hermes-sync backup --hermes-home /path/to/.hermes
```

### 查看归档内容

```bash
uv run hermes-sync list my-backup.zip
```

输出示例：

```
                    Backups in Archive
┌──────────────┬──────────┬────────────────┬───────┬─────────┬────────────────┐
│ Hostname     │ Platform │ Created        │ Files │    Size │ Hermes Home    │
├──────────────┼──────────┼────────────────┼───────┼─────────┼────────────────┤
│ my-desktop   │ linux    │ 2026-06-08T08… │   699 │  8.0 MB │ /home/user/.…  │
└──────────────┴──────────┴────────────────┴───────┴─────────┴────────────────┘
```

### 恢复

```bash
# 预览恢复内容（不实际写入）
uv run hermes-sync restore my-backup.zip --dry-run

# 恢复（交互确认）
uv run hermes-sync restore my-backup.zip

# 强制恢复（跳过确认）
uv run hermes-sync restore my-backup.zip --force

# 恢复到指定目录
uv run hermes-sync restore my-backup.zip --hermes-home /path/to/.hermes
```

## 备份内容

### 包含
- `config.yaml` — 主配置（providers, models, toolsets）
- `.env` — 环境变量（API keys）
- `SOUL.md` — Agent 人格定义
- `auth.json` — 平台认证 tokens
- `channel_directory.json` — 频道配置
- `skills/` — 所有技能定义
- `memories/` — 持久化记忆
- `plugins/` — 已安装插件
- `cron/` — 定时任务
- `hooks/` — 自定义钩子
- `profiles/` — 命名配置（如有）

### 排除
- `hermes-agent/` — 工具源码（非用户配置）
- `state.db*` / `sessions/` — 会话状态（临时）
- `logs/` / `cache/` — 日志和缓存（可再生）
- `*.lock` / `*.pid` — 运行时文件
- `models_dev_cache.json` — 模型缓存（~2MB，可再生）

## 跨平台使用

1. 在机器 A 上运行 `hermes-sync backup`
2. 将 zip 文件传输到机器 B
3. 在机器 B 上运行 `hermes-sync restore backup.zip`

## 开发

```bash
# 运行测试
uv run pytest tests/ -v

# 运行测试并查看覆盖率
uv run pytest tests/ --cov=hermes_sync --cov-report=term-missing
```
