# 数据字典（虚构演示数据）

本字典描述 `data/` 与 `outputs/` 中**独立构造的演示数据**字段。所有代码（`DEMO-CODE-xxxx`、`DEMO-REG-xxxx`、`DEMOPAT-xxx`、`KW-DEMO-xx`）和以「示例」开头的名称均为虚构标识，不对应真实企业、专利或分类标准。

## 输入表

### `data/company_updates.csv` — 虚构企业更新记录

| 字段 | 含义 | 说明 |
| --- | --- | --- |
| `record_id` | 原始记录编号 | 用于追溯更新历史与来源 |
| `entity_label` | 记录中的企业名称 | 虚构名称；同一主体可能有不同历史名称 |
| `credit_code` | 虚构信用代码 | 主体对齐主键；同名不同码为冲突，同码异名需映射 |
| `reg_number` | 虚构工商注册号 | 专利身份核验的补充线索 |
| `update_date` | 记录更新日期 | 同码多记录时保留最新一条 |
| `business_scope` | 虚构经营范围文本 | 业务动作识别与语义候选复核的文本来源 |
| `address` | 虚构注册地址 | 辅助判断同码记录是否存在实质差异 |

### `data/taxonomy.csv` — 虚构演示用环节规则表

| 字段 | 含义 | 说明 |
| --- | --- | --- |
| `segment_id` / `segment_name` / `category` | 环节编号、名称与大类 | 仅用于演示，不代表真实分类目录 |
| `domain_terms` | 领域词 | 以 `\|` 分隔，限定业务所属领域 |
| `object_terms` | 业务对象词 | 以 `\|` 分隔，如整机、起降场 |
| `action_terms` | 业务动作词 | 以 `\|` 分隔，如制造、研发、运营、建设 |
| `boundary_terms` | 边界词 | 以 `\|` 分隔，如销售、模型、零部件，触发提示或待核 |

### `data/semantic_candidates.csv` — 虚构语义候选

| 字段 | 含义 | 说明 |
| --- | --- | --- |
| `entity_label` | 企业名称 | 可为当前名称或历史名称，通过主体映射定位 |
| `segment_id` / `segment_name` | 候选环节 | 演示用候选 |
| `mock_similarity` | 手工设定的模拟分数 | **不是模型输出、不是真实阈值、不是正确概率** |
| `rank` | 演示名次 | 仅表示候选排列 |
| `evidence_snippet` | 对应经营范围片段 | 复核时回到原文核对对象、动作与限定 |

### `data/patent_links.csv` — 虚构专利角色与权属记录

| 字段 | 含义 | 说明 |
| --- | --- | --- |
| `link_id` / `patent_id` | 关联记录编号 / 虚构专利号 | 一行对应一条角色关系，不等于一件独立专利 |
| `role` | 企业在该专利中的角色 | 申请人、当前权利人、受让人等，彼此分开记录 |
| `company_name` | 专利侧企业名称或别名 | 可为历史名称或别名 |
| `credit_code` / `reg_number` / `alias_name` | 身份线索 | 分别对应 A、C 类依据 |
| `group_name` | 集团或母公司名称 | 仅形成 D 类关系，不计目标企业有效支持 |
| `topic_id` / `segment_id` | 既有主题与对应环节 | 沿「企业—专利—主题—环节」追溯 |
| `transfer_out` | 是否历史转出 | `是` 时仍保留历史关系，不代表当前持有 |

## 输出表（运行 `python check.py` 后生成）

### `outputs/entity_cleaning.csv`

| 字段 | 含义 |
| --- | --- |
| `entity_key` | 规范化信用代码，主体追溯键 |
| `current_name` / `credit_code` / `reg_number` / `update_date` / `business_scope` / `address` | 最新记录对应的主体信息 |
| `source_record_id` | 当前记录来源编号 |
| `history_names` | 历史名称或同码多记录名称，以 `\|` 分隔 |
| `status` | `已对齐` / `同码多记录待核` / `同名不同码冲突待核` |

### `outputs/scope_candidates.csv`

| 字段 | 含义 |
| --- | --- |
| `entity_key` / `entity_label` | 对应主体 |
| `segment_id` / `segment_name` / `category` | 候选环节 |
| `decision` | `支持`（原文业务条件成立）/ `待核`（仅词面或边界提示）/ `不支持`（限定否定表达） |
| `sales_only_flag` | `仅销售措辞需复核` 或空 |
| `reason` | 判断理由 |

### `outputs/semantic_review.csv`

| 字段 | 含义 |
| --- | --- |
| `entity_label` / `entity_key` | 企业名称与对齐后的主体键 |
| `mock_similarity` / `rank` | 模拟分数与演示名次 |
| `decision` | `支持` / `不支持` / `待定` |
| `reason` | 复核理由，含主体映射、否定限定、易混词或业务条件说明 |

### `outputs/patent_review.csv`

| 字段 | 含义 |
| --- | --- |
| `evidence` | A–F 关联依据，可组合，如 `A/B/E`、`D`、`F` |
| `strength` | `强关联`（A/B/E 且无冲突）/ `待核`（含 C）/ `不计有效支持`（仅 D 或 F） |
| `matched_entity` / `matched_entity_key` | 对齐后的主体 |
| `note` | 历史名称映射、角色说明、集团关系或转出说明 |

A–F 依据含义：

| 代码 | 含义 | 证据处理 |
| --- | --- | --- |
| A | 信用代码精准对应 | 强关联；代码一致但名称不同仍保留并记差异 |
| B | 申请人名称精准对应（含历史名称映射） | 无冲突时为强关联 |
| C | 注册号 / 别名等补充线索，或明确身份冲突 | 待核；冲突优先保留 |
| D | 仅集团或母公司关系 | 不计目标企业有效支持 |
| E | 当前权利人或受让人精准对应 | 强关联，与申请角色分开记录 |
| F | 未发现可用关联 | 不计有效支持，不解释为没有相关业务 |

### `outputs/anomalies.csv`

| 字段 | 含义 |
| --- | --- |
| `type` | `历史更新记录` / `同码更名映射` / `同码多记录待核` / `同名不同码冲突` / `相近名称不同主体提示` |
| `key` | 涉及的代码或记录编号 |
| `detail` | 具体处理说明 |

> 状态与字段仅描述虚构演示数据；真实研究的口径、字段清单与统计结果见内部资料，不在本包公开。
