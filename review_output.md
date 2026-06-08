# hermes-sync 代码审查

审查范围：`git diff HEAD~2..HEAD`

测试验证：`UV_CACHE_DIR=/tmp/uv-cache uv run pytest tests/ -q` 通过，结果为 `93 passed in 2.02s`。首次直接运行 `uv run pytest tests/ -q` 因 `uv` 默认缓存目录位于只读的 `/home/junerver/.cache/uv` 失败，改用 `/tmp` 缓存后测试正常。

## 严重

### 1. 恢复流程未校验归档路径，恶意 manifest 可写出 Hermes 目录

位置：`src/hermes_sync/restore.py:63-68`, `src/hermes_sync/restore.py:118-130`, `src/hermes_sync/restore.py:160-165`

`preview_restore()`、`restore_backup()` 和 `_create_safety_backup()` 都直接使用 `home / file_rel` 或 `hermes_home / file_rel`。如果归档中的 `manifest.files` 包含 `../outside.txt`、`../../.ssh/config`、绝对路径，或 Windows 风格的盘符/UNC 路径，恢复时会把文件写到 Hermes home 之外。`read_manifest()` 只读取 JSON 并实例化 `BackupManifest`，没有验证 `files` 是否为规范的相对路径。

这对一个“从 zip 恢复配置”的 CLI 来说是高风险问题：用户可能恢复来自另一台机器或共享渠道的备份，恶意 zip 可以覆盖任意可写文件。即使 zip entry 本身不存在，`_create_safety_backup()` 也会先基于恶意路径创建目录或复制目标文件，扩大影响面。

建议：

- 在读取 manifest 后统一验证每个路径：必须是普通相对路径，禁止空路径、`.`、`..` 片段、绝对路径、Windows drive/UNC 路径，以及解析后不在目标 Hermes home 下的路径。
- 写入前使用类似 `(home / rel).resolve(strict=False)` 并确认它仍位于 `home.resolve()` 内。
- 不要信任 `manifest.files`；同时校验 zip 内确实存在对应 entry，且 entry 名与规范化后的相对路径一致。
- 增加测试：构造带 `../outside.txt`、`/tmp/outside.txt`、`C:\Users\...`、`\\server\share`、`skills/../../outside` 的 manifest，断言 `preview_restore()` 和 `restore_backup()` 都拒绝恢复且不会写出目标目录。

## 中等

### 2. “原子恢复”没有实际生效，失败时会留下部分恢复状态

位置：`src/hermes_sync/restore.py:81-82`, `src/hermes_sync/restore.py:112-139`

注释和 docstring 声称恢复采用“先写临时目录再移动”的原子模式，但实现只创建了 `tmp_dir`，没有把任何文件写进去。实际流程是在循环中直接创建目标目录并 `target.write_bytes(data)` 覆盖真实 Hermes home。任何中途异常都会留下已覆盖的一部分文件和新建目录，后续文件未恢复，最终状态不再是备份前或备份后的完整状态。

这会影响恢复可靠性，尤其是配置集合跨多个文件时，半恢复状态可能导致 Hermes 启动失败或行为不一致。安全备份只能保留部分被覆盖文件，不能回滚新建文件，也不会自动恢复旧状态。

建议：

- 要么实现真正的 staging：先把所有 manifest 文件解压并校验到临时目录，再按文件级策略替换目标；失败时不触碰目标目录。
- 要么删除“atomic”表述，明确当前是 best-effort restore，并在失败时提供可执行的回滚信息。
- 增加测试：构造一个 manifest 中后半部分 zip entry 缺失或写入失败的备份，断言目标目录不会进入半更新状态，或至少错误清晰且统计/回滚行为符合设计。

### 3. manifest 和 zip 内容不一致时会静默部分恢复

位置：`src/hermes_sync/restore.py:127-133`

`restore_backup()` 遍历 `manifest.files`，读取 zip entry 时如果遇到 `KeyError` 只是 `stats["skipped"] += 1`，不会报错。也就是说，只要 manifest 存在，即使归档缺失关键文件，CLI 仍然会显示 `Restore completed`，只是统计里有 skipped。对恢复工具来说，这很容易让用户误以为配置已经完整恢复。

