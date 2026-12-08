# AI 职业规划辅助系统

基于 FastAPI + SQLAlchemy + 大模型（OpenAI 兼容协议接 DeepSeek）的后端演示系统：从 Excel 清洗入库、AI 抽取用户偏好标签、岗位硬/软条件匹配、基于知识库的咨询讲解，到生成简易职业规划报告。题目不要求前端页面，接口调试通过内置 Swagger 页面完成。

## 一、技术栈

- Web 框架：FastAPI + Uvicorn
- ORM / 数据库：SQLAlchemy 2.0 + MySQL 8（pymysql 驱动；改连接串可切回 SQLite / PostgreSQL）
- 数据处理：openpyxl 读取 Excel
- 大模型：openai SDK（兼容协议），JSON 结构化抽取
- 配置：python-dotenv 读 `.env`；数据校验：pydantic 2

## 二、目录结构

```
ai-career-advisor/
├── .env                     # 环境变量：数据库连接、大模型 Key / 模型 / 数据文件
├── requirements.txt         # Python 依赖
├── 测试数据.xlsx            # 岗位、标签字典、岗位标签、知识库、规则等模拟数据
├── career.db                # 仅切回 SQLite 模式时生成（.gitignore 已忽略）
└── app/
    ├── config.py            # 配置读取（settings 全局对象）
    ├── main.py              # FastAPI 启动入口、CORS、本地 Swagger 静态资源
    ├── db/
    │   ├── connection.py    # engine / SessionLocal / Base / get_db
    │   ├── schema.sql       # 五张表 DDL 与索引
    │   └── init_db.py       # 建表脚本
    ├── models/
    │   └── models.py        # 五张表对应的 ORM 模型
    ├── etl/
    │   └── import_excel.py  # 读 Excel → 清洗 → 入库（字典/岗位/关联/知识库）
    ├── services/
    │   ├── llm_client.py    # 大模型客户端懒加载单例，chat / JSON 模式
    │   ├── tag_service.py   # 偏好标签抽取、多轮覆盖、按会话查询
    │   ├── match_service.py # 硬条件过滤 + 软偏好打分 + 资格参考提示
    │   ├── ai_service.py    # 知识库讲解 + 结合未明确偏好的追问
    │   └── report_service.py# 五块结构的职业规划报告
    ├── routers/
    │   └── api.py           # 全部 HTTP 接口
    └── static/swagger/      # 本地化 Swagger 静态资源（避免外网 CDN 白屏）
```

## 三、快速启动

以下命令均在**项目根目录** `ai-career-advisor` 下执行（Windows PowerShell）。

### 1. 建虚拟环境并装依赖

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 配置 `.env`

```ini
DB_URL=mysql+pymysql://root:密码@127.0.0.1:3306/career?charset=utf8mb4
DEEPSEEK_API_KEY=你的大模型Key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DATA_FILE=./测试数据.xlsx
```

> 切回 SQLite 时把 `DB_URL` 改为 `sqlite:///./career.db` 即可；MySQL 需先建库（`CREATE DATABASE career DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_general_ci;`）。

### 3. 建表

```powershell
.venv\Scripts\python.exe -m app.db.init_db
```

### 4. 导入 Excel 数据（重复执行会先清表再导入）

```powershell
.venv\Scripts\python.exe -m app.etl.import_excel
```

### 5. 启动服务

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动后访问调试台：`http://127.0.0.1:8000/docs`。

## 四、数据库表设计（五张表）

| 表名 | 作用 | 关键字段 |
| --- | --- | --- |
| `job` | 岗位主表（基础资格信息） | job_id 主键、job_name、direction、city、org_type、org_name、description、education、major、political、experience、status |
| `tag_dict` | 标签字典，全系统唯一取值口径 | tag_id 主键、tag_name、category、allowed_values、match_rule、note |
| `job_tag` | 岗位-标签关联长表，一行一条岗位标签；缺失标签即无此行 | 组合主键 job_id + tag_id，双外键，tag_value、evidence |
| `knowledge_base` | 岗位说明 + `ALL` 通用业务规则 | kb_id 主键、job_id、kb_type、title、content、restriction |
| `user_preference` | 用户偏好会话，跨轮次保存已识别标签 | 组合主键 session_id + tag_id，tag_value（多意向用 `|` 分隔）、condition_type、source_text |

## 五、核心规则口径

### 1. 偏好标签抽取（tag_service）

