# 北京地铁数据观测台

一个能本地运行的公共交通数据质量与到站估算原型。展示北京地铁全网线路图，默认使用 2 号线**演示列车**；可以导入自己的线路、列车更新文件，也可以配置返回更新数据的 HTTP 地址，由服务端每 60 秒采集一次。

## 启动

需要 Python 3.9 或更新版本。项目仅使用 Python 标准库，不需要安装依赖。

```powershell
python app.py
```

浏览器打开 <http://127.0.0.1:8765> 查看地铁地图；打开 <http://127.0.0.1:8765/health> 查看数据健康度与采集管理。Windows 上双击 `启动项目.bat` 会启动本地服务并在浏览器中直接打开网站；服务已运行时会直接打开网站而不再启动第二个服务。首次运行会在 `data/transit.db` 建立 SQLite 数据库。默认只监听本机 `127.0.0.1`；如需修改端口，设置环境变量 `TRANSIT_PORT`。

## 目前能做什么

- 展示北京地铁全网线路、站序和行政区地图；默认列车观测来自 2 号线演示生成器。站间耗时为演示估值，不是官方运行时刻。
- 每 60 秒生成一组演示列车观测，或每 60 秒采集配置的 JSON / CSV 地址；网页每 60 秒刷新一次状态。
- 按最新有效列车观测、当前北京时间、方向和站间耗时，估算目标车站还有多久到站；超过 120 秒的观测不参与估算。
- 标记过期、重复、乱序、缺字段、线路或站点无法匹配的更新。采集失败也会记录。
- 按线路查看最近 1 小时或 24 小时的数据源健康度、接收成功率、匹配率和异常比例，并查看可切换指标的时间趋势；质量批次保留最近 100,000 条。
- 在本机 SQLite 中只保留最近 10 次车站查看记录；点击记录重新定位线路图。

**重要：**目前没有接入北京地铁官方列车实时位置接口。默认列车是演示数据，页面的 ETA 只能用于验证程序流程，不应用于实际乘车。导入真实数据后，估算质量取决于数据源及其站间耗时。线路图是本地 SVG 示意图，不包含街道地图或商业地图服务。

健康度趋势从此功能启用后的采集批次开始累计；历史异常表没有线路维度和完整批次计数，因此不会伪造历史趋势。演示模式只持续生成 2 号线样本，其他线路在没有导入数据时会显示暂无更新。匹配率按非缺字段记录计算；接收成功率计入采集失败；异常比例按尝试接收的记录数计算。

## 导入数据格式

页面底部可导入 JSON 或 CSV。示例线路在 `data/beijing_line2.json`，示例列车更新在 `data/sample_updates.json`。示例更新的 `observed_at` 使用 `now`，导入时自动替换为服务器当前北京时间；正式数据应传 ISO 8601 时间戳，例如 `2026-09-28T12:30:00+08:00`。

### 线路站点 JSON

```json
{
  "line": {"id": "2", "name": "北京地铁 2 号线", "loop": true},
  "stations": [
    {"id": "station-a", "name": "甲站", "order": 0, "x": 15, "y": 35, "segment_seconds": 150},
    {"id": "station-b", "name": "乙站", "order": 1, "x": 30, "y": 35, "segment_seconds": 140}
  ]
}
```

`x`、`y` 是 0–100 的示意图坐标。也可为**所有站点**提供 `lat`、`lon`，程序会投影到本地 SVG 平面。`segment_seconds` 表示该站到下一站的估算秒数；缺省为 150 秒。CSV 则每行一个站点，列名为 `line_id,line_name,loop,id,name,order,x,y,segment_seconds`，也可把 `x,y` 换成 `lat,lon`。

### 列车更新 JSON

```json
{
  "updates": [
    {
      "train_id": "T01",
      "line_id": "2",
      "direction": 1,
      "current_station": "station-a",
      "next_station": "station-b",
      "observed_at": "now",
      "remaining_seconds": 90
    }
  ]
}
```

`direction` 为 `1` 或 `-1`，对应导入站序的正向或反向；也可以用 `next_arrival_at` 代替 `remaining_seconds`。CSV 列名与 JSON 字段相同。列车更新需要能与已导入的线路和站点 ID 匹配；否则会被标为“无法匹配”。同一列车更早的观测会被标为“乱序”，重复观测会被标为“重复”。

填写“定时采集地址”后，服务端每 60 秒请求该 HTTP/HTTPS URL，期望获得上述**列车更新** JSON 或 CSV。URL 的请求需在本机直接可访问，且不需要登录或自定义认证头。为了保持首版简单，页面只配置一个自动采集地址；线路站点通过文件导入。

## API

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/state` | 线路、站点、最新列车、质量记录与采集状态 |
| GET | `/api/health?window=1h&line_id=all` | 按时间窗与线路汇总数据源健康度及趋势 |
| GET | `/api/eta?line_id=2&station_id=xizhimen` | 计算某站预计到站 |
| GET | `/api/history` | 最近 10 次查看 |
| POST | `/api/import` | 导入线路或列车数据 |
| POST | `/api/source` | 设置每分钟采集的 HTTP 数据源 |
| POST | `/api/demo/reset` | 恢复演示模式 |

## 后续扩展方向

当前 ETA 使用“最近观测到下一站的剩余时间＋后续站间估算耗时”，还没有真实列车定位、客流、时刻表版本管理或实际到站真值。获得合规且稳定的实时数据后，可继续加入静态时刻表匹配、预测与实际到站误差对照、线路级覆盖率和历史趋势。这些分析需要真实数据支持，不能从演示列车推导。

## 定位推荐

页面支持浏览器定位，并按直线距离推荐坐标最近的已配置地铁站。浏览器定位需要 localhost 或 HTTPS，并需允许位置权限。位置数据仅在当前页面内存中处理，不发送到本地服务，也不写入查看历史。北京站点坐标采用 GCJ-02；浏览器返回 WGS-84，前端会转换后进行距离估算。距离表示直线距离，不等于步行距离。坐标参考 [OpenMetro Beijing data](https://github.com/Naptie/openmetro)，其数据源说明见项目 README。

## 全网线路数据

当前内置 28 条运营线路，共 543 个线路站点记录，线路与站序来自 OpenMetro 的北京网络数据集，站点坐标为 GCJ-02。线路颜色按数据集中给出的线路色显示。数据集可能随线路开通或站点调整更新；到站预测仍使用本项目演示列车观测和示意站间时间，并非官方实时运营数据。来源：[OpenMetro](https://github.com/Naptie/openmetro)（北京站点与线路数据，生成时间 2026-09-21）。

## 地图范围与缩放

地图默认展示北京全市 16 区的区界和名称，区界使用黑线表示；海淀、西城、东城、朝阳四区名称加深并放大。地铁线路叠加在行政区底图上，支持滚轮缩放、拖动平移，以及 + / − / 重置按钮。行政区 GeoJSON 参考 [GeoJSON.cn 北京市数据](https://geojsoncn.com/市/北京市.html)，属于公开的第三方边界数据；线路站点参考上文 OpenMetro 数据，边界线与线路底图仅供项目展示和分析使用。
## 按地区发现公共交通数据

### 按出发时间查询路线

新导入的 GTFS 保留所有有效 `trips.txt` 行程，按线路、方向、目的地和完整站序生成地图模式，包含短线、支线和环线。查询使用 `calendar.txt` / `calendar_dates.txt` 确定运行日期，采用运营机构 `agency_timezone`，处理超过 24:00 的跨午夜班次和夏令时服务日。过去仅保存代表行程的 GTFS 城市需点击“更新所选城市”或重新导入；旧数据不会继续使用默认 150 秒计算路线。

首页和地区地图均支持出发日期、时间，时间按运营机构当地时区填写。`POST /api/journey` 接收 `city_id`、`origin:{line_id,station_id}`、`destination:{line_id,station_id}` 和 `depart_at:"YYYY-MM-DDTHH:MM:SS"`，搜索之后 24 小时内最早到达的行程；相同到达时间时优先减少上车次数。返回乘车、候车、换乘准备、总时间、计划到达时间和分段班次，地图同步显示路径。完整班次表保存在城市文件中，不传送给浏览器。

普通时刻表与 `frequencies.txt` 的固定时刻班次按记录查询；非固定班次的候车时间按半个班次间隔估算；`timepoint=0` 的近似时刻明确标注。换乘采用 `transfers.txt` 的方向、禁止规则、行程/线路限定和最短换乘时间；同站平台缺少换乘时间时，采用距离、步行速度及准备缓冲的明确估算。最短换乘时间表示换乘准备约束，不等于实际步行时长。电话预约上下车、站内 `pathways.txt` 和同车接续尚未完整支持；同车接续不会默认为免换乘。缺失上下车时刻不补造时间，也不猜测实时延误。

OpenMetro、内置演示网络只提供已记录的站间耗时估算，候车时间显示“未知”，不承诺指定时段运营。OSM 无时刻表时不计算耗时。规范参考：[GTFS Schedule](https://gtfs.org/documentation/schedule/reference/)。

### 可解释的导入质量报告

新导入 / 更新的 GTFS、OpenMetro 和 OSM 在过滤前记录本项目实际读取的原始记录数量，分表统计有效、丢弃、未使用、未完成数量，满足“原始 = 有效 + 丢弃 + 未使用 + 未完成”。未读取的 ZIP 文件单独列出，不把未知数量填成有效记录。有效表示本项目解析器保留；不代表已通过全部标准校验。

健康度改用“有效记录 /（原始记录 − 未使用记录）”展示导入记录保留率，并统计丢弃比例。警告、正常的反向图形合并、非运营线路和未使用语言分别说明。GTFS 校验涵盖坐标、重复标识、站序、时间格式、时间倒退、跨表引用、运行日历、班次间隔和换乘字段；错误行程会整趟排除，其他站点时刻的关联丢弃原因可追溯到原始错误。合法的同站多行程引用不当作重复标识错误。

在健康度页面和地区导入结果中，点击原因后可按文件、线路和级别分页查看异常、记录 ID 和原始字段摘录（字段值最长 500 字符）。GTFS 使用 CSV 物理结束行号，多行字段仍可定位；JSON / OSM 使用记录序号。摘要保存在 `data/quality/<报告标识>.json`，全部处理事件顺序保存在对应 `.jsonl`，浏览器每页读取 50 条，摘要可下载。失败的解析也会保存报告并显示入口，不替换原有城市网络。每个新城市文件关联其成功导入报告，趋势只合并同一统计口径；旧批次不倒推已丢失的原始错误，需更新或重新导入。

GTFS 可附加 [Canonical GTFS Schedule Validator](https://gtfs-validator.mobilitydata.org/) 的 `report.json`。在“GTFS 标准校验报告”中选择 JSON 并确认对应本次数据包的 SHA-256，展示标准 ERROR / WARNING / INFO 总数及报告提供的示例；与项目丢弃记录分开统计。此接口不会自动运行或上传数据到校验器，报告来源和数据包关联由用户确认，项目没有独立证明该外部报告的真实性。标准校验器自身可能只提供部分示例，页面明确标记示例数量。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/quality/report?city_id=…` 或 `?report_id=…` | 查看城市当前报告或独立导入批次报告 |
| GET | `/api/quality/issues?report_id=…` | 按 code、table、route_id、severity 筛选，offset / limit 分页 |
| POST | `/api/quality/canonical` | 用 report_id、feed_sha256、report 附加标准校验 JSON |

### 多城市保存与切换（存储与操作）

每个导入城市按“国家代码＋规范化城市名”获得独立标识，网络、译名和质量记录分别保存在 `data/cities/<城市标识>.json`，城市目录保存在 `data/cities/index.json`。导入新城市不会改变当前常住城市，也不会覆盖其他城市；再次导入同一城市会更新该城市的来源和网络。

