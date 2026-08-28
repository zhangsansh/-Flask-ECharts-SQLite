# 房屋数据分析可视化及房价预测系统

> 基于 **Python Flask + ECharts + SQLite** 的房屋数据分析可视化大屏与房价预测平台  
> 支持世界地图四级钻取、区域数据自动生成与图表联动、豆包风格登录与用户权限管理

---

## 目录

1. [项目概述](#一项目概述)  
2. [功能介绍](#二功能介绍)  
3. [技术架构](#三技术架构)  
4. [Python 算法与模型](#四python-算法与模型)  
5. [环境与安装](#五环境与安装)  
6. [启动与访问](#六启动与访问)  
7. [操作流程](#七操作流程)  
8. [演示账号](#八演示账号)  
9. [目录结构](#九目录结构)  
10. [数据库设计](#十数据库设计)  
11. [页面与 API 一览](#十一页面与-api-一览)  
12. [权限说明](#十二权限说明)  
13. [注意事项](#十三注意事项)

---

## 一、项目概述

本系统面向房屋/房价数据分析场景，将 **数据存储、用户登录、权限管控、地理可视化、统计分析、机器学习房价预测** 整合为一套可运行的 Web 应用。

核心目标：

- 用 **SQLite 数据表** 持久化用户、房源、地图区域、权限与系统配置  
- 提供 **豆包风格** 登录页与用户/权限管理界面  
- 以 **ECharts 全屏地图大屏** 展示全球到街道的多级房产与拥堵信息  
- 支持 **手动参数 + 图片辅助** 的房价预测  
- 管理员可进行数据导入导出、主题样式与数据库连接配置  

---

## 二、功能介绍

### 2.1 用户登录

- 豆包风格左右分栏登录页（圆角卡片、蓝紫主色）  
- 支持 **用户名登录** / **手机号登录**  
- **图形验证码**（点击图片刷新）  
- Session 会话保持；`admin` 为 **超级管理员**（拥有全部权限）  

### 2.2 用户管理与权限

| 页面     | 路径           | 说明                                         |
| -------- | -------------- | -------------------------------------------- |
| 用户列表 | `/users`       | 表格形式增删改查用户（SQLite `users` 表）    |
| 用户权限 | `/user-manage` | 豆包风格权限中心：勾选功能权限、套用角色模板 |

可配置权限包括：可视化大屏、图表中心、房价预测、数据管理/导入/导出、用户管理、系统设置、主题样式等。

### 2.3 可视化大屏（含世界地图）

路径：`/dashboard`（`/map` 已合并并跳转至此）

- 中央全屏可交互地图  
- 四周半透明 ECharts 卡片（KPI、均价排行、物业类型、拥堵与单价、年份趋势）  
- **四级钻取**：  
  1. 一级：世界地图  
  2. 二级：国家完整省级地图  
  3. 三级：省内地市（直辖市为区县）完整地图  
  4. 四级：市区县完整地图 → 街道拥堵着色（绿/黄/红）  
- 下钻时自动同步 GeoJSON 子区域、生成房源样本，并刷新 KPI 与侧边图表  

### 2.4 图表中心

路径：`/charts`、`/charts/1`～`/charts/4`

多分页展示多种 ECharts 图表，例如：堆叠面积、凹凸图、动态排序折线/柱状、瀑布图、主题河流、热力日历、相关矩阵、径向树、关系图、平行坐标、仪表盘、三维柱/散点等。

### 2.5 房价预测

路径：`/prediction`

- 滑条调节：面积、居室、楼层、建成年份、拥堵指数 + 城市选择  
- 上传楼盘/户型图片进行辅助预测  
- 结果以数值与仪表盘展示，并写入预测日志表  

### 2.6 数据与系统管理

- **数据管理**：房源 CRUD、CSV 导入/导出（深色表格，可滚动）  
- **系统设置**：数据库连接参数配置（当前运行默认 SQLite）  
- **主题样式**：背景、强调色、字体、地图/图表主题可预览保存  

---

## 三、技术架构

### 3.1 总体架构

```
浏览器 (HTML/CSS/JS + ECharts)
        │  HTTP / JSON
        ▼
Flask 应用 (app.py 路由 + 权限校验)
        │
        ├─ database.py  ──► SQLite (data/housing.db)
        ├─ predictor.py ──► scikit-learn 回归模型
        └─ captcha_util.py ──► Pillow 验证码
```

### 3.2 技术栈一览

| 层级       | 技术                             | 用途                                  |
| ---------- | -------------------------------- | ------------------------------------- |
| 后端框架   | **Flask**                        | Web 路由、模板渲染、Session、REST API |
| WSGI 工具  | Werkzeug                         | 密码哈希、安全文件名、开发服务器      |
| 数据库     | **SQLite**                       | 轻量本地库，表结构存储全部业务数据    |
| 前端可视化 | **ECharts 5** + **ECharts-GL**   | 二维/三维图表、地图 Geo               |
| 地图数据   | world.json、阿里云 DataV GeoJSON | 世界/省/市/区行政区边界               |
| 数值计算   | NumPy                            | 特征矩阵、图片像素统计                |
| 数据处理   | Pandas / openpyxl                | 表格数据处理扩展                      |
| 机器学习   | **scikit-learn**                 | 房价回归预测                          |
| 图像处理   | **Pillow**                       | 验证码生成、预测图片读取              |
| 前端样式   | 自定义 CSS                       | 大屏深色主题 + 豆包风登录/用户管理    |
| 模板引擎   | Jinja2                           | Flask 内置模板                        |

### 3.3 基础框架说明

本系统以 **Flask 微框架** 为核心：

- 不强制使用重量级 ORM；数据访问封装在 `database.py`（sqlite3）  
- 页面采用 **服务端渲染模板 + 前端 JS 调 API** 混合模式  
- 鉴权基于 **Session**（登录写入 `user_id` / `role` / `permissions`）  
- 权限装饰器：`login_required`、`role_required`、`permission_required`  
- `admin` 角色作为超级管理员，接口层默认放行全部功能  

---

## 四、Python 算法与模型

### 4.1 房价预测：梯度提升回归（Gradient Boosting）

实现文件：`predictor.py`

**算法**：`sklearn.ensemble.GradientBoostingRegressor`  
这是一种 **集成学习 / 提升树（Boosting）** 回归算法：通过多棵决策树串行拟合残差，逐步降低预测误差。

**特征（X）**：

| 特征           | 说明                               |
| -------------- | ---------------------------------- |
| area           | 建筑面积（㎡）                     |
| rooms          | 居室数量                           |
| floor          | 楼层                               |
| build_year     | 建成年份                           |
| city（编码后） | 城市类别，经 `LabelEncoder` 转数值 |
| congestion     | 拥堵指数 0～100                    |

**标签（y）**：房源总价 `price`

**训练策略**：

1. 从 SQLite `housing_data` 读取历史样本  
2. 样本数 ≥ 10 时训练 GradientBoosting（默认约 80 棵树、`max_depth=3`）  
3. 样本不足或训练失败时，回退到 **启发式公式**（按面积、年份、居室、楼层、拥堵加权估算）  

**图片辅助预测**：

1. 用 Pillow 读取上传图并缩放到 64×64  
2. 计算平均亮度 → 推断拥堵指数  
3. 根据 RGB 暖色倾向微调价格系数  
4. 再调用上述回归/启发式模型得到最终预测  

### 4.2 验证码生成

实现文件：`captcha_util.py`

- 随机字符（排除易混淆字符）  
- Pillow 绘制文字、干扰线与噪点  
- 轻度平滑滤波后输出 PNG  

### 4.3 地图区域数据生成

实现文件：`database.py` 中 `sync_children_from_features` 等

- 根据前端 GeoJSON 要素（名称、adcode、中心点）同步子行政区  
- 使用 **稳定哈希种子** 为每个区域生成均价、拥堵、房源量（可复现）  
- 区县层自动生成街道节点；并可插入示例房源行  

### 4.4 区域统计聚合

实现文件：`region_stats`

- 按当前钻取地区过滤房源表（省/市/区/街道模糊匹配）  
- 聚合均价、物业类型结构、建成年份趋势、拥堵排行  
- 无足够房源时，基于子区域表与种子规则补齐图表数据，保证大屏图表可刷新  

### 4.5 密码安全

- 使用 Werkzeug `generate_password_hash` / `check_password_hash`  
- 哈希算法由 Werkzeug 默认方案管理（非明文存储）  

---

## 五、环境与安装

### 5.1 环境要求

- 操作系统：Windows / macOS / Linux  
- Python：**3.9+**（推荐 3.10 / 3.12）  
- 网络：首次加载 ECharts CDN 与行政区 GeoJSON 需可访问外网  

### 5.2 安装依赖

```bash
cd python7

# Windows 推荐
py -3 -m pip install -r requirements.txt

# 或
pip install -r requirements.txt
```

主要依赖：`Flask`、`Werkzeug`、`Pillow`、`numpy`、`pandas`、`scikit-learn`、`openpyxl` 等（详见 `requirements.txt`）。

---

## 六、启动与访问

```bash
cd python7
py -3 app.py
# 或：python app.py
```

浏览器访问：

```
http://127.0.0.1:5000
```

首次启动会自动：

1. 创建 `data/`、`static/uploads/`  
2. 初始化 SQLite 表与演示用户  
3. 写入示例房源、地图区域、权限字典  

---

## 七、操作流程

### 7.1 登录流程

1. 打开 `http://127.0.0.1:5000`，进入豆包风格登录页  
2. 选择「账号登录」或「手机号登录」  
3. 输入账号/手机号、密码、验证码（可点击验证码图片刷新）  
4. 登录成功 → 进入可视化大屏  

建议使用超级管理员：`admin` / `admin123`  

### 7.2 可视化大屏操作

1. 查看中央世界地图与四周统计卡片  
2. **点击国家** → 进入二级省级完整地图，侧边图表切换为该国数据  
3. **点击省份** → 进入三级地市/区县地图，图表继续联动  
4. **点击城市** → 进入四级区县地图  
5. **点击区县** → 查看街道拥堵态势（颜色表示拥堵程度）  
6. 使用顶部面包屑可逐级返回  

### 7.3 图表中心

1. 顶部导航进入「图表中心」  
2. 切换分页 1～4，浏览不同类型 ECharts 图表  

### 7.4 房价预测

1. 进入「房价预测」  
2. 拖动滑条设置面积、居室、楼层、年份、拥堵，选择城市  
3. 点击「开始预测」查看总价/单价  
4. （可选）上传图片 →「图片辅助预测」  

### 7.5 用户与权限管理（管理员）

1. 进入「用户列表」：表格新增/编辑/启停/删除用户  
2. 进入「用户权限」：  
   - 左侧选择用户  
   - 勾选功能权限，或「套用角色默认权限」  
   - 保存写入 SQLite  
3. `admin` 为超级管理员，始终拥有全部权限  

### 7.6 数据管理

1. 进入「数据管理」  
2. 可新增房源、删除记录  
3. 导出 CSV / 导入 CSV  

### 7.7 系统设置与主题

1. 「系统设置」：配置数据库连接信息（落库备查，当前默认 SQLite）  
2. 「主题样式」：调整颜色、字体、地图主题并保存  

---

## 八、演示账号

| 用户名  | 密码       | 手机号      | 角色       | 说明             |
| ------- | ---------- | ----------- | ---------- | ---------------- |
| admin   | admin123   | 13800000000 | 超级管理员 | 全部菜单与权限   |
| analyst | analyst123 | 13900000001 | 分析员     | 数据/预测/主题等 |
| viewer  | viewer123  | 13700000002 | 访客       | 大屏/图表/预测   |

---

## 九、目录结构

```
python7/
├── app.py                 # Flask 主程序：路由、鉴权、API
├── config.py              # 配置（密钥、库路径、默认主题）
├── database.py            # SQLite 访问、权限、地图同步、统计
├── captcha_util.py        # 图形验证码
├── predictor.py           # 房价预测（GBDT + 启发式 + 图片）
├── requirements.txt       # Python 依赖
├── README.md              # 本说明文档
├── data/
│   └── housing.db         # SQLite 数据库（运行后生成）
├── static/
│   ├── css/main.css       # 全局与豆包风格样式
│   ├── js/
│   │   ├── common.js      # 公共图表/主题工具
│   │   ├── dashboard.js   # 大屏地图钻取与图表联动
│   │   └── charts.js      # 图表中心渲染
│   └── uploads/           # 预测图片上传目录
└── templates/
    ├── base.html          # 基础布局
    ├── macros.html        # 顶栏/底栏（全部导航按钮）
    ├── login.html         # 豆包风格登录
    ├── dashboard.html     # 可视化大屏
    ├── charts.html        # 图表中心
    ├── prediction.html    # 房价预测
    ├── data.html          # 数据管理
    ├── users.html         # 用户列表
    ├── user_manage.html   # 用户权限中心
    ├── settings.html      # 系统设置
    └── theme.html         # 主题样式
```

---

## 十、数据库设计

数据库文件：`data/housing.db`（SQLite）

| 表名               | 说明                                         |
| ------------------ | -------------------------------------------- |
| `users`            | 用户账号、手机、角色、密码哈希、启停状态     |
| `permissions`      | 权限字典（编码、名称、分类）                 |
| `user_permissions` | 用户-权限多对多关联                          |
| `housing_data`     | 房源明细（地区、面积、房价、拥堵等）         |
| `map_regions`      | 地图行政区/街道（含 adcode、层级、统计字段） |
| `theme_settings`   | 全站主题样式                                 |
| `db_config`        | 数据库连接配置                               |
| `prediction_logs`  | 房价预测历史                                 |
| `system_settings`  | 系统键值配置                                 |

地图层级：`country` → `province` → `city` → `district` → `street`。

---

## 十一、页面与 API 一览

### 11.1 主要页面

| 路径           | 功能       |
| -------------- | ---------- |
| `/login`       | 登录       |
| `/dashboard`   | 可视化大屏 |
| `/charts`      | 图表中心   |
| `/prediction`  | 房价预测   |
| `/data`        | 数据管理   |
| `/users`       | 用户列表   |
| `/user-manage` | 用户权限   |
| `/settings`    | 系统设置   |
| `/theme`       | 主题样式   |

### 11.2 常用 API

| 方法     | 路径                          | 说明                     |
| -------- | ----------------------------- | ------------------------ |
| POST     | `/login`                      | 登录提交                 |
| GET      | `/captcha`                    | 验证码图片               |
| GET      | `/api/map/regions`            | 区域列表                 |
| POST     | `/api/map/sync`               | 同步子区域并生成数据     |
| GET      | `/api/map/stats/<code>`       | 地区统计（驱动大屏图表） |
| GET/POST | `/api/users`                  | 用户列表/新增            |
| PUT      | `/api/users/<id>/permissions` | 更新用户权限             |
| GET/POST | `/api/housing`                | 房源查询/新增            |
| GET      | `/api/housing/export`         | 导出 CSV                 |
| POST     | `/api/housing/import`         | 导入 CSV                 |
| POST     | `/api/predict`                | 参数预测                 |
| POST     | `/api/predict/image`          | 图片辅助预测             |

---

## 十二、权限说明

系统内置权限码（节选）：

| 权限码                        | 名称        |
| ----------------------------- | ----------- |
| `dashboard_view`              | 可视化大屏  |
| `charts_view`                 | 图表中心    |
| `prediction_use`              | 房价预测    |
| `data_manage`                 | 数据管理    |
| `data_import` / `data_export` | 导入 / 导出 |
| `user_manage`                 | 用户管理    |
| `settings_manage`             | 系统设置    |
| `theme_manage`                | 主题样式    |

- **admin（超级管理员）**：全部权限，登录时强制同步，不可被削减  
- **analyst / viewer**：按角色模板分配默认权限，可在「用户权限」页单独调整  
- 顶部导航对所有登录用户 **显示全部按钮**；无权限访问受限页面时会提示权限不足  

---

## 十三、注意事项

1. 开发服务器仅用于本地演示：`py -3 app.py`；生产环境请使用 gunicorn/uwsgi 等并修改 `SECRET_KEY`。  
2. 默认账号请在上线前修改密码。  
3. 中国省市区地图依赖在线 GeoJSON；离线或网络受限时可能退化为示意定位图。  
4. 房价预测结果仅供演示，不构成真实置业建议。  
5. 若页面样式/导航未更新，请使用 **Ctrl+F5** 强制刷新浏览器缓存。  
6. Windows 若 `python` 不可用，请统一使用 `py -3` 命令。  

---

## 快速命令备忘

```bash
# 安装
py -3 -m pip install -r requirements.txt

# 启动
py -3 app.py

# 访问
# http://127.0.0.1:5000
# 账号 admin / admin123
```

---

**许可证声明**：本项目用于学习与演示；地图边界数据来自第三方公开服务，预测模型为教学演示用途。

<img width="2522" height="1404" alt="屏幕截图 2026-08-28 211743" src="https://github.com/user-attachments/assets/9ee9fffe-8391-457a-8fc6-7bc5185f6484" />
<img width="2527" height="1383" alt="屏幕截图 2026-08-28 211455" src="https://github.com/user-attachments/assets/57b6e513-57fa-4d53-bf1d-1fa4600c6b3e" />
<img width="2524" height="1356" alt="屏幕截图 2026-08-28 211451" src="https://github.com/user-attachments/assets/3688d277-4343-4b0c-bea0-f4aa2c7e7379" />
<img width="2526" height="1381" alt="屏幕截图 2026-08-28 211446" src="https://github.com/user-attachments/assets/57349665-6b2a-413f-82ec-22646372676a" />
<img width="2515" height="1367" alt="屏幕截图 2026-08-28 211440" src="https://github.com/user-attachments/assets/7b6e2631-65e5-4b1b-9139-c67eba87a138" />
<img width="2524" height="1384" alt="屏幕截图 2026-08-28 211435" src="https://github.com/user-attachments/assets/d94b32b3-ba9a-48cd-8d25-69b1b6e6f738" />
<img width="2547" height="1381" alt="屏幕截图 2026-08-28 211431" src="https://github.com/user-attachments/assets/30f98716-1c49-4b74-9fe5-2888b2aec15a" />
<img width="2499" height="1385" alt="屏幕截图 2026-08-28 211426" src="https://github.com/user-attachments/assets/ef33502c-8abe-4e9d-90f7-79f85246ad82" />
<img width="2533" height="1376" alt="屏幕截图 2026-08-28 211417" src="https://github.com/user-attachments/assets/bb769dd2-8e8d-4434-bcc8-0f9f214b549e" />
<img width="2514" height="1377" alt="屏幕截图 2026-08-28 211412" src="https://github.com/user-attachments/assets/878c8b65-45f1-4fcd-a399-1d5bda749db5" />
<img width="2544" height="1378" alt="屏幕截图 2026-08-28 211407" src="https://github.com/user-attachments/assets/be1aa5fc-b73a-4993-a954-a37dd68bdc87" />
<img width="2549" height="1392" alt="屏幕截图 2026-08-28 211403" src="https://github.com/user-attachments/assets/15ae554b-a03d-4da9-9181-7a622d14b646" />
<img width="2523" height="1361" alt="屏幕截图 2026-08-28 211355" src="https://github.com/user-attachments/assets/4eb1c3d4-2c9d-494a-8b62-4b613ccb7b33" />
<img width="2528" height="1372" alt="屏幕截图 2026-08-28 211349" src="https://github.com/user-attachments/assets/ea005b79-2796-4e3f-ba3e-720974e74ff6" />
<img width="2528" height="1378" alt="屏幕截图 2026-08-28 211342" src="https://github.com/user-attachments/assets/f8bf5cf7-6126-4cd4-b3e3-9532015391e7" />
<img width="1359" height="620" alt="屏幕截图 2026-08-28 205245" src="https://github.com/user-attachments/assets/89cdb50a-027b-4a3e-b103-453334a4acc8" />


