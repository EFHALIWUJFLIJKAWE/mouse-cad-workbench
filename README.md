# 鼠标模型转换与底壳减重

这个仓库收录两套流程。一套把已有的扫描件或三角网格转换成 STL、3MF 和正投影视图，另一套对已有鼠标底壳做加强筋布局、贯穿开窗和网格复核。

## 环境

在仓库根目录运行这些命令。脚本已在 Windows、Python 3.12 下验证。转换 STL 和 3MF 不依赖切片软件。雷柏 VT3s 的渲染脚本会调用 Windows PowerShell 编译 C# 光栅器，中文标注使用 Windows 自带的微软雅黑。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$py = '.\.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force inputs,work,outputs | Out-Null
```

下文的输入、缓存和生成文件均从仓库根目录定位。

## 模型转换

可以先用仓库里的四面体示例跑通单文件转换，再把输入换成自己的网格。

```powershell
& $py -X utf8 conversion/convert_mouse_3mf.py examples/tetrahedron.obj outputs/tetrahedron.3mf
& $py -X utf8 conversion/convert_vt3s.py examples/tetrahedron.obj outputs/tetrahedron.stl
```

- **3MF** 支持本项目用到的 GLB、三角面 OBJ 和 STL。脚本应用场景节点的变换，逐部件写入网格，再用 lib3mf 读回顶点数、三角面数和贴图数量，并检查 ZIP 容器。带贴图的源文件应保留其关联的材质和贴图文件。输出单位为毫米。对最长边介于 0.08–0.25 的 GLB，脚本沿用这批扫描件的米转毫米规则并乘以 1,000。其他输入沿用输入坐标，导入切片器时应复核尺寸。
- **STL** 脚本将 OBJ 三角面写入二进制 STL，保留坐标和面顺序。STL 只承载几何，导入雷柏 VT3s 时手动选择毫米。该扫描件导出后为 1,348,182 个三角面。
- **VT3s 三视图** 将有权使用的原始 `0814-3.obj` 放入 `inputs/vt3s/`，运行 `& $py -X utf8 conversion/draw_vt3s_views.py`。合图包含同一比例的主视、左视和俯视，USB 接口一端为正面。运行 `& $py -X utf8 conversion/export_vt3s_panels.py` 可另外输出三张 1440 × 1080 PNG。对齐方向按这份扫描网格设定。
- **批量 3MF** 使用 `conversion/batch_mouse_3mf.py` 按品牌整理和命名。把 GLB/STL 分别放入 `work/mouse-originals/Logitech/` 和 `work/mouse-originals/Razer/`。脚本内还列出了三个自带材质的 OBJ 归档路径和一份由 STEP 预先网格化的 STL。对原始批次，保留代码中的目录和名称后运行 `& $py -X utf8 conversion/batch_mouse_3mf.py`，再运行 `& $py -X utf8 conversion/verify_mouse_3mf.py`。新输入可直接用单文件命令，或者更新批处理中的任务列表。

原始批次验收为 **121 个 3MF**，罗技 71 个、雷蛇 50 个，其中 **96 个**的嵌入贴图与源文件逐字节一致。型号和版本见 [转换清单](conversion/model-index.md)。扫描件来自 WEST LAB 西城工作室整理的鼠标模具公益项目，感谢西城工作室和原扫描贡献者。[WEST LAB 鼠标模具公益项目](http://mousestore.org/archives/shu-biao-mo-ju-gong-yi-xiang-mu-bang-nin-zhao-dao-gua-he-nin-de-shu-biao)

## 底壳减重

| 底壳 | 开窗及加强 | 原始体积 | 改后体积 | 同材料理论减重 |
| --- | --- | ---: | ---: | ---: |
| VY1 Pro 3395 X 筋版 | 8 个圆角贯穿窗，主斜筋标称 4.2 mm，尾部纵筋 3.4 mm | 6.571 cm³ | 5.566 cm³ | 15.3% |
| VY1 Pro 3395 骨架版 | 两条纵梁、三条横梁、12 个镜像窗 | 6.571 cm³ | 2.974 cm³ | 54.7% |
| VT1 骨架版 | 两条纵梁、三条横梁、12 个镜像窗 | 5.861 cm³ | 2.643 cm³ | 54.9% |

X 筋版保留合壳螺丝柱、PCB 支撑、传感器座、卡扣和前后脚贴区。VY1 Pro 骨架版保留脚贴区、5 个合壳柱和 5 个主板柱，去除传感器座、按键座和部分凸台。VT1 骨架版保留前后脚贴槽、六角孔、5 个合壳柱和 4 个主板柱，后部抬高平台改为窄梁和短柱脚。

底壳脚本按对应原网格的毫米坐标和放置方向标定。准备有权使用的原网格，依次放入 `inputs/VY1PRO-INTERNET_BAR_BOTTOM_3395.stl` 与 `inputs/VT1-bottom.stl`，然后在仓库根目录运行以下命令。

```powershell
$env:MPLBACKEND = 'Agg'
& $py -X utf8 lightweighting/lighten.py
& $py -X utf8 lightweighting/verify_delivery.py
& $py -X utf8 lightweighting/skeleton_map.py
& $py -X utf8 lightweighting/skeleton.py
& $py -X utf8 lightweighting/verify_skeleton.py
& $py -X utf8 lightweighting/vt1_map.py
& $py -X utf8 lightweighting/vt1_skeleton.py
& $py -X utf8 lightweighting/verify_vt1.py
```

VY1 Pro 流程先修补重复顶点和小孔，VT1 使用 MeshFix 修补原始网格。后续提取脚贴轮廓与高度图，用布尔差集开窗并保留关键安装区。脚本会将中间数据放在 `work/`，将三个 STL 写入 `outputs/`。VT1 流程也会读取 VY1 Pro 流程写出的参考脚贴轮廓，因此需先执行前面的步骤。处理另一版底壳前，应从脚贴区、螺丝孔和外壳中心线重新校准坐标。

对应的导出网格按单一闭合实体复核。表中的减重来自修补基准与最终网格的体积差。0.4 mm 喷嘴、0.2 mm 层高的 FDM 检查发现局部薄壁，VT1 还存在局部薄底板。实物装配、螺丝柱寿命和抗扭强度仍需打样验证，骨架版装配前还需复核传感器和按键的定位方式。

## 许可与来源

仓库代码、工作说明和四面体示例采用 [MIT 许可证](LICENSE)。各品牌原网格、扫描、纹理及其转换文件遵循原权利人的授权。表内的型号仅用于标识对应的输入。