首页“常住城市”下拉框列出所有已保存城市，可分别切换、更新和删除。更新成功后替换所选城市的数据，失败时保留旧网络；免密静态 GTFS / OpenMetro 城市各自每日尝试更新，失败后至少一小时再尝试。受保护来源在手动更新时请求密钥，不把密钥写入城市数据。删除当前常住城市后回到内置北京，其他已保存城市继续保留。

旧 `data/region_network.json` 首次启动时自动迁移，原文件保留作为备份。地区搜索页打开时输入框与地图保持空白；只有本次主动导入后才显示地图。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/home-region` | 所有已保存城市及当前选择 |
| GET | `/api/regions/active?city_id=…` | 读取指定城市网络 |
| POST | `/api/home-region` | 用 `region_id` 切换常住城市 |
| POST | `/api/home-region/update` | 用 `region_id` 更新指定城市，可提供 `api_key` |
| POST | `/api/home-region/delete` | 用 `region_id` 删除指定城市 |

### 数据源检索

地区检索合并 [Mobility Database](https://mobilitydatabase.org/feeds)、[Transitland Atlas](https://github.com/transitland/transitland-atlas) 与 [OpenMetro](https://github.com/Naptie/openmetro)。采用中英文和当地名称别名、目录覆盖框、目录位置提示匹配；未预设的城市尝试 Nominatim 地理编码。目录位置仅用于发现候选源，不代表精确服务边界。来源卡显示目录与匹配依据，相同下载地址会合并，默认显示两个选项，其余通过“点击查看更多”展开。

OpenMetro 支持北京、上海、广州、深圳、成都、重庆、杭州、南京、苏州、武汉、西安、郑州、香港、澳门，自动下载线路、站点、运行分支、站间时间和首末班车记录。首末班车记录并非完整 GTFS 时刻表；无时间记录的区间不会编造默认耗时。主界面与地区地图均可使用这些网络数据。

Transitland 目录随项目提供本地缓存，后台每天尝试更新，单个目录文件不可访问时继续使用缓存；可运行 `python sync_catalogs.py` 手动更新。Mobility Database 缓存更新失败时也继续使用已有记录。Transitland 元数据遵循 CC-BY-4.0；各 Feed 的许可与认证要求以运营机构条款为准。受保护源支持目录指定的查询参数或 HTTP 请求头密钥；GTFS 下载可在目录镜像与运营机构直链之间回退，目录存在不保证远程下载地址持续可用。

访问 `http://127.0.0.1:8765/explore`，输入国家和城市（例如“日本 / 东京”）。服务端会读取 Mobility Database 的 `feeds_v2.csv` 目录（缓存 12 小时），展示 GTFS / GTFS Realtime 源、目录覆盖、目录提取时间、数据类型、许可和认证要求。选择静态 GTFS 后，服务端下载 ZIP，解析 `routes.txt`、`stops.txt`、`trips.txt` 与 `stop_times.txt` 并绘制线路；所选静态源每 24 小时自动检查更新。东京另提供都营 GTFS、需 ODPT Consumer Key 的 Tokyo Metro 源和 OSM 备选。需要密钥的源只在当前请求中使用。

当目录没有可用的静态 GTFS 时，可查询 OpenStreetMap 的行政区线路关系。OSM 结果只代表线路/站点几何，不含可用于可靠到站预测的时刻表。目录检出的 GTFS Realtime 可以单独读取，车辆位置或到站更新每分钟刷新；受保护的数据源需要其提供方的访问密钥。目录或 Overpass 暂不可用时，页面会显示请求错误，既有导入数据仍保存在各自的 `data/cities/<城市标识>.json`。

