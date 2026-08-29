# 智能心盾

面向急性心肌梗死患者的心脏破裂回顾性数据复核与临床协作演示平台。

## 当前数据架构

项目已由固定静态数据切换为运行时 SQLite 读取：

- 默认数据库：项目根目录 patient_data.db
- 数据表：break_data、nonbreak_data
- 当前数据库记录：心脏破裂组 2,303 条，非破裂组 61,327 条
- 页面每次运行时通过只读连接查询数据库；数据库文件变化后自动重建患者展示编号索引
- 两份 Excel 保留为原始交付参考，不参与网页运行时读取

数据库中的 label 是回顾性队列结局，不是预测模型输出。当前页面不再展示虚构风险概率或风险上升幅度，而是展示：

- 回顾性队列标签
- 透明规则识别的结构化复核信号
- 年龄、性别、LVEF、生命体征
- 肌钙蛋白、D-二聚体、BNP/NT-proBNP、肌酐、血红蛋白、白细胞、CRP 等数据库实际检验字段
- 数据缺失、相对时间轴和结构化交班摘要

## 隐私处理

- regno、admno 不进入前端，也不发送给百炼模型。
- 患者使用 HMAC 生成的 XD-XXXXXXXXXX 展示编号。
- 绝对日期转换为相对 15 天窗口时间。
- 自由文本病程不进入前端；仅显示经过长度限制和标识清理的结构化摘要。
- SQLite 和 Excel 默认被 .gitignore 排除，请勿直接上传到公开 GitHub 仓库。

正式部署前建议在 .streamlit/secrets.toml 中配置随机盐：

~~~toml
PATIENT_ID_SALT = "请替换为足够长的随机字符串"
PATIENT_DB_PATH = "patient_data.db"
APP_ACCESS_PASSWORD = "设置教师或项目组共享的访问密码"
~~~

## 临床辅助研判

辅助诊断模块通过三项只读能力核对事实与生成预测：

- get_patient_current_symptoms：只使用当前预测截点前的记录，按近0～1天、2天前、3～14天前三个过去观察窗整理症状、生命体征、检验、影像、再灌注和病程变化
- calculate_risk：使用同一份截点前临床上下文，调用本机心脏破裂预测模型
- knowledge_search：在存在不确定医学知识时获取通用知识说明

宽表数据会先按位置拆分为事件流；时间、项目、数值和单位数量不一致时会标记为 `alignment_mismatch`，不猜测配对关系。确定性去重后可使用 `qwen3.7-plus` 压缩冗余文本；压缩请求默认最多等待12秒且不自动重试，超时或结果未通过证据编号和数字校验时立即回退到固定模板。

原始 regno、admno、绝对日期、回顾性标签和预测截点后结局不会进入模型上下文。启用百炼压缩时，脱敏后的截点前临床文本会发送给百炼模型；未配置或调用失败时只使用本地确定性规则。

## 启动

在项目目录运行：

~~~powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
~~~

浏览器打开 http://localhost:8501。

## 百炼配置

.streamlit/secrets.toml 示例：

~~~toml
DASHSCOPE_API_KEY = "sk-替换为你的真实Key"
BAILIAN_COMPATIBLE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
BAILIAN_MODEL = "qwen3.7-plus"
BAILIAN_CONTEXT_MODEL = "qwen3.7-plus"
CLINICAL_CONTEXT_LLM_ENABLED = "1"
CLINICAL_CONTEXT_TIMEOUT_SECONDS = "12"
KNOWLEDGE_TIMEOUT_SECONDS = "15"
PATIENT_ID_SALT = "替换为随机长字符串"
PATIENT_DB_PATH = "patient_data.db"
APP_ACCESS_PASSWORD = "替换为强访问密码"
~~~

不要将 .streamlit/secrets.toml、数据库或原始 Excel 提交到公开仓库。云端部署时数据库需通过受控的私有存储或部署环境提供；由于 patient_data.db 默认被忽略，直接上传当前公开仓库不会携带数据库。

配置 `APP_ACCESS_PASSWORD` 后，网站会在读取数据库前显示共享密码登录页；未配置时仅适合本机运行。共享密码保护不能替代正式的医院身份认证和权限审计。

## 安全边界

该项目是回顾性数据与协作流程演示，不是已验证的实时临床预警系统。当前未接入经过验证的预测模型，不能根据页面结果作出诊断、治疗、剂量或手术决定。
