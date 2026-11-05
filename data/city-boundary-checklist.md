# 城市地图逐项筛查清单

生成时间：2026-10-20 14:35:57 +0800

目录：76 个国家/地区，2266 个城市/地区。

首都、主要或常用城市：287 个；已有符合检查的细分地图 111 个，仍需复查或补充 176 个；已记录联网检查 176 个。

其中，行政区划地图 91 个，明确标注为选区、统计或规划等分区的地图 20 个。后者不作为行政区县。

其余城市按既定规则只要求外轮廓。本轮对全部目录检查本地记录，联网补查集中于需要详细地图且未通过检查的城市。

检查项目：实际返回数量、区域名称、WGS84 坐标、闭合边界、重复几何、内部覆盖率、城市身份及目录范围。联网失败表示本次限时请求失败，不证明该城市不存在真实区划。

| 国家代码 | 城市/地区 | 状态 | 区域数 | 区域类型 | 原因/说明 | 来源 |
| --- | --- | --- | ---: | --- | --- | --- |
| AE | Abu Dhabi | 通过 | 47 | 区县等行政区 | 城市轮廓及 47 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| AE | 迪拜 | 通过 | 222 | 社区行政区（Communities） | 默认聚焦迪拜沿海都市区；外围社区保留真实坐标，缩小地图可查看。边界来自市政府开放数据的公开镜像，源未注明区划年份。 | [来源](https://www.arcgis.com/home/item.html?id=ffe6c167f9174a49a98c3550f9e070e9) |
| AL | Tiranë | 仅外轮廓 | 0 | 区县等行政区 | HTTP Error 429: Too Many Requests | [来源](https://basemap.asig.gov.al/server/rest/services/Hosted/Kufijt%C3%AB_e_Nj%C3%ABsive_Administrative/FeatureServer/24) |
| AL | Vlorë | 通过 | 5 | 下属行政单位（Njësitë Administrative） | 已加载发罗拉自治市 5 个下属行政单位的真实边界及名称。 | [来源](https://www.openstreetmap.org/copyright) |
| AR | 布宜诺斯艾利斯 | 通过 | 15 | 市辖区（Comunas） | 已取得 15 个区、自治市等区域的边界与名称。 | [来源](https://data.buenosaires.gob.ar/dataset/comunas) |
| AT | 维也纳 | 通过 | 23 | 市辖区（Bezirke） | 已取得 23 个区、自治市等区域的边界与名称。 | [来源](https://www.data.gv.at/katalog/dataset/2ee6b8bf-6292-413c-bb8b-bd22dbb2ad4b) |
| AU | Adelaide City Council | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3254 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| AU | Brisbane City | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3416 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| AU | City of Darwin | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3326 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| AU | 堪培拉 | 通过 | 10 | 统计区域（SA3，非行政区） | 已加载官方都市区与 10 个统计区域（SA3，非行政区）的边界及名称。 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| AU | 墨尔本 | 部分区域 | 30 | 地方政府辖区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| AU | 布里斯班 | 通过 | 8 | 地方政府辖区 | 已加载官方都市区与 8 个地方政府辖区的边界及名称。 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| AU | 悉尼 | 通过 | 34 | 地方政府辖区 | 已加载官方都市区与 34 个地方政府辖区的边界及名称。 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| AU | 珀斯 | 通过 | 32 | 地方政府辖区 | 已加载官方都市区与 32 个地方政府辖区的边界及名称。 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| AU | 阿德莱德 | 部分区域 | 20 | 地方政府辖区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services) |
| BA | Sarajevo | 尚未联网检查 | 0 | — | — | — |
| BE | Antwerp | 通过 | 10 | 市辖区（Districten） | 市政府市辖区范围，包含 2025 年并入的 Borsbeek 区。 | [来源](https://www.arcgis.com/home/item.html?id=8a36fae23d574f9ba0c26ba16747da0e) |
| BE | Arlon | 通过 | 7 | 区县等行政区 | 城市轮廓及 7 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| BE | 布鲁塞尔 | 通过 | 19 | 区县等行政区 | 城市轮廓及 19 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| BG | Pleven | 通过 | 25 | 市镇领土（землища） | 显示自治市下属市镇领土（землища），名称与隶属关系采用 2025 年官方名录；这些区域不是城区街道分区，边界服务未注明区划年份。 | [来源](https://inspireportal.egov.bg/geonetwork/srv/api/records/c56d8289-c61c-4233-9803-fe30c6ba81de/formatters/xml) |
| BG | Sofia | 通过 | 24 | 城区行政区（райони） | 自治市范围；名称与隶属关系采用 2025 年官方名录，边界服务未注明区划年份。 | [来源](https://inspireportal.egov.bg/geonetwork/srv/api/records/c56d8289-c61c-4233-9803-fe30c6ba81de/formatters/xml) |
| BO | La Paz | 尚未联网检查 | 0 | — | — | — |
| BO | Sucre | 尚未联网检查 | 0 | — | — | — |
| BR | Brasilia | 通过 | 35 | 区县等行政区 | 城市轮廓及 35 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| BR | Região Metropolitana de Belo Horizonte | 通过 | 9 | 区县等行政区 | 城市轮廓及 9 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| BR | Região Metropolitana de Curitiba | 部分区域 | 63 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| BR | Região Metropolitana de São Paulo | 通过 | 96 | 行政区（Distritos） | 已取得 96 个行政区（Distritos）的真实边界及名称。 | [来源](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/51f75eab-6d90-451e-9f80-c21c1ac72630) |
| BR | 圣保罗 | 通过 | 96 | 行政区（Distritos） | 已取得 96 个行政区（Distritos）的真实边界及名称。 | [来源](https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/51f75eab-6d90-451e-9f80-c21c1ac72630) |
| BR | 里约热内卢 | 通过 | 33 | 行政区域（Regiões Administrativas） | 已取得 33 个行政区域（Regiões Administrativas）的真实边界及名称。 | [来源](https://www.arcgis.com/home/item.html?id=c457e8eef54f44e2acf18c148cf1731c) |
| BY | Minsk | 通过 | 9 | 市辖区 | 已加载明斯克市界及9个市辖区边界与名称。 | [来源](https://www.openstreetmap.org/relation/59195) |
| BY | Zhlobin District | 通过 | 17 | 乡级行政单位、市与镇 | 15 个乡级行政单位及日洛宾市、Стрэшын 镇；保留当地名称。来源未注明区划年份。 | [来源](https://www.openstreetmap.org/relation/59167) |
| CA | Calgary | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Charlottetown | 仅外轮廓 | 0 | — | HTTP Error 500: Internal Server Error | [来源](https://www.openstreetmap.org/copyright) |
| CA | Fredericton | 部分区域 | 4 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Halifax | 部分区域 | 10 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Quebec City | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Regina | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| CA | St. John's | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Victoria | 通过 | 12 | — | 城市轮廓及 12 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Whitehorse | 部分区域 | 2 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| CA | Winnipeg | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| CA | Yellowknife | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| CA | 多伦多 | 通过 | 25 | 市议会选区（Ward，非区县） | 市政府现行 25 选区数据；保留官方名称，选区不冒充行政区县。 | [来源](https://open.toronto.ca/dataset/city-wards/) |
| CA | 渥太华 | 通过 | 24 | 市议会选区（Ward，非区县） | 2022—2026 届市议会选区，保留官方名称；当地选区不称作行政区县。 | [来源](https://www.arcgis.com/home/item.html?id=8fc5ccafeb614db28c9367349fac0fab) |
| CA | 温哥华 | 通过 | 22 | 社区规划区域（非行政区） | 市政府公布的 22 个社区规划区域，保留官方名称；非行政区县。 | [来源](https://opendata.vancouver.ca/explore/dataset/local-area-boundary/) |
| CA | 蒙特利尔 | 通过 | 19 | 市辖区（Arrondissements） | 仅显示蒙特利尔的 19 个市辖区，邻近独立城市不作为该市内部区划。 | [来源](https://donnees.montreal.ca/dataset/limites-administratives-agglomeration) |
| CG | Brazzaville | 尚未联网检查 | 0 | — | — | — |
| CH | Basel | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3384 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| CH | Bern | 通过 | 6 | 区县等行政区 | 城市轮廓及 6 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| CH | 日内瓦 | 部分区域 | 10 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| CH | 苏黎世 | 通过 | 12 | 市辖区（Stadtkreise） | 已取得 12 个市辖区（Stadtkreise）的真实边界及名称。 | [来源](https://data.stadt-zuerich.ch/dataset/geo_stadtkreise) |
| CL | Santiago | 仅外轮廓 | 0 | 区县等行政区 | The read operation timed out | [来源](https://www.geoboundaries.org/api.html) |
| CL | Temuco | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| CN | 上海 | 通过 | 16 | — | 已取得城市及 16 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 北京 | 通过 | 16 | 区县行政区 | 北京行政区背景 · 16 个地区 | — |
| CN | 南京 | 通过 | 11 | — | 已取得城市及 11 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 天津 | 通过 | 16 | — | 已取得城市及 16 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 广州 | 通过 | 11 | — | 已取得城市及 11 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 成都 | 通过 | 20 | — | 已取得城市及 20 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 杭州 | 通过 | 13 | — | 已取得城市及 13 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 武汉 | 通过 | 13 | — | 已取得城市及 13 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 深圳 | 通过 | 9 | — | 已取得城市及 9 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 苏州 | 通过 | 9 | — | 已取得城市及 9 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 西安 | 通过 | 13 | — | 已取得城市及 13 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 郑州 | 通过 | 12 | — | 已取得城市及 12 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 重庆 | 通过 | 38 | — | 已取得城市及 38 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CN | 青岛 | 通过 | 10 | — | 已取得城市及 10 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| CO | Bogota | 尚未联网检查 | 0 | — | — | — |
| CR | San Jose | 尚未联网检查 | 0 | — | — | — |
| CY | Nicosia | 获取失败 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3385 milliseconds   | — |
| CZ | Brno | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| CZ | Olomouc | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| CZ | Plzeň | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3340 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| CZ | 布拉格 | 通过 | 112 | 内部区域（源未标明类型） | 城市轮廓及 112 个内部区域（源未标明类型）边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| DE | Cologne | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3326 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| DE | Mannheim | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| DE | 慕尼黑 | 通过 | 25 | 市辖区（Stadtbezirke） | 已取得 25 个市辖区（Stadtbezirke）的真实边界及名称。 | [来源](https://geoportal.muenchen.de/portal/opendata/) |
| DE | 柏林 | 通过 | 12 | 市辖区（Bezirke） | 已取得 12 个区、自治市等区域的边界与名称。 | [来源](https://gdi.berlin.de/services/wfs/alkis_bezirke?request=GetCapabilities&service=WFS) |
| DE | 汉堡 | 通过 | 7 | 市辖区（Bezirke） | 已取得 7 个市辖区（Bezirke）的真实边界及名称。 | [来源](https://suche.transparenz.hamburg.de/dataset/alkis-verwaltungsgrenzen-hamburg27) |
| DE | 法兰克福 | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| DK | 哥本哈根 | 通过 | 10 | 市辖区（Bydele） | 已取得 10 个市辖区（Bydele）的真实边界及名称。 | [来源](https://www.kk.dk/om-kommunen/fakta-og-statistik/kort-og-data) |
| DZ | Algiers | 部分区域 | 53 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.geoboundaries.org/api.html) |
| EE | Pärnu | 尚未联网检查 | 0 | — | — | — |
| EE | Tallinn | 通过 | 8 | 区县等行政区 | 城市轮廓及 8 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| EE | Tartu | 尚未联网检查 | 0 | — | — | — |
| EG | Cairo | 部分区域 | 42 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| EG | Portsaid | 部分区域 | 10 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.geoboundaries.org/api.html) |
| ES | Las Palmas de Gran Canaria | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3305 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Murcia | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3410 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Oviedo | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3434 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Palma | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| ES | Pamplona | 通过 | 16 | — | 城市轮廓及 16 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| ES | Santa Cruz de Tenerife | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| ES | Seville | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3394 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Toledo | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3299 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Valencia | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3278 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Valladolid | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3257 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | Vitoria-Gasteiz | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| ES | Zaragoza | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3407 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ES | 巴塞罗那 | 通过 | 10 | 市辖区（Districtes） | 按官方区代码合并同一区域的分离部分，共 10 个市辖区；边界服务未注明区划年份。 | [来源](https://opendata-ajuntament.barcelona.cat/data/dataset/20170706-districtes-barris) |
| ES | 马德里 | 通过 | 21 | 市辖区（Distritos） | 已取得 21 个区、自治市等区域的边界与名称。 | [来源](https://datos.madrid.es/dataset/300497-0-distritos-municipales-madrid) |
| ET | Addis Ababa | 通过 | 10 | 区县等行政区 | 城市轮廓及 10 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| FI | Hämeenlinna | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3371 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | Kouvola | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3392 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | Kuopio | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3255 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | Mikkeli | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3352 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | Oulu | 通过 | 95 | — | 城市轮廓及 95 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| FI | Rovaniemi | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3268 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | Turku | 部分区域 | 82 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.geoboundaries.org/api.html) |
| FI | Vaasa | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3438 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| FI | 赫尔辛基 | 仅外轮廓 | 0 | 区县等行政区 | The read operation timed out | [来源](https://www.geoboundaries.org/api.html) |
| FR | Ajaccio | 通过 | 24 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Amiens | 通过 | 58 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Besançon | 通过 | 52 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Bordeaux | 通过 | 88 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Dijon | 通过 | 66 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Lille | 通过 | 110 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Limoges | 通过 | 56 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Lyon | 通过 | 9 | 市辖区（Arrondissements municipaux） | 已取得 9 个市辖区（Arrondissements municipaux）的真实边界及名称。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Marseille | 通过 | 16 | 市辖区（Arrondissements municipaux） | 已取得 16 个市辖区（Arrondissements municipaux）的真实边界及名称。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Metz | 通过 | 49 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Nancy | 通过 | 43 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Nantes | 尚未联网检查 | 0 | — | — | — |
| FR | Poitiers | 通过 | 41 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Rennes | 通过 | 93 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | Strasbourg | 通过 | 116 | 街区统计区域（IRIS，非行政区） | 采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。 | [来源](https://geo.api.gouv.fr/decoupage-administratif/communes) |
| FR | 巴黎 | 尚未联网检查 | 0 | — | — | — |
| GB | Glasgow City | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| GB | Manchester | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.openstreetmap.org/copyright) |
| GB | 伦敦 | 尚未联网检查 | 0 | — | — | — |
| GE | Tbilisi | 尚未联网检查 | 0 | — | — | — |
| GH | Accra | 尚未联网检查 | 0 | — | — | — |
| GH | Kumasi | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.geoboundaries.org/api.html) |
| HK | 香港 | 通过 | 18 | — | 已取得城市及 18 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| HN | Tegucigalpa | 尚未联网检查 | 0 | — | — | — |
| HR | Zagreb | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| HU | Budapest | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| HU | Miskolc | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3379 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| HU | Nyíregyháza | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| HU | Pécs | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| HU | Szombathely | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3228 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| ID | 雅加达 | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| IE | 都柏林 | 通过 | 11 | 地方选区（非区县行政区） | 本次更新未取得更完整的内部区划，已保留原有详细地图。 | [来源](https://www.openstreetmap.org/copyright) |
| IL | Jerusalem | 尚未联网检查 | 0 | — | — | — |
| IN | Hyderabad | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| IN | 孟买 | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3225 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| IN | 德里 | 部分区域 | 2 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.geoboundaries.org/api.html) |
| IS | Reykjavik | 通过 | 15 | 雷克雅未克分区及周边自治市 | 浅蓝为海水，米色为陆地；保留雷克雅未克10个分区，并补充 Kópavogur 等5个邻市。市界外公交不等于线路在海上；海岸线按官方数据绘制。 | [来源](https://lukrgatt.reykjavik.is/server/rest/services/OpinGognGrunngogn/Strond_flakar/FeatureServer/0) |
| IT | Bologna | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 2610 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| IT | Florence | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 2310 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| IT | Genoa | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.geoboundaries.org/api.html) |
| IT | Naples | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| IT | Palermo | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| IT | Trento | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3297 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| IT | Venice | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.geoboundaries.org/api.html) |
| IT | 米兰 | 通过 | 9 | 市辖区（Municipi） | 已取得 9 个市辖区（Municipi）的真实边界及名称。（2023 年范围） | [来源](https://gisportal.comune.milano.it/portal/home/item.html?id=476050069fbb473b9c0951ca4dfe4de2) |
| IT | 罗马 | 通过 | 15 | 市辖区（Municipi） | 已取得 15 个区、自治市等区域的边界与名称。 | [来源](https://geoportale.comune.roma.it/servizi/) |
| IT | 都灵 | 通过 | 9 | — | 城市轮廓及 9 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| JP | Aomori | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3254 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Gifu | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3316 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Kagoshima | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3454 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Kanazawa | 部分区域 | 15 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.geoboundaries.org/api.html) |
| JP | Kitakyushu | 通过 | 7 | 市辖区（区） | 本次更新未取得更完整的内部区划，已保留原有详细地图。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/40_city.html) |
| JP | Kochi | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3241 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Kumamoto | 通过 | 5 | 市辖区（区） | 本次更新未取得更完整的内部区划，已保留原有详细地图。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/43_city.html) |
| JP | Maebashi | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3420 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Nagano | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3429 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Shizuoka | 通过 | 3 | 市辖区（区） | 本次更新未取得更完整的内部区划，已保留原有详细地图。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/22_city.html) |
| JP | Tokushima | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3274 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Tomakomai | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3436 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Toyama | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3284 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Tsu | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3241 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | Yamagata | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3308 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| JP | 东京 | 通过 | 23 | 区县行政区 | 东京行政区背景 · 23 个地区 | [来源](https://geoshape.ex.nii.ac.jp/city/) |
| JP | 京都 | 通过 | 11 | 市辖区（区） | 已取得 11 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/26_city.html) |
| JP | 仙台 | 通过 | 5 | 市辖区（区） | 已取得 5 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/04_city.html) |
| JP | 名古屋 | 通过 | 16 | 市辖区（区） | 已取得 16 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/23_city.html) |
| JP | 大阪 | 通过 | 24 | 市辖区（区） | 已取得 24 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/27_city.html) |
| JP | 札幌 | 通过 | 10 | 市辖区（区） | 已取得 10 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/01_city.html) |
| JP | 横滨 | 通过 | 18 | 市辖区（区） | 已取得 18 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/14_city.html) |
| JP | 神户 | 通过 | 9 | 市辖区（区） | 已取得 9 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/28_city.html) |
| JP | 福冈 | 通过 | 7 | 市辖区（区） | 已取得 7 个区、自治市等区域的边界与名称。 | [来源](https://geoshape.ex.nii.ac.jp/city/choropleth/40_city.html) |
| KR | 首尔 | 获取失败 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3282 milliseconds   | — |
| LK | Colombo | 尚未联网检查 | 0 | — | — | — |
| LT | Vilnius | 通过 | 21 | 市内行政区（Seniūnijos） | 市政府公开的 21 个 Seniūnijos 行政区；源未注明法定区划年份。 | [来源](https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Vilniaus_miesto_ribos/MapServer/1) |
| LV | Riga | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| LV | Ventspils | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| MA | 丹吉尔 | 通过 | 4 | 市辖区（Arrondissements） | 已加载 丹吉尔 的真实市界及 4 个市辖区边界与名称。 | [来源](https://www.openstreetmap.org/relation/2758781) |
| MA | 卡萨布兰卡 | 通过 | 16 | 市辖区（Arrondissements） | 已加载 卡萨布兰卡 的真实市界及 16 个市辖区边界与名称。 | [来源](https://www.openstreetmap.org/relation/4072985) |
| MA | 拉巴特 | 通过 | 5 | 市辖区（Arrondissements） | 已加载 拉巴特 的真实市界及 5 个市辖区边界与名称。 | [来源](https://www.openstreetmap.org/relation/2799215) |
| MA | 非斯 | 仅外轮廓 | 0 | 市辖区（Arrondissements） | 城市外轮廓已加载。当前来源未包含完整市辖区边界，先显示真实市界。 | [来源](https://www.openstreetmap.org/relation/2799557) |
| MA | 马拉喀什 | 通过 | 5 | 市辖区（Arrondissements） | 已加载 马拉喀什 的真实市界及 5 个市辖区边界与名称。 | [来源](https://www.openstreetmap.org/relation/2799538) |
| MC | Monaco | 部分区域 | 9 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| MD | Chisinau | 尚未联网检查 | 0 | — | — | — |
| ME | Podgorica | 尚未联网检查 | 0 | — | — | — |
| MK | Skopje | 通过 | 10 | 自治市（општини） | 斯科普里市所辖10个自治市；官方边界服务未注明区划年份。 | [来源](https://gisportal.skopje.gov.mk/arcgis/rest/services/solarp/adminunits/MapServer) |
| MO | 澳门 | 通过 | 8 | — | 已取得城市及 8 个区县等行政区的边界与名称。 | [来源](https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/) |
| MX | Toluca | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| MX | 墨西哥城 | 部分区域 | 7 | 区县等行政区 | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| MY | Johor Bahru | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| MY | Kota Bharu | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.openstreetmap.org/copyright) |
| MY | Kuantan | 仅外轮廓 | 0 | — | 备用区划查询已达到时间上限 | [来源](https://www.openstreetmap.org/copyright) |
| MY | 吉隆坡 | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| NG | Abuja | 尚未联网检查 | 0 | — | — | — |
| NL | 阿姆斯特丹 | 通过 | 9 | 市辖区及城市地区 | 已取得 9 个区、自治市等区域的边界与名称。 | [来源](https://api.data.amsterdam.nl/v1/docs/datasets/gebieden%40v1.html) |
| NL | 鹿特丹 | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3469 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| NO | 奥斯陆 | 通过 | 17 | 市辖区及中心、郊野地区 | 已取得 15 个市辖区及 Sentrum、Marka 两个地区的真实边界与名称（2017 年范围）。 | [来源](https://www.arcgis.com/home/item.html?id=28097e918f914851ad3c4acda96ea243) |
| NZ | Christchurch City | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| NZ | Dunedin City | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| NZ | Hamilton City | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| NZ | Tauranga City | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| NZ | 奥克兰 | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| NZ | 惠灵顿 | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| PE | Lima | 尚未联网检查 | 0 | — | — | — |
| PE | Trujillo | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| PH | Manila | 获取失败 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | — |
| PL | Białystok | 通过 | 29 | 社区分区（Osiedla） | Białystok市内29个社区分区（osiedla），保留波兰语名称；边界来自OSM，不是地籍分区或周围县界。 | [来源](https://www.openstreetmap.org/relation/1429268) |
| PL | Bydgoszcz | 通过 | 29 | 社区议会分区（Osiedla） | 已加载官方29个社区议会分区。官方社区面未覆盖全部市域，保留同源市界显示其余范围，不人为填充分区；市界数据日期为2024-03-20，社区图层未注明年份。 | [来源](https://www.bydgoszcz.pl/apps/osiedla-mapa/) |
| PL | Elbląg | 通过 | 34 | 地籍分区（Obręby ewidencyjne，非行政区） | Elbląg 没有法定区县或行政 Osiedla。显示 PRG 地籍登记的34个 obręby ewidencyjne，边界服务未标明数据年份；这些分区用于地籍登记，不代表市政府行政区划。 | [来源](https://wody.gios.gov.pl/arcgis/rest/services/Geoportal/GIOS_prg/MapServer) |
| PL | Krakow | 通过 | 17 | 区县等行政区 | 城市轮廓及 17 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| PL | Krakow | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.geoboundaries.org/api.html) |
| PL | Poznań | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.geoboundaries.org/api.html) |
| PL | Rzeszów | 通过 | 30 | — | 城市轮廓及 30 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| PL | 华沙 | 通过 | 18 | 市辖区（Dzielnice） | 华沙市内 18 个市辖区，保留波兰语区名；市界与内部区划使用同一份 WGS84 地理数据。 | [来源](https://www.openstreetmap.org/relation/336075) |
| PT | Faro | 通过 | 5 | 市内行政区（Freguesias） | 已加载真实城市轮廓及 5 个市内行政区边界与名称（CAOP 2025）。 | [来源](https://www.arcgis.com/home/item.html?id=f02058101f0d4a1987ff15674b90b757) |
| PT | 波尔图 | 通过 | 7 | 市内行政区（Freguesias） | 已加载真实城市轮廓及 7 个市内行政区边界与名称（CAOP 2025）。 | [来源](https://www.arcgis.com/home/item.html?id=f02058101f0d4a1987ff15674b90b757) |
| PT | 里斯本 | 通过 | 24 | 市内行政区（Freguesias） | 已加载真实城市轮廓及 24 个市内行政区边界与名称（CAOP 2025）。 | [来源](https://www.arcgis.com/home/item.html?id=f02058101f0d4a1987ff15674b90b757) |
| RO | Bucharest | 通过 | 6 | 市辖区（Sectoare） | 公开镜像中的六个市辖区；数据版本日期为 2021-12-23，源未注明区划年份。 | [来源](https://www.arcgis.com/home/item.html?id=c3930381d37949309951778669103121) |
| RO | Buzău | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3386 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| RO | Iași | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3267 milliseconds   | [来源](https://www.geoboundaries.org/api.html) |
| RS | City of Belgrade | 获取失败 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | — |
| SA | Riyadh | 尚未联网检查 | 0 | — | — | — |
| SE | 斯德哥尔摩 | 通过 | 11 | 区县等行政区 | 城市轮廓及 11 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| SG | 新加坡 | 获取失败 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | — |
| SI | Ljubljana | 仅外轮廓 | 0 | 区县等行政区 | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| SK | Bratislava | 仅外轮廓 | 0 | 区县等行政区 | The read operation timed out | [来源](https://www.openstreetmap.org/copyright) |
| SK | Košice | 通过 | 22 | 区县等行政区 | 城市轮廓及 22 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/relation/1690324) |
| TH | 曼谷 | 通过 | 50 | 区县等行政区 | 城市轮廓及 50 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| TN | Tunis | 尚未联网检查 | 0 | — | — | — |
| TR | Altınordu | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| TR | Ankara | 尚未联网检查 | 0 | — | — | — |
| TR | Istanbul | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| TW | 台北 | 通过 | 12 | 区县等行政区 | 城市轮廓及 12 个区县等行政区边界已加载。 | [来源](https://www.geoboundaries.org/api.html) |
| UA | Kiev | 尚未联网检查 | 0 | — | — | — |
| US | Atlanta | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3469 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | Austin | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Baltimore | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Birmingham | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.openstreetmap.org/copyright) |
| US | Bridgeport | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Buffalo | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Carson City | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3393 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | City of Saint Louis | 通过 | 79 | — | 城市轮廓及 79 个区县等行政区边界已加载。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Columbus | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Dallas | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 2887 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | Denver | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3277 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | Detroit | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | El Paso | 部分区域 | 7 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| US | Fort Lauderdale | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Fort Worth | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Houston | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | Irvine | 部分区域 | 31 | — | 内部区域未完整覆盖城市轮廓 | [来源](https://www.openstreetmap.org/copyright) |
| US | Juneau | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | Kansas City | 仅外轮廓 | 0 | — | 地区范围过大，暂不加载内部边界，请选择更具体城市。 | [来源](https://www.geoboundaries.org/api.html) |
| US | Long Beach | 仅外轮廓 | 0 | — | <urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1032)> | [来源](https://www.openstreetmap.org/copyright) |
| US | Montgomery | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | New Orleans | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Norfolk | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | Orlando | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | Philadelphia | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Sacramento | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | San Diego | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Santa Fe | 仅外轮廓 | 0 | — | 行政区查询达到时间上限，可重试补齐。 | [来源](https://www.openstreetmap.org/copyright) |
| US | Springfield | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | Tampa | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3384 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | Topeka | 部分区域 | 1 | — | 仅有单个区域，不能确认完整内部分区 | [来源](https://www.openstreetmap.org/copyright) |
| US | Washington | 获取失败 | 0 | — | 已取得 8 个区、自治市等区域的边界与名称。 | — |
| US | 华盛顿 | 尚未联网检查 | 0 | — | — | — |
| US | 旧金山 | 通过 | 11 | 市监事会选区（非区县） | 2022 年划定的 11 个选区，已去除周边水域；非行政区县。 | [来源](https://data.sf.gov/Geographic-Locations-and-Boundaries/Supervisor-Districts-2022-/f2zs-jevy) |
| US | 波士顿 | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | 洛杉矶 | 仅外轮廓 | 0 | — | 边界 HTTPS 下载失败：curl: (28) Connection timed out after 3201 milliseconds   | [来源](https://www.openstreetmap.org/copyright) |
| US | 纽约 | 通过 | 5 | 市辖区（Boroughs） | 已取得 5 个区、自治市等区域的边界与名称。 | [来源](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne) |
| US | 芝加哥 | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| US | 西雅图 | 仅外轮廓 | 0 | — | <urlopen error _ssl.c:1015: The handshake operation timed out> | [来源](https://www.openstreetmap.org/copyright) |
| UY | Montevideo | 尚未联网检查 | 0 | — | — | — |
| ZA | Bloemfontein | 尚未联网检查 | 0 | — | — | — |
| ZA | Cape Town | 尚未联网检查 | 0 | — | — | — |
| ZA | Pretoria | 尚未联网检查 | 0 | — | — | — |