开罗另提供三个城市专用来源：OSM 地铁（1、2、3号线及方向、支线），[Transport for Cairo 地铁1、2号线 GTFS](https://data.transportforcairo.com/catalogue/#/document/87)，以及[大开罗公交与小巴 GTFS](https://data.transportforcairo.com/catalogue/#/document/88)。截至2026-10-13，两个发布方ZIP均可下载和解析，但地铁时刻表止于2025-10-27、公交时刻表止于2025-12-31；来源卡和导入地图明确标注到期，允许绘图与历史日期查询，不延长原始运行日历或提供当前到站估算。公交包来自2019—2023年采集，导入器读取到1010条有效线路，原包中的无效记录保留在质量报告中。

爱尔兰都柏林优先列出发布方的 LUAS 轻轨 GTFS，来源卡明确区分 LUAS、Irish Rail / DART 和未运营的 MetroLink。LUAS 原始 `route_color` 为空时，根据[运营方确认的红线、绿线](https://www.luas.ie/faqs/)设置展示色，各方向和支线共用该线路的颜色，原CSV字段保留。LUAS 默认范围包括大都柏林的完整轻轨网络及市界外终点，避免城市行政界裁掉 Tallaght、Saggart 或 Brides Glen。

爱沙尼亚目录的多个 Remix 分包曾共用异常覆盖框并被误标为 Tallinn，导致其他县和外国来源出现在塔林。`estonia_sources.py` 按已识别的发布方包名修正城市/县及发现范围，不改原始GTFS坐标；塔林保持原城市选择ID，增加“塔林”等别名，优先显示 TLT 城市公交与有轨电车。Ida-Virumaa、Tartu等包不能按塔林来源导入；HSL芬兰来源也不因跨越芬兰湾的粗略geohash而归入爱沙尼亚。首都导入使用独立城市参考范围校验真实行程站点，不信任交通目录的异常范围。2026-10-13已用TLT修复原塔林网络：76条公交、6条电车、204个方向/支线、1120个站点记录均在塔林及邻近范围内；旧误导入网络备份于 `data/import-backups/`，城市标识及常住城市设置保持不变。

GTFS 导入读取 `trips.shape_id` 和 `shapes.txt`，按 `shape_pt_sequence` 排序，轨道几何与真实站点、运行日历分别保存。缺失或无效形状、重复序号、首末点与对应行程不符的形状不会被跨缺失点拼接，原因写入质量报告；不补造站点或修改运行时刻。相同原站序、方向和目的地的模式标识保持不变，可关联多个真实形状。2026-10-13读取LUAS包得到两条线路、40个方向/支线、67个不同站名、32755个形状点，所有方向均有关联几何。

`cairo_sources.py` 单独配置发布方直链和 Mobility Database 镜像，不放开目录中其他停用记录。已验证的GTFS包及有效期、来源URL、SHA256保存于 `data/source-cache/`，24小时内复用；下载失败可使用原缓存并注明。手动更新请求远程数据，失败时保留原网络。开罗OSM查询使用含吉萨方向的大都市范围，排除城际铁路和规划单轨；读取真实站点名称、方向与独立轨道几何，已取得的线路缓存24小时。OSM原始关系仍保留，只有提供相同线路Wikidata实体、编号及网络的方向/支线才合并线路计数。

地区地图可以翻译当前线路，也可以在“显示全部”时翻译全部线路。系统优先采用 GTFS `translations.txt` 或 OSM `name:zh` / `name:zh-Hans` 中的中文译名、东京常用名称与本地缓存；其余名称调用 MyMemory，每批处理 20 个不同名称。在线服务只收到名称和语言代码。翻译完成后同步更新线路菜单、地图站名和起终点选项，保留当前缩放与路线选择；翻译进度使用单独提示显示。超时、额度不足或无有效中文结果时保留原文并标明未完成数量，再次点击可以重试。服务返回的文字转义会还原成中文，错误提示不会被缓存为译名。

### 地区地图行政区背景

导入城市后，地区地图独立加载黑白行政区边界和地区名称。北京、东京使用已有本地边界；其他城市通过 Nominatim 确定城市行政范围，再从 Overpass 读取其中的行政区关系，优先显示一个完整行政层级。标注优先使用 OSM 中文名称，否则保留当地名称；只有城市外边界可用时，页面会明确说明，不生成虚构的内部区划。跨城市或郊区交通数据源可能延伸到背景之外，背景不代表其服务覆盖范围。

`GET /api/regions/boundaries?country=GB&city=伦敦` 返回 `loading`、`ready` 或 `unavailable`。后台最多并行两个获取任务，浏览器有限次数轮询；线路可先显示。成功结果保存至 `data/boundaries/`，缓存 30 天；更新失败保留原缓存，可点击“重试背景”重新获取。几何简化为约 35 米精度，边界是示意背景，不用于行政或导航判定。边界和地区标注使用与线路相同的经纬度投影，文字保持适中屏幕字号，并避开部分密集站点区域。缩放与拖动复用 Canvas 几何缓存。

外部背景注明 [OpenStreetMap contributors / ODbL](https://www.openstreetmap.org/copyright)；首次加载需要可用网络与该城市的公共行政区数据。地区页初始仍为空白，仅在本次主动导入后请求背景。

当所选交通数据源延伸到城市以外时，背景请求会同时带上实际线路坐标范围，加载线路所在地区及周边行政区；各覆盖范围独立缓存。显示范围以线路范围和周边留白为准，不因相邻行政区的大面积多边形而进一步缩小线路图。背景使用较细的黑色界线，英文区名简化常见行政前缀，区名与线路编号共同避让；总览减少编号，放大后逐步增加。线路与背景始终采用同一等比例投影，不为了贴合背景而挪动站点。

背景范围现以实际线路覆盖框加周边留白为准，小范围公交数据源不再被整个搜索城市挤小。行政区查询优先采用当地常用层级，允许显示单个真实行政区，并在没有结果时尝试其他层级；跨边界行政区不会因中心点在框外而丢弃。同城的行政区几何合并保存至 `data/boundaries/shared-<城市标识>.json`，各数据源保留独立覆盖缓存。切换数据源先显示同城已有背景，再补充新地区；异步轮询不会重复构建未变化的地图。只有城市外边界的结果缩短缓存时间并提供重试，未取得的数据不会伪造为完整地图。

美国线路优先使用 [U.S. Census Bureau TIGERweb 市镇边界](https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Places_CouSub_ConCity_SubMCD/MapServer/4)（2026），采用 WGS84 GeoJSON，与线路坐标一致；该服务不可用时尝试 OSM。服务分页获取，每次背景最多读取 300 个地区，超过上限会标记部分结果并允许重试。不同提供方的背景采用各自署名，不把 Census 与 OSM 同一地区的重叠边界叠画。其他地区支持 OSM 行政区关系及闭合行政边界线。

常住城市主界面也使用同一背景接口和共享缓存，并显示来源署名；行政区标注位置缓存后用于缩放和拖动，不在每次交互中重复扫描站点与多边形。

地区搜索表单的“重置”会让本页恢复初始空白状态：清空搜索结果、地图线路与背景、当前站点、起终点和出发时间，收起实时数据与质量报告。重置同时取消待完成的搜索、导入响应、背景、翻译和路线请求，并停止实时刷新；旧请求返回后不会重新填回地图。此操作清理页面状态，城市管理仍通过常住城市菜单进行。

地区页与常住城市的外部网络地图共用 `TransitRegionMap.projection`：站点、线路、行政区界、区名、枢纽和查询路径均按原始 WGS84 经纬度等比例绘制。显示范围取整个已导入网络的实际覆盖范围，并加入一致的周边留白；切换单条线路或加载新背景不会重新移动、拉伸线路。背景按同一范围筛选和裁剪，旧城市背景不再决定网络的比例。

英国背景优先使用 [ONS 2025 年地方行政区边界](https://www.data.gov.uk/dataset/e2f256dc-9313-487b-8190-46b0da8c2798/local-authority-districts-december-2025-boundaries-uk-bgc)，按线路覆盖框获取 WGS84 GeoJSON，使用 OS / ONS 署名。伦敦搜索中选到 Essex 等周边数据源时，背景包括线路实际所在的行政区，而非只用伦敦各区。OSM 备选会比较行政层级的覆盖范围，覆盖不足时继续查找；部分背景明确标注并缩短缓存有效期。背景缓存升级为第 5 版，旧缓存可临时显示，不能直接判定为完整结果。

地区页使用“选择国家 / 地区 → 选择城市 / 地区 → 选择数据源”。国家为必选下拉框，显示中文、英文名称及可选城市数量，以 ISO 两位代码提交；只列出具有可选目录城市或已配置地区查询的国家，不展示空城市列表。国家、城市与右侧地图默认空白，选择国家后自动加载城市。城市来自 Mobility Database 的活动 GTFS / Realtime 记录及已有城市查询配置。常用城市与目录城市分组，可用中文、英文、别名和省州名称筛选；目录中的县、郡也明确作为地区显示。列表中的目录记录数不是保证可下载的数据源数，实际数据能力与覆盖范围由后续源卡片说明。国家目录失败可单独重试；页面刷新更新国家、城市目录并保留仍有效的选择，重置不会被旧请求恢复成此前选择。

香港、澳门和台湾地区的目录城市合并至“中国”的城市与地区范围，在城市下拉列表中分别以“香港特别行政区”“澳门特别行政区”“台湾地区”单独分组，选中后保留地区标注，城市筛选也支持这些地区名称。中国选项的城市数量包含三个分组；香港、澳门和台湾地区不作为独立国家选项。外部目录查询、轮廓缓存、翻译和已保存城市仍使用原有 `HK`、`MO`、`TW` 技术地区代码和城市标识，显示名称采用“中国 · 地区名称”，选择归属记录为 `CN`，不改写外部数据的坐标或标识。此前保存的城市读取时也采用上述标注。

`GET /api/regions/cities?country=JP` 提供城市选项；不带国家参数时返回国家选项、城市数量和目录记录数。选中城市后自动搜索数据源，搜索按钮可再次查询。切换国家或重置会取消旧的城市与数据源请求，默认不选任何城市、不自动导入地图。主动刷新重新加载目录并保留仍有效的城市选择。同名地区携带省州与目录覆盖框参加检索，导入及保存时保留城市选择标识，避免混入其他国家或同名省州的数据；城市选择信息也用于后续更新。

选择国家和城市后，搜索数据源会同时获取城市轮廓，在右侧显示黑白轮廓地图与地区名称，无需先导入交通数据。目录检索与轮廓请求独立进行，轮廓地图可缩放、拖动，并显示来源署名；“导入到路线图”可用于重新获取或重试轮廓。北京使用内置 16 区边界，东京明确使用 23 区范围，其他城市按国家、目录地区名称及省州检索 OpenStreetMap / Nominatim 的真实行政区多边形；没有真实轮廓时显示失败原因，不用检索矩形代替。

数据源列表旁集中显示两项查找进度：两项请求同时启动，分别显示完成、部分可用或失败状态。地图获取轮廓或补充区县边界与名称期间，只显示进度，暂不显示数据源卡片与“点击查看更多”；已取得的数据源保留在本页，地图加载结束后自动显示。地图返回部分结果、失败或超时也会结束等待，允许使用已取得的数据源。切换城市或重置会清除旧提示，旧请求不会覆盖新城市的进度。

`GET /api/regions/outline?country=JP&city_choice=<城市选项ID>` 异步取得轮廓 JSON，供线路图叠加使用。轮廓独立缓存 30 天，可在失败后重试；请求使用单独的后台工作线程。地区页在本次页面访问中导入同一城市后自动叠加已取得轮廓，使用原有经纬度投影，保留线路位置、缩放和交互。切换城市或重置时停止旧轮廓请求。

轮廓预览同时加载区、县、自治市等城市内部行政区边界并标注名称。外部城市先通过 Nominatim 确定真实行政区多边形，再查询该城市 OSM area 内更细行政层级的关系与闭合边界线；英国优先采用已有 ONS 地方行政区数据。按一个统一行政层级绘制，避免把区县与嵌套街道全部叠画；筛掉邻近城市边界，并以真实城市多边形抽样检查内部边界覆盖。北京仍显示 16 区、东京仍显示 23 区。

接口在 `loading` 阶段即可返回已取得的外轮廓，浏览器先显示外边界，随后自动补入内部区划；补齐不改变轮廓预览的比例、当前缩放和拖动位置。结果包含 `district_count`、`partial`、`stage` 和来源列表；缺少内部边界或仅有部分区划时明确说明并允许重试。完整结果缓存 30 天，部分结果仅缓存 1 分钟，只有外轮廓的结果不作为完整缓存使用。轮廓缓存升级为第 5 版，线路背景缓存升级为第 6 版，旧结果不会阻止补充区划。多区域 GeoJSON 上传也会显示各区域名称。

中国大陆城市优先使用 [阿里云 DataV.GeoAtlas](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) 的真实城市和下级行政区多边形。天津使用 `120000_full.json` 的 16 个区，常用城市按源行政代码获取，其他城市按省市层级与中文名称匹配；无法匹配时尝试 OSM。源数据以 GCJ-02 为基础，使用迭代坐标转换近似归一到 WGS84 后与线路叠加，适用于当前示意地图，并非精密测量边界。原始数据与转换后的城市轮廓均在本机缓存，地图显示 DataV / 高德来源署名。

香港、澳门地区也使用各自源行政代码取得 18 个区、8 个区域的真实多边形，结果保留搜索地区代码 HK / MO。通用 Nominatim 查询增加 `layer=address` 与 `featureType=settlement`，避免“Taipei City”等名称先命中市议会、大学等设施，导致实际城市多边形被遗漏。地址搜索失败时可按国家、城市精确名称与城市覆盖框匹配 geoBoundaries 城市多边形，不能仅凭相近位置选择同名邻区。

OSM 的行政区身份查询不再因城市包含远处离散地块而被 4 度检索范围限制直接跳过；这个限制只用于没有行政区关系标识的矩形查询。纯轮廓预览的内部界线提高黑色对比度，小区名称在放大后逐步清晰显示。

常用国际城市优先采用直接区划数据源：大阪、京都、横滨、名古屋、福冈、札幌、仙台、神户使用 [NII / CODH 2023 行政区数据](https://geoshape.ex.nii.ac.jp/city/)，按市名筛选各区；伦敦使用 ONS 的 33 个地方行政区；巴黎使用 [Paris Data 20 个区](https://opendata.paris.fr/explore/dataset/arrondissements/)；纽约使用 [NYC DCP 五个行政区](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne)；华盛顿使用 [DC GIS 八个 Ward](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_APPS/PropertyQuest/MapServer/35)。区域都来自真实多边形，显示当地名称与来源署名，统一为 WGS84；没有单独外边界的源由各区边界共同形成城市轮廓，不拼造矩形或虚拟分区。

欧洲城市增加政府直接服务：柏林使用 [Geoportal Berlin ALKIS 的 12 区](https://gdi.berlin.de/services/wfs/alkis_bezirke?request=GetCapabilities&service=WFS)，维也纳使用 [Stadt Wien 的 23 区](https://www.data.gv.at/katalog/dataset/2ee6b8bf-6292-413c-bb8b-bd22dbb2ad4b)，马德里使用 [Ayuntamiento de Madrid 的 21 区](https://datos.madrid.es/dataset/300497-0-distritos-municipales-madrid)，罗马使用 [GeoRoma 的 15 个 Municipi](https://geoportale.comune.roma.it/servizi/)。WFS 明确请求 WGS84，ArcGIS 明确指定 `outSR=4326`；保留区域名称或政府提供的区域编号。区划预取工具也包含这些城市。柏林服务遇到 Python 证书库不识别的证书链时，Windows 使用系统内置 curl / Schannel 再验证并下载；保持 HTTPS 和证书校验，不修改信任库。

NII TopoJSON 解码保留反向弧、孔洞与多面结构，只略去量化后已退化为线的无面积小岛或孔洞。外部源失败时继续尝试 OSM；OSM 查询覆盖更细层级，在行政 area 未生成且查询成功但为空时，再按城市范围查找并用真实城市多边形筛选。两个独立轮廓任务可并行进行，切换城市不会长时间等候上一个城市。`python -X utf8 warm_city_outlines.py` 可预先取得上述常用城市及已配置中国城市的区划缓存；不会在服务器启动时批量联网。

澳大利亚的悉尼、墨尔本、布里斯班、珀斯、阿德莱德、堪培拉先使用 [ABS 官方地理服务](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services)：外轮廓采用 2026 年 GCCSA 都市区，内部使用 2025 年地方政府辖区 LGA，按真实都市区多边形筛选并标注地方名称，避免把墨尔本市中心行政区当作整个城市。没有多级市政府辖区的 ACT 则明确显示“统计区域（SA3，非行政区）”；不会将统计区冒充区县。仅部分区域覆盖都市区边缘时保留部分标记。

通用备用区划来自 [geoBoundaries gbOpen API](https://www.geoboundaries.org/api.html)。按国家获取可用行政层级，在时间预算内由细到粗逐级查找，按所选城市真实多边形筛选内部区域，再核对覆盖率。原始全国简化 GeoJSON 按国家及层级缓存 30 天，同一文件的下载串行去重；区域名称、年份、来源和部分结果状态均保留。国家代码映射补充 BY、CG、DZ、MC、MD，使当前活动城市目录中的国家均可尝试该备用源。该目录的区划覆盖、年份与最细层级因国家而异，缺失区划时继续尝试 OSM，仍缺失则明确说明，不生成虚拟边界。轮廓任务的网络查询使用共同的时间预算，并为 OSM 查询预留时间；行政 area 查询失败或为空时，也可按实际城市多边形过滤矩形检索结果。

线路背景接口支持 `city_choice`，地区页和常住城市主界面均传入保存的城市标识，优先复用城市预览的详细区划缓存及正在执行的轮廓任务。区县地图不会仅因导入、刷新或切换主界面而退回只有外轮廓的另一套结果。超出所选城市的线路仍按其真实覆盖范围补充周边背景；不移动或拉伸线路去贴合城市轮廓。共享背景缓存也区分城市标识，防止同国同名不同省州的城市互相覆盖。旧城市没有选择标识时，仅在精确市名唯一或存在明确常用城市配置时复用区划。

公开目录的 GitHub 地址可改用同一仓库、同一版本的原始文件入口，减少重定向导致的 502；返回 LFS 指针时继续使用目录的下载入口。geoBoundaries 中新加坡的内部区域明确标作规划区域，并保留来源年份，不能将规划区称为行政区。

`python -X utf8 warm_city_outlines.py --city 首尔 --city 曼谷 --include-global` 可单独预取所选城市的通用区划数据；默认批量仅下载有直接来源的常用城市。地图背景按原始 WGS84 投影，不改变站点、线路坐标。

### 城市区划检查与补充

城市轮廓备用匹配覆盖 ADM0–ADM5；OSM 查询在同一次有界请求中读取可用内部行政层级至 12，再挑选一个区域层级。Overpass 使用当前的 Private.coffee 入口及主实例，支持 GET，避免旧地址迁移和部分网络的 POST 失败。多个同名城市面不会被当作多个内部行政区。更新取得的结果不如已有区划完整时保留原有详细地图。

阿姆斯特丹增加 [Gemeente Amsterdam 官方 Stadsdelen / stadsgebied 数据](https://api.data.amsterdam.nl/v1/docs/datasets/gebieden%40v1.html)（当前 9 个区域），仅保留有效且属于 Amsterdam 的记录。布宜诺斯艾利斯增加 [市政府 Comunas 数据](https://data.buenosaires.gob.ar/dataset/comunas)（15 区）。均使用官方 WGS84 面边界与名称，并写入城市选择流程的实际缓存。全国备用目录里的地方选区、规划区、统计区和未知类型均明确标注，不能仅凭 ADM 层级把它们称为区县。

`python -X utf8 audit_city_outlines.py` 检查整个可选目录与已有地图缓存，结果写入 `data/city-boundary-audit.json`，区分详细区域、部分区域、仅外轮廓、不可用及未检查。默认不联网，未缓存的城市不会被误判为已经检查或没有区县。

`python -X utf8 audit_city_outlines.py --refresh --city 阿姆斯特丹 --city 布宜诺斯艾利斯` 获取并核对指定城市的真实地图；也可用 `--country EE --refresh` 检查某国全部目录城市。更新仅有两个并行任务，不在启动时下载整个目录。交通目录有 2204 个城市/地区并不代表所有城市均有内部行政区数据；查询失败、过期源及未完整覆盖时保留明确状态和来源年份。

也可点击“上传 GeoJSON 轮廓”导入本地轮廓文件。支持 WGS84 / EPSG:4326 的 FeatureCollection、Feature、Polygon 或 MultiPolygon，坐标顺序为 `[经度, 纬度]`。文件须不超过 8 MB、500 个面边界和 10 万个坐标点；无效坐标、未闭合环、不同国家或与所选城市范围不相交的文件会显示原因并保留已有地图。

轮廓按当前所选城市保存在本次地区页面访问中，同城交通数据导入后按相同的 WGS84 投影叠加，预览比例来自真实轮廓坐标，线路图比例来自实际线路覆盖范围。切换国家或城市会清除旧地图并取消旧请求，再次搜索同城可复用本页轮廓。地图注明导入轮廓及其来源，可点击“移除导入轮廓”清空纯轮廓预览，已有线路时恢复原有背景并保留站点交互。搜索重置清空本次轮廓并取消待完成的轮廓操作；重新打开页面默认仍为空白。

导入后的背景匹配会核对真实站点是否落在行政区多边形内，并扣除多边形孔洞。仅外接矩形相交不能证明线路属于所选城市；所有站点都在市外时，不叠加该市轮廓，而按线路实际覆盖地区获取背景，并显示范围差异提示。主界面和地区页共用这项规则，背景缓存也包含站点坐标标识。大型网络最多使用 1000 个分散站点进行后台核对，前端结果按全部站点计算并缓存，不在每次缩放时重复核对。

法国及边境附近的线路可按实际站点坐标查询 [法国行政区 API](https://geo.api.gouv.fr/decoupage-administratif/communes)，获取周边真实 commune 边界和名称；请求明确使用 `geometry=contour`，不以中心点或外接矩形代替地图。原始官方数据缓存 30 天。跨境数据源即使被交通目录列在邻国，也按实际坐标选择背景。覆盖率不足时保留部分结果说明；不会移动线路去迎合目录中的城市名称。

### 地图详细度与坐标对齐

城市目录自动区分“首都、主要和常用城市”与“其他城市与地区”。第一组加载真实区、县、市镇等内部边界及名称；第二组只加载城市外轮廓，并跳过内部区划查询。重要城市依据项目常用城市配置及 [Natural Earth 城市名录](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-populated-places/)识别，包括首都、省州首府、名录标记的世界城市/大型城市，以及名录人口快照达到 100 万的城市。该人口字段用于稳定的优先级规则，不作为当前人口统计。`city-map-priorities.json` 保存版本、来源、许可、城市名称和参考位置；匹配限定国家及位置，避免把同名小城认成另一座大城市。台湾地区继续位于中国的城市分组内。

详细模式优先政府或项目内置区划，然后尝试 OSM 行政区和公开全国区划备用源。地方选区、规划区、统计区不会冒充区县；仅有这类备用数据时继续尝试真实行政边界。公开源缺少内部区划或请求失败时，保留真实外轮廓并明确提示，不能虚构区县。普通城市成功取得外轮廓即完成加载，不会持续提示等待区县。两种模式使用不同轮廓与背景缓存；详细城市已有区划在刷新失败时仍保留。

所有导入线路统一使用 WGS84。OpenMetro 的 GCJ-02 站点在导入时转换，旧保存城市在首次读取时转换并缓存；坐标系标记防止重复转换。底图、站点、线路与查询路径使用同一组投影、视口和缩放变换。北京内置地图保留配套的 GCJ-02 绘图处理。范围匹配优先核对真实站点，无站点的 OSM 几何线路则使用线路坐标点；不匹配的城市背景不会强行叠加。线路跨越城市边界时保留真实位置并说明覆盖范围。

### 城市内部区划专用来源

全国 ADM 数据有时只到城市一级，不能提供城市内各区。为这些城市增加独立来源，搜索轮廓、导入线路和常住城市地图共用：

| 城市 | 内部区域 | 原始来源 |
| --- | --- | --- |
| 安特卫普 / Antwerp / Antwerpen / Anvers | 10 个 Districten，包含 2025 年并入的 Borsbeek | [Stad Antwerpen 官方区划图层](https://www.arcgis.com/home/item.html?id=8a36fae23d574f9ba0c26ba16747da0e)，[市政府区划说明](https://www.antwerpen.be/info/waarom-een-apart-bestuur-per-district) |
| 法国主要城市（包含 Ajaccio） | 里昂 9 个、马赛 16 个市辖区；其他城市可使用官方 IRIS 街区统计分区，Ajaccio 有 24 个 | [法国行政区 API](https://geo.api.gouv.fr/decoupage-administratif/communes)及 [IGN / INSEE Contours IRIS](https://www.data.gouv.fr/datasets/contours-iris-r-2) |
| 圣保罗 | 96 个 Distritos | [市政府 GeoSampa](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/51f75eab-6d90-451e-9f80-c21c1ac72630) |
| 里约热内卢 | 33 个 Regiões Administrativas | [市政府 / Instituto Pereira Passos](https://www.arcgis.com/home/item.html?id=c457e8eef54f44e2acf18c148cf1731c) |
| 慕尼黑 | 25 个 Stadtbezirke | [GeodatenService München](https://geoportal.muenchen.de/portal/opendata/) |
| 苏黎世 | 12 个 Stadtkreise | [Stadt Zürich，CC0](https://data.stadt-zuerich.ch/dataset/geo_stadtkreise) |
| 奥斯陆 | 15 个 Bydeler，以及 Sentrum、Marka | [Oslo kommune 公开图层](https://www.arcgis.com/home/item.html?id=28097e918f914851ad3c4acda96ea243)，采用 2017 年范围并显示年份；[市政府地区说明](https://www.oslo.kommune.no/statistikk/geografiske-inndelinger/) |
| 哥本哈根 | 10 个 Bydele | [Københavns Kommune · Bydata](https://www.kk.dk/om-kommunen/fakta-og-statistik/kort-og-data) |
| Pleven 及可匹配的保加利亚自治市 | Pleven 的 25 个市镇领土（землища）；有城区行政区的城市优先读取 райони | [AGCC 官方 INSPIRE 行政边界](https://inspireportal.egov.bg/geonetwork/srv/api/records/c56d8289-c61c-4233-9803-fe30c6ba81de/formatters/xml) + [NSI EKATTE 官方名录](https://nrnm.nsi.bg/index.php/ekatte/archive) |

保加利亚详细地图按官方 EKATTE 名录中的自治市代码确定城市外轮廓，再按明确的下属区域代码获取 AGCC 多边形，避免通用全国 ADM2 只到自治市、OSM 限流时始终缺少内部边界。存在城区行政区（райони）的城市使用该层级；Pleven 没有这一层级，显示自治市下属的市镇领土（землища）及真实当地名称。匹配限定国家、城市名称或官方自治市中心名称，并核对城市范围、返回代码、内部数量与覆盖率。普通城市仍只显示外轮廓；不将邻近自治市或市镇简单当作所选城市。所有多边形明确请求 WGS84，与线路共用原经纬度；名录采用 2025 年版本，边界服务未注明区划年份，两者分别记录。官方名录和边界缓存供地区搜索及线路背景共同使用，更新失败保留已有详细地图。

安特卫普按比利时国家代码及明确城市别名匹配市政府 Districten 图层；同时核对 10 个市辖区的官方代码和名称，保留 Borsbeek。两个入口均位于市政府 geodata.antwerpen.be 服务，请求 `outSR=4326`，区域共同构成当前城市范围，避免将 2018 年通用外轮廓与新增区域混用。署名按 [市政府免费开放数据许可](https://www.antwerpen.be/info/gratis-open-data-licentie)保留 `bron stad Antwerpen`，许可链接与实际几何下载地址写入结果。详细地图缓存供搜索及线路背景复用，公开交通目录的运营范围不会用来移动或伸缩这些多边形。

法国主要城市共用官方 commune / IGN WFS 来源，不再依赖逐城配置或 Overpass 成功才能取得内部区域。按精确城市名、已确认别名及所选范围解析唯一 INSEE commune 代码；巴黎保留原有市辖区来源，里昂和马赛分别按 `codeParent` 获取 9、16 个真正的市辖区。其他详细模式城市按 `code_insee` 从 `STATISTICALUNITS.IRIS:contours_iris` 请求单个城市的 IRIS 多边形，显示真实街区名称，并明确标注“街区统计区域（IRIS，非行政区）”。普通城市只取得市界，不请求街区；没有 IRIS 内部分区的 commune 保留真实外轮廓和说明。所有下载请求返回 WGS84，核对城市隶属代码、完整返回数量、区域名称、地理范围和覆盖率；全国大文件不会传到浏览器。已有完整行政区地图不会被新的统计区域替换，旧的失败或外轮廓缓存可由新来源更新。服务没有明确区划年份时不根据下载时间推断年份。

`python -X utf8 warm_city_outlines.py --country FR --major-only` 按当前城市目录预取法国首都、主要和常用城市，缓存键保留目录中的省州、实际覆盖框与地图详细度，与地区页面一致；可加 `--city Ajaccio` 限定目录城市。每次最多两个下载任务，不在服务器启动时批量联网。

WFS 请求 WGS84，ArcGIS 请求 `outSR=4326`；按区域标识合并同一区域的岛屿和分离部分，保留孔洞，并核对完整数量、名称、坐标与城市范围。圣保罗、里约支持第二个公开下载入口，慕尼黑使用市政府数据的公开镜像；使用镜像时显示镜像署名，原始发布者和实际下载地址都保存在结果中。优先复用已成功下载的来源缓存，失败时继续尝试其余来源，已有详细行政区不会因刷新取得少量区域而被覆盖。

Overpass 通用备用增加 [VK Maps 公共实例](https://wiki.openstreetmap.org/wiki/Overpass_API#Public_Overpass_API_instances)，与 Private.coffee、主实例顺序切换，共用有界查询预算；一个实例返回空结果时继续尝试其他实例。实际查询到的多层级边界按城市身份、范围和查询条件缓存 30 天，更新失败可保留原边界；不缓存空结果为完整区划。仍未取得真实内部边界的城市继续显示明确的部分结果状态。

### 目录城市名称与轮廓身份

边界匹配复用 Natural Earth 名录中的多语言城市别名，限定国家及已有目录参考位置，并归一化空格、重音、连字符和自治市名称后缀。Nominatim 返回的面还要匹配城市名称或官方别名，避免只凭覆盖框相交选到邻近城市。优先读取已有真实全国边界缓存，不因地理编码服务暂不可用而显示空白；没有缓存时仍查询在线来源。层级匹配优先较细的同名自治市，省、州、县的后缀不会被普遍删掉。

埃及目录的 `Portsaid` 对应 Port Said / Bur Said / بورسعيد。塞得港为[城市型省级行政区](https://sis.gov.eg/en/egypt/tourism/famous-cities/port-said/)，备用轮廓使用名称 `Port Said Governorate` 和源行政代码 `EG-PTS` 联合匹配，不将其他同名省自动作为城市。结果保留外轮廓的行政层级、范围、源年份和下载地址；当前备用外轮廓为 2017 年数据，内部区划为 2020 年数据。该市[2024 年已有边界调整](https://sis.gov.eg/en/media-center/news/republican-decree-amending-administrative-boundaries-of-port-said-governorate/)，地图明确提示历史边界。行政范围和下属区域仍按原始 WGS84 绘制，不移动线路，也不生成替代矩形。

`python -X utf8 warm_city_outlines.py --city 圣保罗 --city 里约热内卢 --city 慕尼黑 --city 苏黎世 --city 奥斯陆 --city 哥本哈根` 将这些地图写入应用实际使用的缓存，包含现行地图详细度策略；预取不会在启动时自动批量运行。

### 逐城筛查与补充

`audit_city_outlines.py` 按应用实际城市目录逐项检查，不仅检查预先配置的常用城市。报告包括城市身份、地图模式、内部数量、类型、真实下载地址、源年份、检查时间、坐标和几何异常、覆盖率、最后一次联网失败原因。单个市界或同名碎片不再算作完整内部区划；更新失败保留已取得的完整详细地图。

```powershell
# 检查全部目录的本地地图，合并此前的逐城联网记录
python -X utf8 audit_city_outlines.py
# 补查未通过检查的主要城市，每城限定查询预算，逐城保存进度
python -X utf8 audit_city_outlines.py --refresh --major-only --missing-only --workers 3 --timeout 45
# 补查某个城市，使用完整来源查询预算
python -X utf8 audit_city_outlines.py --refresh --country RO --city Bucharest
# 复用已经下载的全国自治市数据补齐普通城市外轮廓，不发起网络请求
python -X utf8 fill_cached_city_outlines.py
```

输出 `data/city-boundary-audit.json`（全部城市）、`data/city-boundary-checklist.md`（主要城市清单）与 `data/city-boundary-audit-progress.jsonl`（逐城联网记录）。筛查范围或国家筛选不会覆盖其他国家的检查结果；再次运行可继续补查未完整城市。名称不唯一、缺少自治市层级或缺少缓存时不凭同名省县生成普通城市地图。限时请求失败不等于当地没有真实区划，仍须补充来源；报告不会把尚未联网检查的普通城市写成“全部验证通过”。

新增并核对以下真实分区，搜索预览与导入背景共用同一缓存和 WGS84 坐标：

| 城市 | 分区及版本 | 来源 |
| --- | --- | --- |
| 布加勒斯特 | 6 个 Sectoare；镜像版本日期 2021-12-23，源未注明区划年份 | [公开区划镜像](https://www.arcgis.com/home/item.html?id=c3930381d37949309951778669103121)，保留镜像发布者署名 |
| 汉堡 | 7 个 Bezirke，保留岛屿及分离部分 | [汉堡 LGV ALKIS 官方边界](https://suche.transparenz.hamburg.de/dataset/alkis-verwaltungsgrenzen-hamburg27) |
| 巴塞罗那 | 10 个 Districtes；按区代码合并分离部分 | [市政府行政区资料](https://opendata-ajuntament.barcelona.cat/data/dataset/20170706-districtes-barris)及 AMB 地图服务 |
| 米兰 | 9 个 Municipi，2023 年测绘范围 | [米兰新 GIS 门户官方数据](https://gisportal.comune.milano.it/portal/home/item.html?id=476050069fbb473b9c0951ca4dfe4de2)，CC BY 4.0 |
| 北九州、熊本、静冈 | 7、5、3 个区，2023 年国土数值信息 | [NII / CODH Geoshape](https://geoshape.ex.nii.ac.jp/city/) |
| 蒙特利尔 | 19 个 Arrondissements；排除邻近独立城市 | [蒙特利尔市政府行政边界](https://donnees.montreal.ca/dataset/limites-administratives-agglomeration) |
| 渥太华、多伦多 | 24、25 个市议会选区；渥太华采用 2022—2026 届版本 | [渥太华官方地图](https://www.arcgis.com/home/item.html?id=8fc5ccafeb614db28c9367349fac0fab)、[多伦多开放数据](https://open.toronto.ca/dataset/city-wards/) |
| 温哥华 | 22 个社区规划区域，非行政区县 | [温哥华开放数据](https://opendata.vancouver.ca/explore/dataset/local-area-boundary/) |
| 洛杉矶、旧金山、芝加哥 | 15、11、50 个选区；版本分别为 2021、2022、2023 年 | [洛杉矶市政府](https://data.lacity.org/Housing-and-Real-Estate/LA-Council-Districts-Dec-2021/pxeu-7j74)、[DataSF](https://data.sf.gov/Geographic-Locations-and-Boundaries/Supervisor-Districts-2022-/f2zs-jevy)、[芝加哥市政府](https://data.cityofchicago.org/Facilities-Geographic-Boundaries/Boundaries-Wards-2023-/p293-wvbd) |

选区、统计区域和规划区域会明确显示类型，不能视为真正的行政区县。HTTPS 获取遇到 Windows 与 Python TLS 差异时，可在剩余下载预算内通过 Windows 系统证书验证的传输重试；不关闭证书校验。服务超时、限流或没有数据时仍保留失败原因。

### 日洛宾地区详细地图

白俄罗斯 `Zhlobin District · Homyel Region` 单独启用详细地图，保持已有地区选择 ID。按 [OSM 日洛宾地区关系 59167](https://www.openstreetmap.org/relation/59167) 获取 15 个乡级行政单位（сельсовет）和日洛宾市、Стрэшын 镇的真实多边形与当地名称；仅显示对应行政层级，不混入村庄轮廓。核对 17 个关系标识、国家、名称、行政层级、完整几何、与地区市界的包含关系和覆盖率。外轮廓及内部区域共用 WGS84 坐标，不对边界或线路单独缩放、平移。原始数据及成功地图缓存供搜索和线路背景复用，更新失败保留完整地图；获取日期与区划年份分别记录，未注明年份时不推断现行法定版本。

该地区目录原有 ZET 两条记录将萨格勒布交通数据错误标成白俄罗斯，并提供了跨国异常覆盖框。按 [ZET 官方 GTFS 页面](https://www.zet.hr/odredbe/datoteke-u-gtfs-formatu/669) 对明确 ID、原错误国家和实际下载域名同时匹配，修正这两条记录的城市/国家元数据，弃用错误覆盖框。日洛宾目录选择保留，采用真实行政范围筛选数据源，避免继续导入克罗地亚线路。

### 华沙详细地图

华沙改用 [OSM 华沙市界关系 336075](https://www.openstreetmap.org/relation/336075) 及其 18 个 `Dzielnice` 市辖区，保留波兰语区名。专用来源直接查询市内第 9 级行政区，不依赖只包含自治市外轮廓的全国 ADM 数据。逐项核对关系标识、TERYT 代码、名称、行政层级、WGS84 坐标、全部线段闭合、市内包含关系与覆盖率；缺失区或邻近行政单位不会被当作完整地图。

市界、分区、搜索预览和导入后的线路背景共用同一份地理数据与城市缓存，不单独缩放或平移任何图层。原始数据缓存有效期 30 天，刷新失败保留已有完整区划；OSM 数据版本时间与获取时间分别记录，不将获取年份标为法定区划年份。可用 `python -X utf8 warm_city_outlines.py --country PL --city 华沙` 更新实际目录项的地图缓存。

### 地图视野与 OSM 站名

地区地图和已保存城市有已匹配的城市地图时，默认视野以完整城市区域为中心并预留边距，跨城线路的远端站点不再将城市挤到角落；没有城市地图时按线路实际范围适配。所有图层使用统一地理比例，缩小视图仍可查看远端线路，复位回到城市视野。地图窗口变化时按实际宽高适配视野，滚轮锚点和拖动位置通过 SVG 屏幕坐标矩阵换算，站点圆圈仍按屏幕像素保持适中大小。

城市地图已有详细区域多边形时，仅绘制区域边界及名称，不再叠画粗略城市外轮廓，视野也按实际显示的区域与线路计算。仅有外轮廓时仍显示外轮廓。地区搜索预览、导入路线图与常住城市主界面共用该显示规则；行政匹配仍保留来源市界供身份和范围核对。

导入线路后保留所选城市的完整地图；线路范围仅用于补充周边背景，不裁掉城市内尚无线路经过的区域。API 与常住城市页面也沿用此规则。GTFS 地图范围取真实站点坐标，不使用目录覆盖框替代；保存前核对有效站点是否覆盖所选城市查询范围及适度缓冲，完全不覆盖时停止导入并保留之前的网络和预览地图。

目录中 Colibri 两条记录 `tdg-80463`、`tdg-81167` 与 STAS 两条记录 `tdg-81023`、`tdg-84143` 被错误定位到阿尔及利亚 Tindouf，并带有异常跨国覆盖框。结合明确记录 ID、原错误国家、发布者和下载地址，分别修正为法国图勒与圣艾蒂安，弃用错误覆盖框。依据[法国国家交通数据平台 Colibri 说明](https://transport.data.gouv.fr/datasets/fr-200052264-t0027-0000-1?locale=en)和[STAS 说明](https://transport.data.gouv.fr/datasets/horaires-du-reseau-stas)核对，保留原始 CSV；跨境运营的数据源不因其发布网站位于法国而一律移除。

`TransitMapColors.prepare` 在整个城市网络上按实际线路标识分配显示颜色。同一条线路的方向、支线保持一致，重复的来源颜色自动替换为该网络中未使用的可见颜色；已有独立来源色优先保留，白色和浅色仍执行背景对比度处理。站点、提示、图例及主界面共用这份显示配色，切换线路筛选不重新分配；原始 Feed 颜色不被改写。配色按城市线路数组缓存，不在每次缩放和拖动时重新计算。

OSM 查询在输出线路关系几何时同时输出其引用节点的标签；导入按节点 ID 关联真实站名，不能把关系成员的坐标当作完整站点记录。旧线路缓存可批量补取名称，结果保存到 `data/osm-stop-names.json`；已被删除的旧节点按原线路快照时间查自身历史版本，不以附近其他站的名字代替。名称修复保留站点 ID、原始经纬度、线路顺序和用户已有翻译；源本身确实无名称时显示明确的未命名标识。

OSM 站点记录与轨道几何分别保存。`geometry_paths` 按真实轨道成员 Way 分段绘制，不再因已有站点而忽略轨道，更不会用少数远距离站点拼出跨城直线，或将不连续轨道段串接为虚构线路。站点及名称保持独立用于点击选择；缺少真实几何时显示已有站点。地区 Canvas 与常住城市 SVG 共用该绘制规则。阿尔及尔已保存线路的几何从对应原始 OSM 缓存恢复，无需重新下载站点数据。

### 摩洛哥城市与国家列表

摩洛哥新增卡萨布兰卡、拉巴特、丹吉尔、非斯、马拉喀什、阿加迪尔、得土安的城市查询。按明确 Feed ID 和发布地址将 CasaTransport 目录元数据修正为卡萨布兰卡，符合 [Casatramway 官方服务说明](https://www.casatramway.ma/propos/qui-sommes-nous)；保留原始目录及停用状态，城市查询不代表每个城市均有可下载的有效 GTFS。

`morocco_boundaries.py` 使用固定 OSM 关系标识和 HCP 行政代码核对真实市界。卡萨布兰卡、拉巴特、丹吉尔、马拉喀什分别缓存 16、5、4、5 个市辖区；阿加迪尔和得土安显示真实自治市外轮廓。非斯已取得市界，六个内部行政区边界尚未完整取得，显示部分结果状态。几何保持 WGS84，预览与路线背景复用同一缓存；获取时间不作为法定区划年份。可运行 `python -X utf8 warm_city_outlines.py --country MA` 更新。

国家列表分别显示“摩洛哥王国 / Morocco · MA”和“摩纳哥公国 / Monaco · MC”，两者保留各自国家编码、城市与数据源。

`python -X utf8 audit_city_choices.py` 离线检查全部可选国家和城市的名称、选择标识、别名与查询范围，输出 `data/city-choice-audit.json`。拥有有效交通目录但缺少城市字段的国家可从固定 Natural Earth 首都名录补充城市查询；该位置仅作为查询参考，地图仍须取得真实行政多边形。目录结构检查不代表全球地图或交通源已逐一联网验证。边界查询保留国家与城市身份核对，并允许行政区面结果，避免仅查询聚落类型漏掉自治市；库马西增加其正式自治市名称别名。

### 葡萄牙地图与错误轮廓隔离

`portugal_boundaries.py` 按 CAOP 2025 官方行政代码匹配自治市（Municípios）及其下级行政区（Freguesias），数据来自 [DGT 官方 CAOP](https://www.dgterritorio.gov.pt/atividades/cartografia/cartografia-tematica/caop?language=pt) 的 [Esri Portugal 市界公共镜像](https://www.arcgis.com/home/item.html?id=f02058101f0d4a1987ff15674b90b757)和[下级行政区公共镜像](https://www.arcgis.com/home/item.html?id=cc53165a600449278a17ee2761c27c1f)。请求 WGS84，保留孔洞、岛屿和分离部分，核对市代码、分区代码、服务返回的总数、闭合坐标、包含关系与覆盖率。普通城市只读取市界，详细城市读取内部行政区；两个图层与交通线路共用同一经纬度变换。

波尔图使用市代码 `1312` 和市政府列出的 [7 个 Freguesias](https://www.cm-porto.pt/municipio/freguesias)，里斯本和法鲁分别缓存 24、5 个。已隔离原 geoBoundaries PRT ADM2 波尔图要素 `2272694B36422085880740`：该七顶点粗略面位于真实市界以北，曾误匹配邻市区域，不再作为市界、背景或更新失败时的保留结果。已解析的有效城市轮廓在重试内部边界时优先复用，避免被粗略全国备用层覆盖。

使用 `python -X utf8 warm_city_outlines.py --country PT --major-only` 可更新地区目录实际使用的首都及常用城市缓存。来源缓存保留 30 天，来源年份为 CAOP 2025，不将获取时间作为区划版本。

### 维尔纽斯内部行政区

维尔纽斯（Vilnius / Vilna）接入 [ID Vilnius 的市政府公开边界层](https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Vilniaus_miesto_ribos/MapServer/1)，加载完整 21 个 Seniūnijos 市内行政区及当地名称，并配置公开 ArcGIS 镜像作为备用。按完整数量和名称清单核对来源，返回 WGS84 几何，地图预览和线路背景共用缓存；来源未说明区划年份，不用下载年份代替。使用 `python -X utf8 warm_city_outlines.py --country LT --city Vilnius` 更新目录实际地图缓存。

通用 OSM 行政区查询的服务端工作内存从 24 MB 调整为 64 MiB，避免仅解析城市查询区域就触发需要 32 MB 的失败。响应下载仍限制为 24 MB，查询时长及本地下载期限维持原有上限；地理范围、行政层级和城市身份筛选不变。此次预算调整沿用已成功取得的区划缓存，不要求所有城市重新下载。

### 发罗拉自治市与行政单位

阿尔巴尼亚 Vlorë 的旧城区边界不代表 2015 年改革后的整个自治市。`albania_boundaries.py` 通过 [ASIG 官方 61 个自治市边界层](https://basemap.asig.gov.al/server/rest/services/Hosted/Kufijt%C3%AB_e_Nj%C3%ABsive_Administrative/FeatureServer/24) 核对现行自治市身份和范围，市界来源对应 2019 年公布范围，按国家、第三级行政层级、名称、INSPIRE 标识和选择位置匹配。阿尔巴尼亚通用市界备用改用该自治市层，避免将同名州县或改革前城区作为市界。

发罗拉详细地图显示 Vlorë、Orikum、Qendër Vlorë、Novoselë、Shushicë 五个下属行政单位，成员清单依据[市政府说明](https://vlora.gov.al/wp-content/uploads/2022/11/Raporti-Studimor-Bashkia-Vlore-2022.pdf)，真实多边形来自 OSM 的固定关系标识。核对五个行政代码、层级、所属自治市、全线段闭合、有效 WGS84 坐标及与官方市界的覆盖关系；不以地理编码返回的旧 Vlorë 单位作为整个自治市。显示边界采用同一份 OSM 快照的五个单位，其外缘构成地图轮廓，避免叠加不同测绘来源的外缘差异。保留真实坐标和实际下载地址，源未注明法定年份时不推断年份；搜索预览和线路背景共用完整五区缓存。

`python -X utf8 warm_city_outlines.py --country AL --city Vlorë` 可更新目录地图缓存。旧发罗拉城区及错误的地拉那州县缓存被隔离，不用于更新失败时的回退。

### 城市视野与跨城市线路

地区导入页与地区常住城市首页默认使用完整城市区划范围，并将跨城市线路裁切为该范围附近的路段。城市轮廓加载或地图范围切换时重新适配视野，避免沿用此前全线路范围的缩放和平移。地图与线路始终使用同一个经纬度投影，不移动真实站点或线路坐标。

“查看完整线路”按全部真实线路几何与站点范围适配；“返回城市范围”和地图重置恢复城市视图。新导入的主要城市同时保存独立的 selected_city_bounds，在行政区背景加载期间使用，避免长途线路先把城区视野拉大。此范围只是视野提示，实际区划仍来自真实多边形，不用矩形绘制城市边界。旧版已保存的首都及配置城市也通过本地城市资料补充视野提示，不需要重新导入线路。

### 阿联酋轨道数据与交通类型

阿布扎比的 OSM 缓存包含 Etihad Rail 的铁路线路，不能据此显示或宣称城市地铁网。解析器保留源 route 标签、英文线路名、运营机构和网络；使用真实站点端点与同一机构、网络和线路编号归并反向记录的计数，仍保留各方向的站点和轨道几何。已保存的 OSM 网络读取时从同源原始缓存补充类型，不必重新下载。

阿联酋选择列表新增迪拜，提供独立的“迪拜地铁与城市轨道”OSM 数据源，仅检索 subway、metro、light_rail、tram、monorail；铁路不参与该源的导入，明确标注 proposed / construction 等状态的关系不绘制。通用 OSM 源继续保留铁路，数据源卡片与导入地图说明其类型，未取得城市轨道时明确提示。迪拜地铁类型依据 [RTA 城市轨道说明](https://www.rta.ae/wps/portal/rta/ae/public-transport/metro-stations-map)。

2026-10-13 核查 Abu Dhabi GTFS mdb-1329：其 DMT pubftp 下载链接返回 weblink 不存在的 HTML，目录提供者也标记无法下载。保留目录记录和原地图，展示失效提示；下载器要求 GTFS 静态下载返回 ZIP，网页错误响应会尝试其他已列出的地址，不作为线路数据解析。来源恢复或提供新地址后可重新导入；没有用铁路代替城市公交。

### 迪拜城市底图与轨道叠加

旧 OSM 内部分区缓存只有 16 个外围社区，缺少沿海中心城区，不能代表迪拜详细地图。`dubai_boundaries.py` 接入 [Dubai Municipality 社区开放数据的 Esri 公开镜像](https://www.arcgis.com/home/item.html?id=ffe6c167f9174a49a98c3550f9e070e9)，取完整 222 个 Communities 的真实 WGS84 多边形及英语、阿拉伯语名称。镜像明确列出 dm_community-open 原始数据来源；未声明区划年份，不把上传或修改年份当作法定年份。

核对完整返回数量、唯一社区代码及 Business Bay、Al Ras、Al Rashidiya、Al Kifaf、Jabal Ali 等中心城区身份，保留原始共有边和海岸几何。地图预览、导入后的背景和常住城市首页共用同一份地图缓存。旧外围分区缓存不再作为迪拜详细地图回退。

默认视野聚焦沿海都市区，外围社区可在缩小时查看；不让缺失或外围地区的包围框决定地铁底图的视野。城市区划和轨道共用同一经纬度变换，没有移动站点或轨道几何。2026-10-13 对现存迪拜 OSM 城市轨道数据核对，222 区覆盖全部真实站点，实际线路数据保持不变。

可用 `python -X utf8 warm_city_outlines.py --country AE --city 迪拜` 更新同一地图缓存。

### 维也纳完整 GTFS 导入

Wiener Linien / Wiener Lokalbahnen 的 [Mobility Database mdb-648](https://mobilitydatabase.org/feeds/gtfs/mdb-648) 公开数据包超过原来的 80 MB 内存下载限制。这个已确认来源通过目录的公开 ZIP 镜像分块下载到本地，压缩包限制 256 MB、解压文件总量限制 2 GB；原始坐标、站名、日历和时刻均保留。下载缓存有效 24 小时，手动更新重新下载；解析缓存绑定完整文件 SHA-256 与解析版本。

超过 100 MB 的 stop_times 表使用 `data/timetables/gtfs-*.sqlite` 临时存储和压缩行程存储，避免将全部站点时刻、JSON 副本同时放入内存。城市 JSON 保存该时刻表文件的引用，查询按服务日期读取相关行程。备份这类城市时须同时保留引用的 SQLite 文件。

同一 Wiener Linien / WLB 机构、交通类型、公开线路编号的日期版本合并地图身份；不同站序、方向和终点仍分别展示。查询保留每趟行程的原 route_id、service_id 和完整事件，不改写运营日历。2026-10-13 发布包导入包含 4330 个站点记录、437705 趟行程及 8282022 条站点时刻；公开线路编号中有 U1、U2、U3、U4、U6 五条地铁，其他记录包括电车、公交、替代服务及日期版本，不代表全部服务同时运营。

排除法国 Nouvelle-Aquitaine / Pigma 的 Vienne 别名误匹配，并将目录误归奥地利的四个 OVapi gtfs-nl 来源按荷兰发布者身份纠正。维也纳搜索优先显示本地 Wiener Linien 来源，导入失败不会覆盖原地图。

### 堪培拉轻轨来源说明

`canberra_transit.py` 将旧 CMO 来源明确标注为 Gungahlin Place ↔ Alinga Street 的轻轨1号线快照，显示14个站点、站台名称和实际轨道几何；ACTO001 与 X1 / X2 区间服务归入同一公开线路，保留全部方向、站序及原始行程标识。地图默认保留完整城市统计区域并叠加轻轨，避免线路走廊范围裁掉原有地图；“查看完整线路”可聚焦线路。主线与区间服务使用同一物理线路身份的颜色，避免误认为三条独立轨道线路。

[Transport Canberra 开发者页面](https://www.transport.act.gov.au/contact-us/information-for-developers) 已将旧 CMO 静态及实时发布方式标记为 deprecated。旧包 feed_info 的有效范围为 2025-05-21 至 2026-05-21，历史查询必须同时满足发布者有效期和原运行日历；不将 calendar 中较远的截止日期当作当前时刻保证。当前 MyWay+ 来源按[官方访问指南](https://www.transport.act.gov.au/__data/assets/pdf_file/0005/2865398/MyWayPlus-GTFS-developer-access-guide-v1.2.pdf)使用 google_transit.zip 和 Basic 授权，支持在导入提示中输入批准的 client_id:client_secret 或完整 Basic 授权头，不保存凭据。没有获得开发者凭据时，不能核验或宣称已导入当前 MyWay+ 时刻表。

堪培拉搜索移除误归 ACT 的悉尼地铁、电车及市郊铁路实时来源；仍保留可能涉及跨地区交通的 NSW 州域来源，并明确其不是堪培拉轻轨专用。旧版、现行授权来源、实时更新和跨地区数据分别标明覆盖及用途。

城市目录中，缺少 bbox 的记录如果与当前国家唯一一个配置城市别名完全一致，则归入该城市；不再将 Canberra、Melbourne 另建为重复选项。有覆盖范围且与已配置城市冲突的记录继续独立处理。堪培拉保留原选择标识并合并14条目录记录，墨尔本合并12条；历史重复标识通过 legacy_ids 兼容搜索、导入与轮廓请求。不同名称的市议会 / 行政区域不因相邻或名称包含关系而合并。

### 明斯克市辖区边界

`minsk_boundaries.py` 使用 OSM 明斯克市关系59195及9个明确市辖区关系，从公开 API 的完整节点/道路/关系恢复边界，验证层级、地理位置、市内归属及至少90%的覆盖。避免2005年粗略全球市界过滤真实市辖区，以及 `boundary=administrative` 查询漏掉缺少该标签的第九区。仅匹配 Minsk / Минск / Мінск / 明斯克，周边明斯克地区保持独立；结果缓存30天，更新失败保留已取得的完整区划。当前9区覆盖率为100%，旧6个村镇结果已替换，原缓存留存备份。

### 圣保罗综合交通视图

`sao_paulo_transit.py` 将 SPTrans mdb-8 标为综合交通包，并为已保存及新导入网络提供默认地铁与铁路视图。按 GTFS route_type=1/2 筛选，不按名称推断运营状态；当前快照为16组原始线路编号、32个方向/支线。2239个公交方向/支线保留在完整包中，可选择单条公交或手动显示全部交通。线路按 route_id 归组、共享展示色和重复线段去重，城市区域背景不变，完整线路视图根据当前所选交通范围适配。翻译按当前筛选范围处理；纯轨道行程查询完成后保持轨道视图，公交行程可展开全部交通。

### 库里蒂巴 URBS 公交轨迹

`curitiba_transit.py` 修复 mdb-3225 的地图显示。发布者转换程序未将 `shape_id` 写入 trips，且从 shapes 中移除了原始线路编号；此前会退回站点直线连接。现在按 feed_info 的发布日期读取 C3SL/UFPR 同日 `shapeLinha`，使用原始 COD/SHP 关联，并要求首末站距轨迹端点不超过120米、全部站点按顺序距轨迹不超过100米；存在不同候选路径、无匹配或轨迹跳跃时仅显示站点。补充来源、日期、SHA256及匹配数量记录在质量报告与网络中。

当前2026-09-28快照保留309条公交、653个方向/支线，其中570个恢复真实轨迹，83个仅显示站点。默认按单条公交线路归组查看，方向和支线共用颜色、重复路径去重；全部交通可手动展开。城市区域背景保持原坐标。来源为公交网络，不标为地铁；未来重新导入应用同一规则。

### 布里斯班铁路视图

Translink SEQ mdb-3048 下载包虽然目录名称为 SEQ School Services，实际包含多种交通方式。按[发布者开放数据说明](https://translink.com.au/about-translink/open-data)标注为综合交通网络，布里斯班导入页默认仅显示 route_type=2 的铁路；可切换全部交通，完整公交、校车、轮渡、电车、行程和运行日历仍保留。

铁路按源 route_long_name 的起讫服务归组展示，反向端点对共用展示色和去重绘制线段。归组不是对公共铁路线路数量的推断；方向、区间和停车模式仍保留原标识供站点及时刻查询使用。铁路选择列表显示服务走廊，不再将数千条公交和所有停车模式同时列作铁路选项。城市背景保持完整，查看完整线路时按所选铁路范围适配，保持真实轨道坐标。

### 巴西利亚地铁导入

巴西利亚的地铁跨多个联邦区行政区域，城市名称查询不能可靠定位对应行政区关系。专用来源 `osm-urban-br-brasilia` 按实际地铁走廊查询 subway / metro 线路关系、轨道几何和命名站点，提供 Central ↔ Terminal Ceilândia 绿线和 Central ↔ Samambaia 橙线，保留4个方向；不混入其他铁路或宣称包含 GTFS 时刻表。运营支线身份参照 [Metrô-DF 公开报告](https://metro.df.gov.br/wp-content/uploads/2025/03/Publicacao-do-Balanco-Exercicio-findo-em-31-de-dezembro-de-2024-e-2023.pdf)。专用来源使用24小时成功查询缓存，手动更新重新请求；旧页面提交的原通用来源标识直接兼容到专用地铁查询及已成功缓存，避免再次执行无结果的同名行政关系查询。原首都选择标识和已有35个区域背景保持可用。

### DF no Ponto 公共线路来源

`brasilia_public_transit.py` 接入 [DF no Ponto 公共线路页面](https://dfnoponto.com.br/pesquisa-por-linhas/) 实际嵌入的 Bus2 / Mobilibus 查询接口。固定核对公开项目 Brasília, DF 的项目标识和坐标；只读取该页面使用的公开 project-details、routes、timetable 与 trip-details，不访问后台账户接口。公开目录包含928条公交和2条地铁，分别提供公交与地铁导入选项，与 OSM 地铁构成3个选项、2种发布来源。

保留公开路线编号、原始方向标识、站点名称及经纬度，并解码接口发布的真实道路/轨道几何；几何缺失时只显示真实站点，不补画直线。站序缺失或坐标无效的方向不跨错误站点连接，失败和部分导入在质量报告及来源卡中明确列出。公共接口没有完整 GTFS 运行日历和站点发车时刻，因此不生成运行日期、时刻或候车时间，也不冒称 GTFS / 实时源。

资源与成功解析结果缓存24小时。四个下载线程复用 HTTPS 连接，减少全网导入时反复建立 TLS 的开销；更新绕过缓存，失败保留已保存地图。发布平台未注明数据再分发许可，来源卡按实际说明，不将公开查询等同于开放许可证。SEMOB 的[现行线路报表页面](https://www.semob.df.gov.br/dados-do-sistema-de-transporte-publico-do-df/)可作为编号与运营覆盖的参考，PDF 报表未提供路线几何，不作为可绘图 GTFS 目录填充来源数量。


### 明斯克交通来源

`minsk_transit.py` 提供 OSM 地铁、有轨电车、无轨电车3个交通选项，明确来自同一社区数据提供方。按已确认的 route_master / network 标识递归读取公开 API full.json，补齐成员节点名称与坐标、道路几何，避免城市名称范围查询依赖 Overpass 超时。24小时资源和成功网络缓存，手动更新重新下载；失败保留原图。旧 osm-by-minsk 按钮兼容到专用地铁来源。

当前实际导入：地铁3线6方向、36个独立站名；有轨电车7组14方向、52个站名；无轨电车63组125方向、447个站名。无轨电车11个失效或不符合条件的关系未导入，记录质量报告和来源说明；这些数字表示社区收录范围，不保证当前完整运营网络。公交旧集合关系295203已被删除，不列为可用来源。均无静态时刻表及实时到站，未把官网时刻网页冒充GTFS。9个市辖区背景及真实坐标保持可用，电车按线路归组查看。


### 日洛宾地区导入与状态提示

导入状态和失败提示移动到地图正上方；长服务地址允许换行。`zhlobin_transit.py` 使用公开OSM地图中确认的公交关系，复用有界公共API下载和24小时缓存，7、11、23路保留6个方向、126个独立站点坐标，并按原始编号或源名称中的明确编号归组。旧通用轨道按钮兼容到可用公交，更新失败保留已保存地图。当前仅覆盖社区已收录部分，不宣称公交全网，不含时刻表。途经铁路6344026仅有一个停站成员，不足以导入，因此未作为可用铁路源提供；不补造停站顺序。原地区行政区背景保持可用。


### 百慕大 Hamilton 市界

`bermuda_boundaries.py` 按 OSM 行政关系2833628读取 City of Hamilton，校验 Q30985、市级 municipality 标签和百慕大市中心坐标，避免同名国家/地区以及 Hamilton Parish 混淆。公开API完整节点及道路构成市界，30天缓存且刷新失败保留成功几何。Hamilton 在 BM 内补充正式名称别名，并将当前地图能力标为真实市界（未接入经核实的内部分区），不重复请求不存在的区县结果。来源：https://www.openstreetmap.org/relation/2833628 。


### 百慕大完整底图与交通视图

`bermuda-coast-osm.json` 保存从公开OSM Map API分片读取、按端点闭合的natural=coastline几何（390段、342个闭合岛屿面）；不使用行政海域轮廓冒充陆地。未闭合片段不人为补线。底图以浅蓝表示海面、米色表示陆地，保留独立Hamilton市界与OSM署名，海岸线面不计入行政区数量，也不触发粗略市界隐藏逻辑。默认投影合并岛屿与完整交通范围，统一经纬度比例；路线不再仅裁取Hamilton附近。渡轮按源交通类型用虚线显示，公交用实线。原GTFS的常规公交、校车、渡轮方向/支线全部保留。海岸线来源及抓取时间在数据中保存；原Map API下载范围分片以避免50000节点上限。


### 索非亚交通类型筛选

`sofia_transit.py` 将 mdb-2848 标为综合交通网络，默认仅显示源GTFS中的 M1—M4 地铁。539个方向/支线、140条原始线路和时刻数据全部保留，可切换地铁、有轨电车、无轨电车、公交或全部交通，也可按原线路编号选单条服务；同线方向/支线共色并去重绘制。17个地铁方向中，未取得可用shape的记录仅显示真实站点，不以直线补造轨道。24个行政区及真实经纬度背景保留。交通类型过滤用于地图、翻译和键盘选站；纯地铁行程查询后维持地铁视图。


### 斯科普里官方自治市边界

`skopje_boundaries.py` 接入市政府 GIS 的 solarp/adminunits：第2层为10个自治市多边形，第3层为合并后的市界，查询 outSR=4326。按10个已核对 municipality_code 验证身份、名称、空间归属及至少95%的市界覆盖；不混用旧城市建成区或统计区域轮廓。第3层合并结果继承了 Saraj 属性行，外界名称明确用 City of Skopje，不误标为Saraj。边界服务未注明区划年份，未自行指定年份或开放许可证。成功缓存30天，服务更新失败保留已取得完整边界；已替换原两份Skopje轮廓缓存并保存备份。来源：https://gisportal.skopje.gov.mk/arcgis/rest/services/solarp/adminunits/MapServer 。


### 布鲁塞尔 STIB/MIVB 官方城市交通

- `brussels_transit.py` 维护 STIB/MIVB 的当前官方 GTFS 入口：`https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/stibmivb/static`。旧 Opendatasoft ZIP 地址于 2026-10-15 返回 404，目录 mdb-1088 被标记 inactive，因此城市搜索单独补入已确认的新官方入口，保留既有来源 ID。
- 官方源置顶，默认显示地铁；可切换电车、公交、单条线路及全部交通。同线方向归组，所有方向与时刻表保留。TEC 明确标注为瓦隆地区交通，避免将大范围覆盖框误认为布鲁塞尔城市网络。
- 2026-10-15 实际官方包：87 个 route（4 地铁、18 电车、65 公交），578 个方向／支线，其中 565 个有 GTFS shapes；4 条地铁共 47 个方向／支线均有轨迹。13 个无轨迹方向仅显示站点，不补造直线。
- 该包 feed_info 有效期为 2026-10-12 至 2026-11-08，官方 HTTP Last-Modified 为 2026-10-15。未将静态时刻表称为实时数据。官方 ZIP 与来源回执缓存于 `data/source-cache/brussels-stib-official.*`，有效 24 小时，刷新后重取，另有 Mobility Database 同源镜像下载地址。
- 布鲁塞尔旧 TEC 导入已备份到 `data/import-backups/brussels-before-stib-official.json`；城市现已切换官方 STIB 数据，常住城市偏好不变。
- 官方数据说明与署名要求：<https://data.belgianmobility.io/en/data.html?agency=stibmivb>。保留 STIB/MIVB 发布者、数据日期和来源链接。


### 安特卫普范围与大包卡顿修复

- 截图中的 mdb-686 是 SNCB 全国／跨境铁路，51,989 个时刻表方向、926,090 条站点记录不代表市内线路。`antwerp_transit.py` 只保留停靠安特卫普及邻近范围 [4.2,51.1,4.55,51.4] 的方向。大区铁路概览取每个 route/direction 的最长代表方向；完整相关方向与时刻表留在服务端。旧全国数据备份为 `data/import-backups/antwerp-before-city-scope.json`。
- 缺少 GTFS shapes 的线路设为空轨迹，禁止直连站点冒充铁路。全国铁路公开响应从 51,989 个方向缩减至 303 个代表方向、约 1.8 MB。市区背景请求使用城市范围，避免为跨境终点抓取整个欧洲背景。
- De Lijn 官方包取自 `https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/delijn/static`，2026-10-15 实际下载压缩包约 210 MB，stop_times 解压约 1.7 GB。下载及城市筛选均流式读写磁盘，不把整个表加载进内存。只提取 route_type=0 且班次停靠安特卫普附近的电车，保留该班次全站序、真实 shapes、完整运行日历与静态时刻表，不包含全弗兰德公交。
- 城市 GTFS 子集缓存 `data/source-cache/antwerp-delijn-city-trams.zip` 约 8.7 MB，有效 24 小时；强制刷新重下原包并重新提取。此次子集 24 个有方向的 route、12 个线路编号（1、2、4、6、7、8、10、11、12、24、A3、A9），29,663 个班次；157 个方向/支线保留在服务端，地图仅接收双向 24 个有真实轨迹的代表方向。同一编号双向共用颜色和选择组。
- 安特卫普现已导入官方电车城市子集，地图保留原有市辖区；全国铁路仍可另选。常住城市偏好不变。
- 前端避免先生成完整方向下拉列表再覆盖为分组列表；networkBounds 改为遍历坐标，去除全网坐标 flatMap 的临时大数组。前端缓存版本 `20261015-antwerp-city-view`。

- 纠正目录 Antwerp 城市查询范围误用跨欧洲 GTFS 覆盖框的问题；保留既有城市 ID，搜索改用市区附近范围。由于旧 De Lijn 目录入口未出现在可用目录结果中，单独补入已验证的官方城市子集入口并置顶。最终公开电车响应约 323 KB。


### Arlon 本地线路导入（2026-10-19）

- 修正 Arlon 目录查询范围误用跨境数据包 bbox 的问题，保留城市 ID `b852b280d69df1c030c72f20`，改用实际市域附近 [5.677,49.621,5.911,49.728]。Eurostar 欧洲大覆盖框不代表在 Arlon 停站，城市搜索排除该来源；旧页面提交 Eurostar 时明确拒绝并保留原图。
- `arlon_transit.py` 置顶 TEC 官方城市子集（兼容 mdb-1212 ID），从 `https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/tec/static` 实际下载当前官方 GTFS，不依赖发生 500/超时的 Overpass。接入已有磁盘流式筛选器，按实际站点筛选停靠市域的公交班次，保留全站序、跨市终点、原 shapes 及运行日历。
- 此次 TEC feed_version=20261018；原包约 92 MB，城市 GTFS 子集约 3 MB，42 个 route、3,109 个班次、157 个方向／支线。地图展示 78 个有真实轨迹的代表方向，完整相关方向与时刻表留在服务端；日历范围 2026-10-01 至 2027-01-16，静态时刻表不含实时延误。
- 地图保留 Arlon 原有区域边界，背景只查询市域，按公交线路选择双向与支线。SNCB 来源仅保留实际停靠 Arlon 附近的服务；缺少轨迹时仅显示站点，不补造铁路。
- 已导入城市 `city-5c4d234b6d4d0d5c9646ff84`，错误 Eurostar 导入备份到 `data/import-backups/arlon-before-tec-city.json`，常住城市偏好不变。源包、城市子集与来源回执缓存于 `data/source-cache/arlon-tec-*`，24 小时复用，强制刷新重新下载提取。
- 署名与许可说明：<https://data.belgianmobility.io/en/data.html?agency=tec>。磁盘筛选器在 `antwerp_transit.py` 新增可选城市配置，安特卫普默认配置保持原语义。

- 2026-10-19 Arlon 显示跟进：默认改为 42 条市域公交概览，可切换 GTFS 中标注 ligne urbaine 的 A–E 市中心线路组；下拉标签显示乘客线路编号，不暴露 gr:tec 内部 ID。仅需市区背景时直接读取同城 outline，不再通过带跨市班次的 boundaries 请求反复补取周边背景。全部原始站点距离其 GTFS 轨迹最近顶点不超过约 7 米，未发现坐标偏移。前端资源版本 20261019-arlon-overview。


### 雷克雅未克公交与海岸背景（2026-10-19）

- 截图的35/36路服务 Kópavogur，不能以是否在 Reykjavík 行政区中判断路线在陆地或海上。原背景只有 Reykjavík 10分区，缺少邻市和海岸陆地。
- `reykjavik_map.py` 接入 Reykjavíkurborg 官方 LUKR Strond_flakar：<https://lukrgatt.reykjavik.is/server/rest/services/OpinGognGrunngogn/Strond_flakar/FeatureServer/0>。按官方 TEGUND 3=Land、4=Eyjar、5=Flugvellir 提取陆地，不把行政水域当陆地；海水浅蓝、陆地米色，海岸几何采用3米 Douglas-Peucker简化。原始官方数据保留于 `data/boundaries/reykjavik-land.json`。
- 邻市边界取官方 Borgarvefsja MapServer/15（SVF域），补充 Kópavogur、Seltjarnarnes、Garðabær、Hafnarfjörður、Mosfellsbær，保留原 Reykjavík 10分区，注明这些是邻市而不是 Reykjavík 内部分区。原分区种子保存为 `reykjavik-districts-osm.json`，旧outline与网络均有 import-backups 备份。官方背景缓存30天，刷新失败可继续使用上次完整数据。
- 已核对35、36、4、101路：全部站点及每15个轨迹点抽样均在官方陆地面内。这项核对不是全冰岛所有线路逐米审查；线路未被强行移动、裁成行政区内或改造为沿海直线。
- 当前全国 GTFS 保留215个方向；默认按实际站点范围 [-22.08,63.97,-21.38,64.33] 显示首都地区123个方向、35个原始线路标识，仍可切换全部与单条线路。官方静态源核对：<https://opendata.straeto.is/data/gtfs/gtfs.zip>，HTTP Last-Modified=2026-10-14。
- 仅需市区背景时直接加载outline；陆地面不计算文字锚点，减少海岸碎片的渲染开销。前端缓存版本20261019-reykjavik-coast。


### Białystok 29个社区分区（2026-10-20）

- `bialystok_boundaries.py` 为 Białystok 单独加载社区分区 osiedla，市界固定 OSM relation 1429268（TERYT 2061、Wikidata Q761、admin_level=6），29个社区固定 relation ID、波兰语名称与 admin_level=9，包含2021年设立的 Bagnówka。不使用周围 powiat/gmina 或地籍 obręby 替代社区。
- 2026-10-20 实际取得市界及29个社区完整面几何，所有社区通过市界包含关系，采样覆盖率为1.0。保存于 `data/boundaries/bialystok-osiedla-osm.json`。当前原始几何来自 OSM；城市官方目录用于核对社区制度与名称，不将几何冒称为官方发布。
- 原先只有2017年外轮廓的 `outline-9cc51701790ae752295c377a.json` 已替换，旧文件备份于 `data/import-backups/bialystok-before-osiedla-outline.json`。显示“社区分区（Osiedla）”，兼容线路叠加的WGS84坐标。
- 完整缓存30天；刷新只请求固定的市界+29社区，校验身份、数量、覆盖后原子替换；在线失败保留上次完整结果。
- 依据：市政府社区地图与目录 <https://cas.bialystok.pl/pl/budzetobywatelski/budzetobywatelski2019/pomocnik/>；Bagnówka第29社区的官方决议 <https://bip.bialystok.pl/wladze/rada_miasta_bialystok/uchwaly_rady_miasta_bialegostoku/kadencji20182023/uchwala-nr-xl-599-21.html>；几何与许可 <https://www.openstreetmap.org/relation/1429268>。


### Bydgoszcz及重点城市分区检查（2026-10-20）

- `bydgoszcz_boundaries.py` 使用市政府当前社区地图 <https://www.bydgoszcz.pl/apps/osiedla-mapa/> 的29个社区议会分区（`data/graniceradosiedli_2.js`）及同源市界（`data/granicamiasta_3.js`）。社区名称与官方名单核对，保留波兰语；“Terenów Nadwiślańskich”按官方名录显示为“Tereny Nadwiślańskie”。不是地籍分区、选举区或周围县。
- 官方市界字段 date_created=2024-03-20；社区图层未注明年份。官方社区面仅覆盖约86%的市界采样范围，但29个分区均已取得，故保留同源市界显示其余范围，不补造区划或用虚假面填满。`keep_city_outline`仅在这种来源明确的场景保留精确市界。
- 替换 `outline-84e783aebb973178eabd4490.json`，旧图备份 `data/import-backups/bydgoszcz-before-official-osiedla.json`。原始官方图层缓存30天，在线失效时保留缓存；后续名称、数量或空间范围变化会显式报错。
- 本次重新检查76个国家/地区的2266个城市条目，其中287个首都/主要/常用城市列入重点清单，并联网复查13个重点条目（12个城市名称，Krakow有两个目录条目）。新确认 Stockholm 11个区域、Bucharest 6个区可完整显示；其他抽查未在本轮时限取得完整分区，仍保留为外轮廓/待核对，不能推断这些城市不存在区划。
- 详细结果：`data/city-boundary-audit.json`、`data/city-boundary-checklist.md`。完整行政/社区区域与统计、选举等其他细分分别计数。审计排除海岸陆地背景面，并对Bydgoszcz官方源定义的覆盖范围明确提示，不误报为缺少社区。
- 前端资源缓存版本20261020-bydgoszcz-osiedla。未修改交通时刻表或常住城市偏好。

### Elbląg 地籍区地图
- Elbląg 市政府资料说明，该市没有法定区县或行政 Osiedla。地图用 PRG 中的34个地籍登记区（obręby ewidencyjne）绘制内部边界，但不将它们的数字编号显示为地名。
- 市界与34区几何来自 GUGiK 国家边界登记服务的 Elbląg 行政单元及地籍区图层；代码锁定 `286101_1.0001` 至 `286101_1.0034`，校验数量、位置和城市覆盖率后加载。当前抽样覆盖率为1.0。
- 地名点采用市政府“Części miasta”WFS 中13处有名称的城市部分，与地籍区边界不作一一对应；其余没有可靠名称的位置保持无标签。PRG 服务未提供地籍分区的年份。原始 PRG 响应缓存在 `data/boundaries/elblag-prg-city.json` 和 `data/boundaries/elblag-prg-obreby.json`，30天刷新一次。
- 依据：Elbląg 官方材料说明没有行政区划 <https://bip.elblag.eu/attachments/download/6771>；GUGiK PRG <https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/>；PRG 矢量服务 <https://wody.gios.gov.pl/arcgis/rest/services/Geoportal/GIOS_prg/MapServer>；市政府地名 WFS <https://portalmapowy.elblag.eu/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=esip:sip_mapa_v_195_miejscowosc>。


## 存储清理与导入去重

首页和地区数据源页右上角的“清理存储”会先扫描并列出可清理空间，再执行清理。
默认回收无引用且超过 24 小时的旧时刻表、过期临时文件，以及不在城市目录内超过 7 天的旧城市图包/图标。
有效行政区边界、内置快照、已保存城市、导入备份和被任何城市/备份/解析缓存引用的时刻表均保留。
下载缓存需单独勾选，清除后再次导入需要联网；旧测试截图与日志可单独选择清理。

服务每天自动尝试一次保守回收，导入和回收互斥；质量报告保留完整统计，明细每类最多 50 条、每份最多 2000 条。
已保存的 GTFS / OSM 导入结果按数据内容、来源配置、城市范围和解析器版本复用；相同内容不反复生成时刻表和质量报告。
地区数据源最多显示 5 个，优先城市专用、匹配覆盖范围、已成功保存及免密静态来源；原始目录不删除，旧城市仍可直接更新原来源。

验证：`python -m unittest discover -s tests -p test_storage.py`。
