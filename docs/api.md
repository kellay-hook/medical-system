# API 说明

Base URL：`http://127.0.0.1:8000/api/v1`

## 1. 认证

### 登录

```http
POST /auth/login
Content-Type: application/json

{"username":"doctor","password":"Doctor@12345"}
```

响应：

```json
{"access_token":"...","token_type":"bearer","expires_in":28800}
```

后续请求：

```http
Authorization: Bearer <token>
```

### 当前用户

```http
GET /auth/me
```

### 科室列表

```http
GET /auth/departments
```

## 2. 预问诊邀请

### 创建邀请（医生/管理员）

```http
POST /invitations
Authorization: Bearer <doctor-token>
Content-Type: application/json

{"department_id":"可选","expires_hours":24}
```

响应包含 `token` 和 `patient_url`。`token` 只返回一次，数据库只保存 SHA-256 哈希。

### 查看邀请（患者）

```http
GET /patient/intake/{token}
```

### 提交预问诊（患者）

```http
POST /patient/intake/{token}
Content-Type: application/json

{
  "consent": true,
  "payload": {
    "age": 45,
    "sex": "女",
    "chief_complaint": "发热咳嗽咳痰3天",
    "duration": "3天",
    "severity": "中等",
    "associated_symptoms": ["发热", "咳嗽", "咳痰"],
    "past_history": "无",
    "medications": "无",
    "allergies": "无",
    "vitals": {"体温": "38.5 ℃"},
    "notes": "无明显呼吸困难",
    "red_flag_answers": {}
  }
}
```

响应：

```json
{
  "case_id": "...",
  "emergency": false,
  "triage_level": "routine",
  "suggested_department": "全科医学科",
  "patient_message": "信息已提交给医生...",
  "red_flags": [],
  "track_b_enabled": true
}
```

## 3. 病例

### 列表

```http
GET /cases
```

医生仅返回本科室病例；管理员/审计员跨科室。

### 直接创建病例（医生/管理员）

```http
POST /cases
Content-Type: application/json

{
  "patient_ref": "门诊-001",
  "chief_complaint": "胸痛2小时",
  "age": 62,
  "sex": "男",
  "duration": "2小时",
  "associated_symptoms": ["大汗", "呼吸困难"],
  "past_history": "高血压",
  "medications": "氨氯地平",
  "allergies": "无",
  "vitals": {"血压": "150/95 mmHg"},
  "notes": "放射至左臂",
  "red_flag_answers": {"胸痛": true}
}
```

### 详情

```http
GET /cases/{case_id}
```

返回 `data.intake`、`latest_run.steps`、`latest_draft.draft`。

### 运行分析（SSE）

```http
POST /cases/{case_id}/analyze
Authorization: Bearer <doctor-token>
Accept: text/event-stream
```

事件：

```text
event: run_started
data: {"run_id":"...","case_id":"...","trace_id":"..."}

event: agent_started
data: {"run_id":"...","agent":"intake"}

event: agent_completed
data: {"run_id":"...","agent":"intake","status":"completed","latency_ms":12}

event: run_completed
data: {"run_id":"...","draft_id":"...","safety_passed":true,"emergency":false,"latency_ms":120}
```

可能事件：`run_started`、`agent_started`、`agent_completed`、`run_completed`、`run_failed`。

### 医生确认

```http
POST /cases/{case_id}/finalize
Content-Type: application/json

{
  "draft": { ...ClinicalDraft... },
  "accepted": true,
  "comment": "医生确认"
}
```

### 反馈

```http
POST /cases/{case_id}/feedback
Content-Type: application/json

{"accepted":true,"rating":5,"comment":"引用清晰"}
```

### 病例审计

```http
GET /cases/{case_id}/audit
```

## 4. 知识库

### 文档列表

```http
GET /knowledge/documents
```

### 创建文档（管理员）

```http
POST /knowledge/documents
Content-Type: application/json

{
  "title": "急性胸痛评估",
  "source": "公开指南/机构文档",
  "version": "1.0",
  "department_id": null,
  "content": "正文...",
  "publish": true
}
```

