# 系统架构

## 1. 总体形态

```text
┌──────────────────────────────┐        ┌──────────────────────────────┐
│ 国内公有云控制面（多租户）    │        │ 医院内网数据节点（单租户）    │
│                              │        │                              │
│ Tenant / License / Release   │◄──────►│ FastAPI + React 静态资源      │
│ Support / 脱敏运行指标        │ 签名包 │ PostgreSQL 16                │
│ 不存 PHI                      │ 离线校验│ Qdrant Server (Windows 原生) │
└──────────────────────────────┘        │ 院内 GPU 本地模型服务         │
                                        │                              │
                                        │ 医生工作台 / 患者 H5 / 控制台  │
                                        └──────────────────────────────┘
```

- **控制面**：只管理租户、License、版本、升级包、支持工单和脱敏遥测；不接收病历、对话、检验结果。
- **数据面**：部署在医院内网，临床数据不出院；核心功能在断网时可用。
- **License**：控制面用 Ed25519 私钥签发，院内用公钥离线校验；默认断网宽限期 30 天。
- **升级**：发布包带 SHA-256、签名、数据库迁移说明和回滚脚本。


## 1.1 业务域与模块

| 域 | 后端路由 | 前端 |
| --- | --- | --- |
| 诊前 | `patient_services`、`patient`、`invitations` | 患者 H5 |
| 诊中 | `cases`、`doctor_tools`、`knowledge` | 医生工作台 |
| 影像 | `doctor_tools` 影像接口 | 医生临床工具 |
| 诊后 | `followups`、`patient_services` 随访接口 | 患者 H5 + 医生随访 |
| 医院运营 | `ops` | 医院/数据控制台 |
| 数据平台 | `data_platform` | 医院/数据控制台 |
| 平台能力 | `auth`、`admin`、`license_service`、`audit` | 全部前端 |

影像模块当前只提供演示队列、优先级排序和报告草稿；真实 DICOM/PACS/AI 推理是独立接入和注册范围。

## 2. 后端组件

```text
routers
  auth / invitations / patient / patient_services / cases / doctor_tools
  followups / ops / data_platform / knowledge / admin
      │
      ▼
services
  orchestrator ──► agents
                     ├─ intake
                     ├─ red_flag
                     ├─ evidence ──► rag ──► qdrant
                     ├─ differential
                     ├─ safety_reviewer
                     └─ summary
      │
      ├─ pii.py        PII 脱敏
      ├─ citations.py  引用校验
      ├─ license_service.py
      └─ audit.py      只追加审计
```

### Agent 工作流

```text
Supervisor
  │
  ├─ Intake
  ├─ Red Flag ──命中急诊──► Evidence(急诊处理) ──► Safety ──► Summary
  ├─ Evidence
  ├─ Differential
  ├─ Safety Reviewer
  └─ Summary
```

- Supervisor 是确定性状态机，不允许 Agent 自由规划或互相无限调用。
- 红旗规则优先于模型；命中红旗时走急诊短路分支，不展示鉴别候选。
- Safety Reviewer 校验：引用是否来自本次检索、鉴别是否缺少引用、是否出现处方剂量、急诊分支是否错误展示鉴别。
- 安全审查不通过时，鉴别候选被移除，只保留摘要和红旗。

## 3. 双轨边界

### Track A 非诊断文档辅助版

- 患者预问诊信息采集。
- 病历结构化摘要。
- 指南检索和引用。
- RBAC、审计、知识库管理。
- 不输出鉴别诊断、分诊结论、治疗建议或处方剂量。
- 对外销售前必须取得法律意见，合同明确非诊断用途。

### Track B 临床决策支持版

- 红旗识别、分诊/就诊科室建议。
- 鉴别诊断候选、支持/反对证据、建议检查。
- 属于二类医疗器械软件范围，必须完成 QMS、风险管理、可用性、网络安全、临床评价和注册。
- 通过 `TRACK_B_ENABLED` 和 License `features.track_b` 双重控制。

## 4. 数据模型

- `Department`：科室。
- `User`：医生、管理员、审计员；患者不建立长期账号，使用一次性邀请。
- `PatientInvitation`：一次性 token 哈希、科室、医生、有效期、状态。
- `PatientIntake`：脱敏后的结构化问诊。
- `ClinicalCase`：病例主记录、科室、医生、来源、状态、结构化数据。
- `AgentRun` / `AgentStep`：每次分析的模型、trace、步骤、耗时、错误。
- `ClinicalDraft`：AI 草稿、安全审查结果、医生最终确认。
- `KnowledgeDocument` / `KnowledgeChunk`：知识库、版本、发布状态、Qdrant point ID。
- `AuditEvent`：操作者、角色、动作、资源、科室、trace、payload 哈希。
- `Feedback`：医生是否采纳、评分、意见。

## 5. 检索与模型

- **Embedding**：开发默认 `hash`；生产使用 `bge-small-zh-v1.5`（CPU）。
- **向量库**：Qdrant；开发 local mode，生产 Windows 原生 Qdrant Server。
- **Milvus**：保留 `VectorStore` 适配位；不作为 Windows 单机默认实现。
- **检索**：Qdrant 向量检索 + 关键词回退；Qdrant 不可用时仍可关键词检索，但安全审查会更严格。
- **生成模型**：院内 GPU 本地模型，OpenAI-compatible 接口；开发/测试使用 `fake` provider。
- **引用**：每条引用包含 `doc_id`、`chunk_id`、标题、来源、原文片段和分数。

## 6. 信任边界与安全

- 患者 H5 只拿邀请 token，不建立患者账号。
- 医生 JWT 含角色和科室；服务端强制科室数据范围，不依赖前端隐藏。
- 云端不接收 PHI；遥测只允许版本、错误码、延迟、健康状态。
- PII 在写入病例、审计和送入模型前脱敏。
- 审计日志只追加；管理员和审计员跨科室只读，医生仅本科室。
- 生产必须启用 TLS、BitLocker/磁盘加密、PostgreSQL 备份加密、Qdrant API Key 和最小权限服务账号。

## 7. 生产部署拓扑

```text
Internet / 医院网络
        │
        ▼
Caddy (TLS, 8443)
        │
        ▼
FastAPI (127.0.0.1:8000)
   ├─ PostgreSQL 16 (127.0.0.1:5432)
   ├─ Qdrant Server (127.0.0.1:6333/6334)
   └─ Ollama/llama.cpp (127.0.0.1:11434)
```

所有组件以 Windows Service 运行；Qdrant 使用 Windows 原生发行包；不使用 Docker 作为院内默认部署方式。