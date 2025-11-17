# RIP 协议仿真(本项目由GPT5.1-Codex倾力支持)

可交互的 RIP（Routing Information Protocol）仿真工具，涵盖距离向量算法、Split Horizon / Poison Reverse、触发更新、路由超时与垃圾回收等核心要素，并提供中文界面、图形拓扑与事件日志。

---

## 功能亮点
- ✅ **RIP 算法**：距离向量更新（度量上限 16）、周期更新 + 触发更新、Split Horizon / Poison Reverse、超时与 GC 自动处理。
- ✅ **可视化 UI（PySide6）**：QGraphicsView 绘制拓扑，QTableView 展示路由表与事件日志，Matplotlib 时间轴实时显示收敛进度。
- ✅ **参数可调**：控制面板中可切换协议选项、调整更新/超时/GC 间隔，随时重置。
- ✅ **数据导出**：一键导出当前路由表（CSV/JSON）与事件日志（JSON），方便课件/报告引用。
- ✅ **拓扑管理**：内置 ≥6 节点示例；支持从 JSON 导入自定义拓扑。
- ✅ **链路故障注入**：图形界面内可选择任意链路，模拟断开/恢复并触发 RIP 重新收敛。

---

## 环境依赖
- Python 3.10+
- 需要的第三方包：`PySide6`, `networkx`, `matplotlib`, `pydantic`,` openpyxl`

安装示例：

```bash
conda create -n RIP python=3.10
conda activate RIP
pip install -r requirements.txt
```

---

## 快速启动
```bash
python ui/app_pyside.py
```

首次运行会显示静态拓扑，点击工具栏中的 **“开始”** 即可驱动模拟；“暂停”“单步”“重置”用于调试；“载入示例拓扑”与“从 JSON 导入拓扑”分别加载默认案例或自定义 `data/*.json`。

---

## 界面操作指南
- **顶部菜单**
  - 载入示例拓扑/从 JSON 导入拓扑：切换网络结构
  - 导出路由表：生成 all_routes.xlsx（每个 Sheet = 一个路由器）；导出事件日志：保存 JSON 日志
- **左侧拓扑区**
  - QGraphicsView 拓扑实时显示链路状态（绿色=可用、红色虚线=断链），节点颜色标记最近更新
  - 拓扑下方彩色按钮（开始/暂停/单步/重置）控制模拟节奏
  - 底部“路由收敛进度”曲线展示 Tick 与稳定路由器数量
- **右侧面板**
  - 协议参数调整：Split Horizon / Poison Reverse / 触发更新以及周期/超时/GC 旋钮居中排布
  - 链路故障注入：点击任意链路按钮，再用红/绿按钮断开或恢复，并即时记录事件
  - 查看路由器：一排路由器按钮切换当前路由表视图；下面的表格显示路由条目和事件日志

调整参数或导入新拓扑会自动重建模拟环境；“重置”也会清空当前事件记录。


---

## 数据导出
- **路由表**：工具栏 “导出路由表” 选择 CSV
- **事件日志**：工具栏 “导出事件日志” 生成 JSON（时间戳、路由器、级别、描述）。
- 也可以直接调用 `rip_sim/core/exporter.py` 中的 `export_router_table_csv/json`、`export_event_log`。

---

## 自定义拓扑与图标
- 示例拓扑：`rip_sim/data/sample_topology.json`
- JSON 结构：

```json
{
  "routers": ["A", "B", ...],
  "links": [
    { "u": "A", "v": "B", "cost": 2, "enabled": true }
  ]
}
```

- 图标路径由 `ROUTER_ICON_PATH = "assets/router.png"` 控制（参见 `rip_sim/ui/palette.py`）。如需替换只需把同名 PNG 放到 `rip_sim/assets/`，或修改常量指向新的资源。

---

## 目录结构
```
rip_sim/
  core/
    models.py             # 路由/链路/RIP 数据模型
    rip_engine.py         # RIP 逻辑：DV 更新、Split/Poison、超时/GC、事件记录
    simulator.py          # tick 驱动 & 周期/触发更新调度
    topology.py           # 拓扑加载与示例
    exporter.py           # 路由表/事件日志导出
  ui/
    app_pyside.py         # 主程序：PySide6 中文界面
    palette.py            # 统一配色与字体
    widgets/              # 拓扑视图、控制面板、表格模型、时间轴
  assets/router.png       # 路由器图标（可更换）
  data/
    original_sample.json  # 初始化路由拓扑
    sample_10.json        # 10路由拓扑
```