# Windows Server 部署指南

目标环境：医院内网 Windows Server 2019/2022 x64，单租户数据节点，无 Docker 依赖。

## 1. 组件清单

| 组件 | 版本/说明 |
| --- | --- |
| Python | 3.11 x64 |
| Node.js | 仅构建期需要，生产运行不需要 |
| PostgreSQL | 16 x64 |
| Qdrant | Windows 原生发行包 `qdrant-x86_64-pc-windows-msvc.zip`（已验证 1.20.x 提供 Windows 构建） |
| 模型服务 | Ollama 或 llama.cpp，OpenAI-compatible，绑定 127.0.0.1 |
| Caddy | Windows 二进制，TLS 反向代理 |
| NSSM | 将 Qdrant/后端/Caddy 注册为 Windows Service |
| 代码签名证书 | 正式发布前由医院/公司证书签发 |

> 当前开发库使用 SQLAlchemy `create_all` 初始化。试点前必须引入 Alembic 基线迁移，并在升级流程中执行数据库迁移和回滚演练。

## 2. 目录规划

```text
C:\MedAgent\
├─ backend\
├─ control_plane\
├─ web-doctor\dist\
├─ web-patient\dist\
├─ deploy\windows\
├─ docs\
├─ .venv\
├─ data\
│  ├─ medagent.db          # 仅开发；生产使用 PostgreSQL
│  ├─ qdrant\              # local mode；生产使用 Qdrant Server 存储目录
│  ├─ backups\
│  └─ license.json
└─ .env
```

## 3. 安装 PostgreSQL

1. 使用 EDB 安装 PostgreSQL 16，设置强密码。
2. 创建数据库和最小权限用户：

```sql
CREATE USER medagent WITH PASSWORD 'replace-with-strong-password';
CREATE DATABASE medagent OWNER medagent;
```

3. 在 `.env` 设置：

```text
DATABASE_URL=postgresql+psycopg://medagent:replace-with-strong-password@127.0.0.1:5432/medagent
```

注意：需要安装 `psycopg[binary]`（当前开发依赖只包含 SQLite；生产部署前加入 requirements）。

## 4. 安装 Qdrant Server（Windows 原生）

1. 下载：

```text
https://github.com/qdrant/qdrant/releases/download/v1.20.2/qdrant-x86_64-pc-windows-msvc.zip
```

2. 解压到 `C:\MedAgent\qdrant`。
3. 使用 `deploy\windows\qdrant.yaml`，修改 `service.api_key` 为强随机值。
4. 设置 `.env`：

```text
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=与 qdrant.yaml 一致
QDRANT_COLLECTION=medical_knowledge
```

5. Qdrant 只监听 `127.0.0.1`，不对外开放 6333/6334。

## 5. 安装院内模型服务

1. 安装 Ollama for Windows，或部署 llama.cpp server。
2. 拉取并锁定模型版本，例如：

```powershell
ollama pull qwen2.5:14b
```

3. 设置 `.env`：

```text
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=local
LLM_MODEL=qwen2.5:14b
```

4. 模型服务只监听 127.0.0.1；禁止将 11434 暴露到医院网络。
5. 生产必须记录模型文件哈希、量化方式、运行时版本和推理参数，纳入变更控制。

## 6. 安装应用

```powershell
cd C:\MedAgent
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-production.txt
```

生产环境建议使用离线 wheelhouse 或内部 PyPI 镜像。

构建前端：

```powershell
cd web-doctor
npm install
npm run build
cd ..\web-patient
npm install
npm run build
cd ..\web-console
npm install
npm run build
```

后端会自动托管 `web-doctor/dist` 到 `/doctor/`，`web-patient/dist` 到 `/patient/`，`web-console/dist` 到 `/console/`。

## 7. 生产 `.env` 示例

```text
APP_ENV=production
DATABASE_URL=postgresql+psycopg://medagent:...@127.0.0.1:5432/medagent
JWT_SECRET=至少32字节随机值
SEED_ON_STARTUP=false

QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=...
QDRANT_COLLECTION=medical_knowledge

EMBEDDING_PROVIDER=bge
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5

LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=local
LLM_MODEL=qwen2.5:14b

TRACK_B_ENABLED=false
LICENSE_FILE=C:\MedAgent\data\license.json
LICENSE_PUBLIC_KEY=C:\MedAgent\data\license-public.pem

CORS_ORIGINS=https://medagent.hospital.local
```

`TRACK_B_ENABLED` 在注册完成前必须为 `false`。License 中的 `features.track_b` 也必须为 `false`，形成双重门禁。

## 8. 注册 Windows Service

1. 安装 NSSM 和 Caddy。
2. 以管理员运行：

```powershell
.\deploy\windows\install-services.ps1 `
  -InstallRoot C:\MedAgent `
  -NssmPath C:\tools\nssm\nssm.exe `
  -CaddyPath C:\tools\caddy\caddy.exe `
  -QdrantPath C:\MedAgent\qdrant\qdrant.exe
```

脚本注册：

- `MedAgentQdrant`
- `MedAgentBackend`
- `MedAgentProxy`

3. 检查：

```powershell
Get-Service MedAgent*
Invoke-RestMethod https://127.0.0.1:8443/api/v1/health
```

4. 替换 Caddy 自签证书为医院 CA 签发证书，并配置防火墙只开放 8443。

## 9. License 签发

云端控制面启动：

```powershell
.\scripts\run-control-plane.ps1
```

签发：

```powershell
.\scripts\issue-license.ps1 `
  -ControlPlaneUrl http://127.0.0.1:8100 `
  -AdminToken dev-control-token `
  -TenantName "试点医院" `
  -Days 365
```

将生成的 `license.json` 和 public key 放入 `C:\MedAgent\data`，并设置 `.env`。离线节点只校验签名和有效期，不依赖云端在线。

## 10. 备份与恢复

每日备份：

```powershell
pg_dump -U medagent -Fc medagent > C:\MedAgent\data\backups\medagent-$(Get-Date -Format yyyyMMdd).dump
```

Qdrant：

- 使用 Qdrant snapshot API 或复制 `storage` 目录前先停服务。
- 建议同时备份 `data\license.json`、知识库原始文档和 `.env`（密钥单独加密保存）。

每季度做一次恢复演练，记录 RTO/RPO 和结果。

## 11. 升级与回滚

1. 验证发布包签名和 SHA-256。
2. 备份 PostgreSQL、Qdrant 和 `.env`。
3. 停止 `MedAgentBackend` 和 `MedAgentProxy`。
4. 安装新版本，执行数据库迁移。
5. 启动服务，跑健康检查和 3 个冒烟病例。
6. 失败则恢复数据库/Qdrant 快照、回滚二进制和 `.env`。

## 12. 常见问题

- **Qdrant local mode 被占用**：local mode 单进程使用；生产必须用 Qdrant Server。
- **Qdrant Windows 服务启动失败**：检查 `qdrant.yaml` 路径、storage 写权限、6333/6334 端口占用。
- **模型调用超时**：检查 Ollama 服务、显存、模型名和 `LLM_BASE_URL`；失败时系统会降级为摘要/红旗。
- **页面 404**：确认 `web-doctor/dist` 和 `web-patient/dist` 存在，Caddy 反向代理到 8000。
- **License 无效**：检查公钥格式（PEM 或 raw Ed25519 base64）、系统时间和 expires_at。
- **跨科室 403**：这是预期行为；管理员/审计员跨科室，医生仅本科室。