- 对话提交后由大模型按标签字典做 **JSON 结构化抽取**；
- **多轮更新**：地区(T001)、方向(T002)为多意向集合，新值并入去重（存储用 `|` 分隔，如 `成都|重庆`）；出差、稳定性、收入等档位偏好为单值，后说的覆盖先说的；
- **未提及不猜**：用户没说的标签不补默认值；`source_text` 记录命中原话，多段原话用 `；` 拼接；
- 标签按匹配强度分三类：
  - **硬条件 hard**：T001 意向地区、T002 职业方向、T003 出差频率；
  - **软偏好 soft**：T004–T016（稳定性、群众接触、工作节奏、办公环境、收入、加班等）；
  - **资格参考 reference**：T017 学历、T018 经验年限、T019 政治面貌、T020 专业。

### 2. 岗位匹配（match_service）

- **硬条件一票否决**：地区、方向为多值集合，岗位取值落在任一意向即通过，否则淘汰；出差按等级（无=0 < 偶尔=1 < 频繁=2）比较，岗位等级不能超过用户上限；岗位出差未知则不淘汰。
- **软偏好打分**：有序档位（如低/中/高）按档位距离计分——同档 +2、相邻 +1、隔两档 +0；类目枚举（如工作内容类型 T012）相等才加分；岗位标签缺失按未知，不扣分。
- **资格参考只提示、不剔除**：学历/经验/政治面貌/专业仅在结果中对照说明，不作为淘汰条件。
- 结果按软偏好总分降序，默认返回前 10 条。

### 3. AI 咨询（ai_service）

- 只能依据岗位专属资料 + `ALL` 通用规则讲解，不引入资料外信息；
- 资料未提及的具体年薪、编制待遇、晋升概率、竞争比等，一律回答"资料未提供"，**不编造、不承诺**；
- 每次给 1–2 个追问，优先围绕用户**尚未明确**的关键偏好缺口，结合岗位特点提出。

### 4. 规划报告（report_service）

报告固定包含五块：意向标签、推荐岗位清单、匹配依据、待确认问题、后续建议。

## 六、接口清单

| 方法 | 路径 | 说明 | 主要入参 |
| --- | --- | --- | --- |
| POST | `/api/chat` | 提交一轮对话，抽取/覆盖偏好并返回当前偏好 | body：`session_id`、`text` |
| GET | `/api/preferences/{session_id}` | 查询某会话已识别的偏好标签 | path：`session_id` |
| GET | `/api/match/{session_id}` | 按当前偏好匹配岗位并排序 | path：`session_id` |
| GET | `/api/report/{session_id}` | 生成五块结构的规划报告 | path：`session_id` |
| GET | `/api/job/{job_id}/explain` | 岗位讲解 + 追问（可选带会话，追问结合未明确偏好） | path：`job_id`；query：`session_id`（可选） |
| POST | `/api/jobs` | 新增岗位，主键重复返回 409 | body：`JobCreate` |
| GET | `/api/jobs` | 岗位列表，可按城市/方向/标签筛选 | query：`city`、`direction`、`tag_id`、`tag_value` |
| GET | `/api/jobs/{job_id}` | 查询单个岗位详情（主数据 + 标签列表） | path：`job_id`；不存在返回 404 |
| PUT | `/api/jobs/{job_id}` | 修改岗位（只更新请求中实际传的字段，主键不可改） | path：`job_id`；body：`JobUpdate` |

## 七、当前简化取舍与扩展方向

### 已做的简化

- 当前为单机 MySQL 演示，未做主从读写分离、分库分表与连接池调优；
- 知识库为结构化表直接检索，未接入向量库做语义召回；
- 软偏好按档位距离打分，未做权重学习/个性化加权；
- 标签抽取正确性主要靠 prompt 约束，未加独立校验模型；
- 多意向标签以 `|` 分隔存在单字段内，未拆成"会话-标签-取值"关联子表。

### 可扩展方向（答辩参考）

- **数据规模**：对地区、方向、出差等硬条件建复合索引；硬条件索引过滤后软分下沉到 SQL/宽表计算；引入 pgvector/ES/Chroma 做语义召回，加缓存、读写分离与增量 ETL，规模再大可分库分表。
- **语音/多轮入口**：接入 ASR（Whisper 或实时流）把语音转写后送 `/api/chat`；用 WebSocket/SSE 流式回写偏好；补方言口语纠错与人名词典。
- **结果可解释性**：为每条推荐固化"命中理由 + 资格参考"依据，支持用户调整偏好后一键重匹配。

## 八、备注

- `测试数据.xlsx` 及库内岗位均为模拟数据，不代表真实岗位；
- 演示用大模型 Key 属敏感信息，正式提交/分享前请到服务商后台重置轮换；`.env` 已在 `.gitignore` 中忽略，不要提交到仓库。
