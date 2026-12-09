# MedAgent · AI 多 Agent 综合医疗系统

可交付商业版的技术基线与分域实现：覆盖**诊前、诊中、影像、诊后、患者服务、医院运营、数据平台**，包含患者 H5、医生工作台、医院/数据控制台、受控多 Agent、Qdrant 检索、RBAC、审计、License 控制面和 Windows 部署资产。



## 交互原则

- 医疗业务主流程使用**结构化表单、列表、看板、检索结果和医生确认**，不使用开放式聊天作为主交互。
- 患者端“健康知识”是知识库检索，返回条目、来源和免责声明，不做对话式诊断。
- 医生端“知识检索”返回指南/说明书原文片段和引用，不做聊天式诊断。
- 数据平台“院内知识检索”为只读检索，不做聊天。
- 红旗症状、报告解读和随访异常均走规则/风险提示，不依赖自由对话。

## 系统域与模块

| 域 | 已实现模块 | 当前形态 |
| --- | --- | --- |
| 诊前 | 智能导诊、预约/改约/取消、预问诊、就医路线、健康问卷/风险评估 | 患者 H5 + FastAPI |
| 诊中 | 病历结构化、临床决策支持、指南检索、病历质控、智能文书、危急值、影像报告草稿 | 医生工作台 + 多 Agent |
| 影像 | 影像队列、优先级排序、病灶描述、报告草稿 | 演示队列；DICOM/PACS 接口待接入 |
| 诊后 | 随访计划、症状打卡、用药提醒、异常预警、满意度、健康档案、家庭协同 | 患者 H5 + 医生随访 |
| 患者服务 | 报告解读、健康知识检索、就医陪伴、科普与免责提示 | 患者 H5 |
| 医院运营 | 排班、床位、设备、候诊预测、质控看板、运营指标 | 医院管理控制台 |
| 数据平台 | 数据源、同步任务、知识图谱、模型版本、评估记录、审计 | 数据平台控制台 |

> **影像边界**：当前影像中心是演示队列和报告草稿，不包含真实 DICOM 解析、影像 AI 推理或 PACS 写入。真实影像 AI 需要独立的数据授权、算法验证、网络安全评估和注册变更。

> **重要边界**：本仓库目前是可运行的技术基线和交付脚手架，不等同于已注册的二类医疗器械。临床模块（红旗分诊、鉴别候选、就诊科室建议）必须在完成质量体系、临床评价和注册后，才能用于正式商业临床场景。仓库内 `docs/qms/` 是文档模板，不是认证证书。

## 已实现

- **患者服务 H5**：智能导诊、预约/取消/改约、报告解读、健康知识检索、随访打卡、就医路线、健康问卷。
- **医生端 Web 工作台**：病例队列、预问诊邀请、医生直接录入、SSE Agent 轨迹、AI 草稿、红旗、鉴别候选、引用、医生确认、审计记录。
- **预问诊 H5**：一次性邀请、知情同意、结构化问诊、危险信号筛查、急诊提示、建议就诊科室，不向患者展示鉴别诊断。
- **医生临床工具**：病历质控、门诊记录/出院小结/随访计划草稿、危急值确认、影像报告草稿、随访计划创建。
- **诊后管理**：随访计划、症状打卡、异常预警、用药提醒、满意度、健康档案、家庭协同。
- **医院运营控制台**：运营总览、排班、床位、设备、候诊预测、质控看板。
- **数据平台控制台**：数据源、同步任务、知识图谱、模型版本、模型评估、审计。
- **后端**：FastAPI + SQLAlchemy + SQLite（开发）/ PostgreSQL（生产目标）、JWT、Argon2、RBAC、科室数据范围、审计、PII 脱敏、SSE。
- **多 Agent**：Intake、Red Flag、Evidence、Differential、Safety Reviewer、Summary，确定性工作流，红旗短路，引用校验，安全降级。
- **Qdrant**：默认 local mode；生产支持 Windows 原生 Qdrant Server；`VectorStore` 抽象保留 Milvus 适配位。
- **知识库**：Markdown/文本/PDF 导入、分块、索引、发布、混合检索（Qdrant + 关键词回退）、引用。
- **License 控制面**：多租户、License 签发、Ed25519 签名、离线校验、版本发布、遥测接收；云端不存临床数据。
- **测试**：后端 22 个测试覆盖红旗、工作流、RBAC、引用、License 签名和篡改检测。
- **交付资产**：Windows 服务安装脚本、Qdrant 配置、Caddy 配置、打包脚本、QMS/网络安全/临床评价模板、评估脚本。

## 尚未完成（必须由组织流程补齐）

- 二类医疗器械注册、临床评价、伦理审批、注册检验和体系审核。
- 医院试点协议、真实脱敏数据、医生盲评和真实世界验证。
- 院内 GPU 模型服务与具体模型版本的性能/安全验证。
- 代码签名证书、正式 MSI 安装包、医院 IT 变更审批。
- HIS/EMR 实时接口、影像/语音/ECG、处方剂量。
- 生产级 PostgreSQL 迁移流水线（当前开发库使用 `create_all`，试点前需转 Alembic）。

