# 非遗手工艺传承工作台

手工艺传承人、学徒和技艺保护专员共同管理技艺图谱、传承档案与作品认证，确保每一项非遗技艺有完整的师徒传承与作品记录。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/exhibit_delivery.py  布展素材预览/交付单/领图/收件/墙面核对接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/exhibit_delivery.py  布展素材交付领域规则（许可、尺寸、安装单、补片）
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 技艺分类 | `craft_category` | 技艺门类 | 门类名称、所属级别、申报批次 |
| 传承人档案 | `artisan` | 传承人 | 姓名、技艺方向、传承谱系 |
| 学徒培养 | `apprentice` | 学徒 | 学徒姓名、拜师日期、学习阶段 |
| 技艺图谱 | `skill_card` | 技艺卡片 | 技艺名称、工艺流程、核心原料 |
| 原材料管理 | `raw_material` | 原料批次 | 原料名称、产地来源、采购日期 |
| 工具器械 | `tooling` | 工具 | 工具名称、制作材质、维护周期 |
| 传习所管理 | `workshop` | 传习所 | 场所名称、所在地区、容纳人数 |
| 培训方案 | `training_plan` | 培训计划 | 课程名称、授课师傅、培训周期 |
| 作品创作 | `creation_work` | 作品 | 作品名称、所用技艺、创作周期 |
| 作品认证 | `authentication` | 认证 | 认证类型、评审专家、认证日期 |
| 展览策划 | `exhibition` | 展览活动 | 展览主题、展出地点、展期起止 |
| 资助经费 | `grant_fund` | 经费申请 | 申请项目、资助来源、获批金额 |
| 田野调查 | `field_survey` | 调查记录 | 调查地点、调查日期、访谈对象 |
| 数字化采集 | `digitization` | 数字资源 | 资源类型、采集设备、分辨率规格 |
| 出版成果 | `publication` | 出版物 | 出版物名称、编著者、出版社 |
| 知识产权 | `ip_right` | 权属登记 | 权利类型、权利人、登记日期 |
| 传承评估 | `evaluation` | 评估报告 | 评估对象、评估周期、评分结果 |
| 濒危抢救 | `emer_rescue` | 抢救项目 | 濒危等级、抢救方案、实施团队 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载真实业务差异并维持36题位容量。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 布展素材交付（展览策划 × 数字化采集）

「布展素材交付」视图（侧栏入口 `/exhibit-delivery`）面向策展布展环节，串联预览、交付、领图、收件与墙面核对：

- **素材预览视图**：按数字资源对「本场展览」的展陈许可和分辨率推导的可展示尺寸，逐条给出小展签/大墙板资格与阻断原因；只够小展签的照片不会被标记为可制作大幅墙面。
- **布展素材交付单**：列入交付的资源必须持有该场展览的展陈许可且原片可交付、尺寸达标；不达标条目退回并注明原因。修复补片重新生成独立单号（`DEL-展览ID-批次`），不覆盖历史交付记录。
- **两种布展安排**：同一展览维护两个方案，逐展位标注当前能否落地（如大墙板原片修复中时该方案暂不可执行）。
- **现场领图安装单**：缺展陈许可或尺寸不够不予出单；同一展位同一用途重复申请（含两名布展员同时提交）只发放一张安装单，其余驳回。第一块小展签只依赖自身许可与尺寸，可独立安装。
- **展位收件与墙面核对**：收件记录实际图版、尺寸、展位与素材编号，随布展记录可复查；墙面核对给出当前建议采用的图版，并列出该展位此前签收的图版与实际尺寸。

后端接口统一挂在 `/api/exhibit-delivery`，领域规则集中在 `app/services/exhibit_delivery.py`，对应测试见 `backend/tests/test_exhibit_delivery.py`。

领域：应用开发
子方向：web前端