建议：

- 在实际写入前先验证 `manifest.files` 中所有条目都存在于 zip 中；缺失任何 manifest 声明文件时直接抛出 `RestoreError`。
- 对 `skipped` 重新定义用途。如果缺失文件是归档损坏，应作为错误；如果是用户选择跳过，应由明确的策略控制。
- 增加测试：manifest 声明 `config.yaml` 但 zip 中没有该 entry，断言恢复失败且不会写入其他文件。

### 4. Windows 生成的备份在 POSIX 上恢复路径可能错误

位置：`src/hermes_sync/backup.py:109-114`, `src/hermes_sync/restore.py:118-130`

备份时使用 `str(rel)` 写入 zip entry 和 manifest。Windows 上 `str(Path("skills") / "x" / "SKILL.md")` 会产生反斜杠路径，例如 `skills\x\SKILL.md`。zip 规范和跨平台实践通常使用 `/` 作为目录分隔符。该归档在 Linux/macOS 上恢复时，`Path("skills\\x\\SKILL.md")` 会被当成包含反斜杠字符的单个文件名，而不是嵌套目录，导致跨平台恢复结构错误。

建议：

- 备份时统一使用 `rel.as_posix()` 写入 zip entry 和 manifest。
- 恢复时对 manifest 路径做规范化，只接受 `/` 分隔的相对路径，并拒绝 `\`、drive、UNC 等平台相关路径形式，或显式转换后再做安全校验。
- 增加测试：模拟 Windows 风格 manifest 路径，验证在 POSIX 下不会生成 `skills\foo\SKILL.md` 这样的错误文件名；同时验证 `create_backup()` 产出的 manifest 使用 POSIX 路径。

### 5. 备份会跟随文件 symlink，可能把 Hermes home 外部文件打进归档

位置：`src/hermes_sync/backup.py:36-38`, `src/hermes_sync/backup.py:55-60`, `src/hermes_sync/backup.py:109-113`

`Path.is_file()` 默认跟随符号链接，`zipfile.write()` 对文件 symlink 通常会读取目标文件内容。若 `skills/`、`plugins/`、`memories/` 等包含指向 Hermes home 外部的 symlink，备份会在归档中以 Hermes 内部相对路径保存外部文件内容。这可能意外泄露本机文件，也会让恢复端写回与原始 symlink 语义不同的普通文件。

建议：

- 明确 symlink 策略：默认跳过 symlink，或只允许解析后仍在 Hermes home 内的 symlink。
- 若需要保留 symlink，必须专门记录 symlink metadata，并在恢复时做安全校验；不要无提示地复制目标内容。
- 增加测试：在 included dir 中放置指向 Hermes 外部文件的 symlink，断言默认不会备份该外部内容。

### 6. 测试覆盖集中在正常路径，缺少恢复安全和损坏归档场景

位置：`tests/test_restore.py`, `tests/test_backup.py`, `tests/test_cli.py`

当前测试数量不少，覆盖了正常备份/恢复、主要排除规则、CLI 基本参数和 dry-run。但对恢复工具最关键的失败模式覆盖不足：恶意路径、manifest 类型错误、zip 缺项、部分写入失败、symlink、跨平台路径、输出路径父目录不存在、权限错误等都没有覆盖。因此当前 `93 passed` 不能充分证明恢复逻辑在真实归档和异常归档下安全可靠。

建议优先补充以下测试：

- 恢复安全：拒绝 `..`、绝对路径、Windows drive/UNC、反斜杠路径。
- 归档一致性：manifest 声明文件必须全部存在于 zip。
- 原子性或失败语义：中途失败时目标目录状态符合设计。
- symlink：备份端不会跟随 Hermes home 外部 symlink。
- 跨平台路径：manifest 内始终使用 POSIX 路径。
- CLI 行为：损坏归档或安全校验失败时 exit code 非 0，且不会写入文件。

## 低

### 7. `_update_manifest_in_zip()` 泄漏 `mkstemp()` 返回的文件描述符

位置：`src/hermes_sync/backup.py:131-146`

`tempfile.mkstemp()` 返回 `(fd, path)`，当前代码保存了 `tmp_fd` 但没有关闭。虽然单次运行影响有限，但这是明确的资源泄漏；在批量备份、测试循环或 Windows 环境中，未关闭的句柄还可能干扰后续文件替换/删除。

建议：

- 改用 `tempfile.NamedTemporaryFile(delete=False)` 并正确关闭，或在 `mkstemp()` 后立即 `os.close(tmp_fd)`。
- 增加一个简单测试不一定必要，但可以通过静态检查或代码审查防止回归。

### 8. `force` 参数在库函数中未参与覆盖策略

位置：`src/hermes_sync/restore.py:73-88`, `src/hermes_sync/restore.py:116-133`

`restore_backup(..., force=False)` 的 docstring 写着 “If True, overwrite without checking”，但函数内部无论 `force` 是 True 还是 False 都会覆盖目标文件。当前 CLI 层通过确认提示控制交互，但库函数本身的参数语义容易误导调用者，也让测试无法区分强制与非强制恢复。

建议：

- 如果覆盖确认只属于 CLI，移除库函数的 `force` 参数或更新 docstring。
- 如果库函数要表达覆盖策略，应在 `force=False` 且目标存在时拒绝覆盖或返回 skipped，并由 CLI 的 `--force/--yes` 传入明确策略。

### 9. 自动备份文件名可能在同一秒内冲突覆盖

位置：`src/hermes_sync/backup.py:95-104`

默认输出名只精确到秒：`hermes-backup-{hostname}-{YYYYMMDD_HHMMSS}.zip`。同一秒内运行两次备份会以 `"w"` 模式覆盖前一个 zip。对 CLI 工具来说概率不高，但用户脚本化运行或重试时可能丢失刚生成的备份。

建议：

- 文件名加入微秒、短随机后缀，或如果目标已存在则自动追加计数后缀。
- 增加测试：固定时间和 hostname，连续创建两次默认备份时不覆盖已有文件。

### 10. 输出目录不存在时错误信息不够友好

位置：`src/hermes_sync/backup.py:102-121`, `src/hermes_sync/cli.py:23-62`

如果用户执行 `hermes-sync backup -o missing/backup.zip`，`zipfile.ZipFile` 会抛出底层文件系统异常，CLI 只打印 `Backup failed: ...`。这能失败，但没有主动说明父目录不存在，也不会自动创建目录。作为 CLI 体验可以更明确。

建议：

- 在 `create_backup()` 开始写入前检查 `output_path.parent` 是否存在且可写。
- 根据产品期望选择自动创建父目录，或给出明确错误：`Output directory does not exist: ...`。

### 11. `BackupManifest._format_size()` 使用整数除法，单位换算会丢失小数精度

位置：`src/hermes_sync/manifest.py:69-76`

`size_bytes //= 1024` 会在跨单位换算时截断，例如 1536 bytes 会显示为 `1.0 KB` 而不是 `1.5 KB`。这不影响核心功能，但会让 CLI 展示的备份大小不准确。

建议：

- 使用浮点数累除：`size = float(size_bytes)` 后 `size /= 1024`。
- 增加 `1536 -> 1.5 KB` 这类边界测试。

## 总体结论

这组变更已经搭起了清晰的模块边界：`detector` 负责定位 Hermes home，`constants` 负责包含/排除规则，`backup` 和 `restore` 分离，CLI 层也比较薄。测试数量和正常路径覆盖不错。

但恢复端目前缺少对不可信归档的路径安全校验，这是必须优先修复的问题。其次，恢复实现与“原子恢复”的设计描述不一致，且对损坏归档会静默部分恢复。建议先收敛恢复安全模型和失败语义，再补齐对应测试；这些修复完成前，不建议把该工具用于恢复来源不完全可信的备份。
