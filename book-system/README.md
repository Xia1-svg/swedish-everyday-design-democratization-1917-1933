# 《世界设计史》两卷全书知识蒸馏系统

**[在线打开《世界设计史》全书知识蒸馏工作台](https://rawcdn.githack.com/Xia1-svg/swedish-everyday-design-democratization-1917-1933/bcdb1c4ec162ee1bee50ef5f886af0f05b1448cf/book-system/index.html)**

本库按教材两卷 37 章组织。下表可直接逐章阅读 1081 张知识卡，每张卡给出关系、分析、章节 PDF 页码和证据短引。下载[全书资料包](book.zip)可取得原章节笔记、卡片、证据台账和原核验程序。[动态图谱](动态知识图谱.html)下载后可在浏览器中打开。

## 运行和复用

将本目录下载到本地，在含 distill.py 和 book.zip 的文件夹运行以下命令（Python 3.9 或以上）。

```shell
python distill.py check
python distill.py find 胶合板
python distill.py find 消费者 --chapter 26
python distill.py trace KU37
python distill.py build
```

本实现借鉴 COPYS 的材料登记、卡片与证据配对、结构核验和检索输出流程。程序从全书包读取来源登记、卡片、证据和关系，以卡号和证据号连接四表。check 检查重复编号、页码范围、关系内容和孤立记录。build 输出 catalog.json，便于再次分析。逐字校引需另对原 PDF。历史判断的确定程度以每行证据的 claim_scope 为准。

增加记录时，在本目录建立 additions 文件夹，每条记录保存为一个 UTF-8 JSON 文件，含 card、evidence、relation 三个对象。各对象沿用 book.zip 中对应 JSON 的字段，赋予新卡号、新证据号，引用已登记章节。核对原页后运行 check，再运行 build。仓库里的章节阅读页是本次提交的快照。

| 卷 | 章节与证据 | 卡数 |
| --- | --- | --- |
| I | [第一章　史前时代](chapters/01.md) | 14 |
| I | [第二章　早期文明](chapters/02.md) | 19 |
| I | [第三章　古典时期和早期拜占庭](chapters/03.md) | 17 |
| I | [第四章　中世纪欧洲和伊斯兰世界](chapters/04.md) | 19 |
| I | [第五章　亚洲、非洲和美洲](chapters/05.md) | 19 |
| I | [第6章　欧洲文艺复兴与奥斯曼帝国](chapters/06.md) | 10 |
| I | [第7章　文化的交汇](chapters/07.md) | 9 |
| I | [第8章　欧洲与美国的工业革命](chapters/08.md) | 10 |
| I | [第9章　博览会时代：英国](chapters/09.md) | 11 |
| I | [第10章　手工艺理想与艺术运动：英国及其他地区](chapters/10.md) | 9 |
| I | [第11章　博览会时代：英国之外的欧洲](chapters/11.md) | 11 |
| I | [第12章　新艺术和装饰的冲动](chapters/12.md) | 11 |
| I | [第13章　美国](chapters/13.md) | 10 |
| I | [第14章　加拿大、澳大利亚和新西兰](chapters/14.md) | 11 |
| I | [第15章　其他各个地区的初步工业化](chapters/15.md) | 11 |
| I | [第16章　亚非地区及前工业化国家](chapters/16.md) | 11 |
| I | [第17章　欧美现代设计](chapters/17.md) | 11 |
| I | [第18章　先锋派的艺术与文学](chapters/18.md) | 6 |
| I | [第19章　第一次世界大战](chapters/19.md) | 5 |
| II | [第20章　苏联](chapters/20.md) | 9 |
| II | [第21章　魏玛德国](chapters/21.md) | 10 |
| II | [第22章　法国](chapters/22.md) | 11 |
| II | [第23章　英国](chapters/23.md) | 9 |
| II | [第24章　西欧与南欧](chapters/24.md) | 11 |
| II | [第25章　中欧和东欧](chapters/25.md) | 11 |
| II | [第26章　斯堪的纳维亚](chapters/26.md) | 11 |
| II | [第27章　意大利、德国、苏联和葡萄牙](chapters/27.md) | 11 |
| II | [第28章　美国](chapters/28.md) | 11 |
| II | [第29章　拉丁美洲：古巴、墨西哥和巴西](chapters/29.md) | 11 |
| II | [第30章　拉丁美洲：智利、阿根廷](chapters/30.md) | 11 |
| II | [第31章　英联邦国家：加拿大、澳大利亚和新西兰](chapters/31.md) | 11 |
| II | [第32章　近东及中东地区](chapters/32.md) | 11 |
| II | [第33章　非洲](chapters/33.md) | 11 |
| II | [第34章　亚洲：印度、缅甸及其他地区](chapters/34.md) | 10 |
| II | [第35章　亚洲：中国和暹罗](chapters/35.md) | 10 |
| II | [第36章　亚洲：日本](chapters/36.md) | 11 |
| II | [第37章　二战时期](chapters/37.md) | 11 |

全书新增 666 张教材定位卡，每章 18 张。新增卡已通过结构校验，逐条原页人工复核待完成。