## 快速启动

### 1. 安装

```powershell
.\scripts\setup.ps1
```

脚本会创建 `.venv`、安装后端依赖、安装两个前端依赖，并复制 `.env.example` 到 `.env`。

### 2. 启动后端

```powershell
$env:PYTHONPATH = (Resolve-Path backend).Path
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
```

- API 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/api/v1/health

### 3. 启动医生端

```powershell
cd web-doctor
npm run dev
```

访问 http://localhost:5173

### 4. 启动患者 H5

```powershell
cd web-patient
npm run dev
```

访问：
- 患者服务入口：`http://localhost:5174/patient/`
- 预问诊邀请：`http://localhost:5174/patient/<token>`
- 随访链接：`http://localhost:5174/patient/?followup=demo-followup-token`

### 5. 启动医院/数据控制台

```powershell
cd web-console
npm run dev
```

访问 http://localhost:5175

### 6. 演示账号

| 用户名 | 密码 | 角色 |
| --- | --- | --- |
| `doctor` | `Doctor@12345` | 全科医生 |
| `cardio` | `Doctor@12345` | 心血管内科医生 |
| `admin` | `Admin@12345` | 超级管理员 |
| `hospital` | `Hospital@12345` | 医院管理员 |
| `data` | `Data@12345` | 数据平台管理员 |
| `auditor` | `Auditor@12345` | 审计员 |

生产环境必须删除或强制修改这些账号。

## 目录结构

- `backend/`：FastAPI 后端、Agent、Qdrant RAG、RBAC、审计、测试。
- `web-doctor/`：医生端 React/Vite/TS/Tailwind 工作台。
- `web-patient/`：患者服务 H5、预问诊、随访。
- `web-console/`：医院运营与数据平台控制台。
- `control_plane/`：云端 License/租户/版本控制面。
- `deploy/windows/`：Windows Server 部署资产。
- `docs/`：架构、API、安全、部署、QMS 模板、评估说明。
- `scripts/`：安装、开发、测试、打包、License 签发、评估。

## 测试与构建

```powershell
.\scripts\test.ps1
```

或手动：

```powershell
$env:PYTHONPATH = ((Resolve-Path backend).Path + ';' + (Resolve-Path .).Path)
.\.venv\Scripts\python.exe -m pytest backend\tests -q
cd web-doctor; npm run build
cd ../web-patient; npm run build
cd ../web-console; npm run build
```

## 评测

```powershell
.\scripts\evaluate.ps1
```

示例评测结果：红旗召回 1.0、Top-3 鉴别召回 0.8、引用覆盖率 1.0、安全审查通过率 1.0。该结果仅用于开发回归，不替代临床评价。

## 演示数据

种子数据包含：
- 部门、医生、管理员、数据平台管理员和审计员。
- 预问诊病例、随访计划、症状打卡、异常预警、满意度。
- 预约、排班、床位、设备、候诊预测、运营指标。
- HIS/LIS/PACS/EMR/可穿戴数据源、同步任务、知识图谱、模型版本与评估。
- 影像队列、危急值、质控记录和智能文书草稿。

演示随访 token：`demo-followup-token`。

## 关键配置

复制 `.env.example` 为 `.env`，至少修改：

- `JWT_SECRET`：生产必须替换为 32 字节以上随机值。
- `DATABASE_URL`：生产使用 PostgreSQL。
- `QDRANT_URL` / `QDRANT_API_KEY`：生产使用 Qdrant Server；开发可留空使用 local mode。
- `LLM_PROVIDER=openai_compatible`、`LLM_BASE_URL`、`LLM_MODEL`：接入院内 Ollama/llama.cpp 或兼容模型服务。
- `EMBEDDING_PROVIDER=bge`：生产安装 `sentence-transformers` 后启用 `bge-small-zh-v1.5`。
- `TRACK_B_ENABLED=false`：注册完成前关闭临床决策支持模块。
- `LICENSE_FILE` / `LICENSE_PUBLIC_KEY`：院内 License 和公钥。

## 安全与合规

- 临床数据默认不出院；云端控制面只接收租户、License、版本和脱敏运行指标。
- 医生端和患者端均不提供处方剂量；患者端不展示鉴别诊断。
- 红旗规则优先于 LLM；安全审查不通过时自动移除鉴别候选。
- 所有关键操作写审计日志，包含 trace ID 和 payload 哈希。
- 正式商业交付前必须完成二类医疗器械注册、临床评价、网络安全评估和 QMS 审核。

详见 [docs/architecture.md](docs/architecture.md)、[docs/deployment-windows.md](docs/deployment-windows.md)、[docs/security.md](docs/security.md) 和 [docs/qms/README.md](docs/qms/README.md)。