# 心盾智警 Streamlit 前端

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

## ReAct 临床智能体

智能体采用“一个 ReAct Agent + 四个只读工具”的精简架构，支持全队列和单患者两种范围：

- get_patient_timeline：读取单患者相对时间轴
- extract_clinical_features：读取单患者重点结构化特征；全队列模式返回分组统计与特征覆盖
- calculate_risk：读取透明数据复核优先级；全队列模式返回结局分布与重点记录，不生成预测概率
- knowledge_search：检索本地审核知识和安全边界

未配置百炼 API Key 时，页面使用本地确定性工具；配置后切换到百炼 ReAct。无论是否连接模型，原始直接标识和自由文本都不会进入模型上下文。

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
BAILIAN_MODEL = "qwen-plus"
PATIENT_ID_SALT = "替换为随机长字符串"
PATIENT_DB_PATH = "patient_data.db"
APP_ACCESS_PASSWORD = "替换为强访问密码"
~~~

不要将 .streamlit/secrets.toml、数据库或原始 Excel 提交到公开仓库。云端部署时数据库需通过受控的私有存储或部署环境提供；由于 patient_data.db 默认被忽略，直接上传当前公开仓库不会携带数据库。

配置 `APP_ACCESS_PASSWORD` 后，网站会在读取数据库前显示共享密码登录页；未配置时仅适合本机运行。共享密码保护不能替代正式的医院身份认证和权限审计。

## 安全边界

该项目是回顾性数据与协作流程演示，不是已验证的实时临床预警系统。当前未接入经过验证的预测模型，不能根据页面结果作出诊断、治疗、剂量或手术决定。
