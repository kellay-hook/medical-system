# 需求—设计—风险—测试追溯矩阵（模板）

| 需求 ID | 需求 | 设计/组件 | 风险 ID | 测试/证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| SRS-001 | 医生仅访问本科室病例 | `deps.ensure_department_access`、`cases` | HAZ-004 | `test_full_emergency_workflow_and_rbac` | 已实现 |
| SRS-002 | 红旗优先于模型 | `orchestrator` 急诊短路 | HAZ-001 | `test_red_flags.py`、工作流测试 | 已实现 |
| SRS-003 | 鉴别候选必须带引用 | `safety_reviewer`、`rag` | HAZ-002 | 非急诊工作流测试 | 已实现 |
| SRS-004 | 患者端不展示鉴别 | `patient` API、H5 | HAZ-002 | API 合同测试 | 已实现 |
| SRS-005 | License 签名和过期校验 | `license_service`、控制面 | HAZ-005 | `test_license.py`、控制面测试 | 已实现 |
| SRS-006 | 模型故障降级 | `orchestrator` 异常分支 | HAZ-007 | 故障注入（待补） | 部分 |
| SRS-007 | 审计不可修改 | `AuditEvent`、无更新 API | HAZ-004 | 审计测试 | 已实现 |
| SRS-008 | 升级可回滚 | 发布包、备份脚本 | HAZ-006 | 安装/回滚演练（待补） | 部分 |
| SRS-009 | 患者邀请单次使用 | 邀请 token 哈希、状态 | HAZ-004 | `test_invitation_cannot_be_reused` | 已实现 |
| SRS-010 | PII 脱敏 | `pii.py` | HAZ-008 | `test_pii.py` | 已实现 |
| SRS-011 | 导诊红旗转急诊 | `patient_services`、`domain.smart_triage` | HAZ-001 | `test_domain_services.py` | 已实现 |
| SRS-012 | 预约/取消/改约 | `patient_services` | HAZ-004 | `test_domain_services.py` | 已实现 |
| SRS-013 | 随访异常打卡预警 | `followups`、`domain.evaluate_checkin` | HAZ-001 | `test_domain_services.py` | 已实现 |
| SRS-014 | 医院运营权限隔离 | `ops` | HAZ-004 | `test_domain_services.py` | 已实现 |
| SRS-015 | 数据平台权限隔离 | `data_platform` | HAZ-004 | `test_domain_services.py` | 已实现 |
| SRS-016 | 影像报告必须医生审核 | `doctor_tools` | HAZ-002 | API 合同测试 | 已实现 |

## 维护规则

- 每个需求至少对应一个设计组件、一个风险和一个测试证据。
- 没有测试证据的需求不得进入发布。
- 需求、风险或测试变更必须同步更新本矩阵。