### 上传 PDF/文本（管理员）

```http
POST /knowledge/documents/upload
Content-Type: multipart/form-data

file=<file>
title=文档标题
source=来源
version=1.0
publish=true
```

### 发布

```http
POST /knowledge/documents/{document_id}/publish
```

### 检索

```http
POST /knowledge/search
Content-Type: application/json

{"query":"胸痛 肌钙蛋白","top_k":6}
```

## 5. 管理

- `GET /admin/users`
- `POST /admin/users`
- `PATCH /admin/users/{user_id}`
- `GET /admin/departments`
- `POST /admin/departments`
- `GET /admin/audit`
- `GET /admin/license`

## 6. 健康检查

```http
GET /health
```

返回数据库、Qdrant、LLM provider 和 Track B 开关状态。

## 7. 控制面 API

Base URL：`http://127.0.0.1:8100`

管理请求头：`X-Control-Admin-Token: <token>`

- `GET /control/v1/health`
- `GET /control/v1/public-key`
- `POST /control/v1/tenants`
- `GET /control/v1/tenants`
- `POST /control/v1/licenses/issue`
- `GET /control/v1/licenses/{license_id}`
- `POST /control/v1/licenses/{license_id}/revoke`
- `POST /control/v1/releases`
- `GET /control/v1/releases`
- `POST /control/v1/telemetry`

控制面不得接收 PHI。遥测 payload 只允许版本、错误码、延迟和健康状态。

## 8. 患者服务（诊前/诊后）

- `GET /patient/services/departments`
- `POST /patient/services/triage`
- `POST /patient/services/appointments`
- `GET /patient/services/appointments/{access_code}`
- `POST /patient/services/appointments/{access_code}/cancel`
- `POST /patient/services/appointments/{access_code}/reschedule`
- `GET /patient/services/navigation/{department_id}`
- `POST /patient/services/questionnaires`
- `POST /patient/services/reports/interpret`
- `POST /patient/services/knowledge/search`（结构化知识检索，患者端主入口）
- `POST /patient/services/qa`（保留的兼容接口；患者端正常流程不使用开放式问答）
- `GET /patient/services/followups/{token}`
- `POST /patient/services/followups/{token}/checkins`

## 9. 医生临床工具

- `POST /doctor/cases/{case_id}/quality-check`
- `GET /doctor/cases/{case_id}/quality-checks`
- `POST /doctor/cases/{case_id}/documents`
- `GET /doctor/cases/{case_id}/documents`
- `GET /doctor/critical-values`
- `POST /doctor/critical-values/{value_id}/acknowledge`
- `GET /doctor/imaging/studies`
- `POST /doctor/imaging/studies/{study_id}/report-draft`
- `POST /doctor/cases/{case_id}/followup-plan`

## 10. 诊后与随访

- `GET /followups/plans`
- `GET /followups/plans/{plan_id}`
- `GET /followups/plans/{plan_id}/checkins`
- `POST /followups/plans/{plan_id}/reminders`
- `GET /followups/alerts`
- `POST /followups/alerts/{alert_id}/acknowledge`
- `POST /followups/surveys`
- `GET /followups/health-records/{patient_ref}`
- `POST /followups/family-links`

## 11. 医院运营

- `GET /ops/dashboard`
- `GET /ops/schedules`
- `GET /ops/beds`
- `POST /ops/beds/{bed_id}/status`
- `GET /ops/equipment`
- `GET /ops/wait-predictions`
- `GET /ops/quality-metrics`

## 12. 数据平台

- `GET /data/sources`
- `POST /data/sources/{source_id}/sync`
- `GET /data/ingestion-jobs`
- `GET /data/knowledge-graph`
- `GET /data/models`
- `POST /data/models/{model_id}/activate`
- `GET /data/evaluations`

> 数据平台接口只返回数据源、模型和聚合元数据；原始临床数据访问仍需单独授权和审计。真实 DICOM/PACS 接入不在当前演示范围。
