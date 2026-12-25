# 网页实现与离线示例

## 本地网页

从技能目录引用 assets/eva.css 与 assets/eva.js，或复制到本地项目保持两文件相邻。普通 script 加载，无构建步骤。SVG 是字符串，调用方只传可信配置。文本字段已转义，颜色、几何、变换参数只从代码常量或经过校验的数值取得。生产环境清除未使用的剧情词、数字和演示状态。

```html
<link rel="stylesheet" href="./assets/eva.css">
<div class="eva" id="screen"></div>
<script src="./assets/eva.js"></script>
<script>
const screenEl = document.querySelector('#screen')
screenEl.innerHTML = Eva.draw('verdict', {
  header:'BUILD  /  RELEASE 07', subject:'LINUX 64',
  result:'VERIFIED', footer:'18 OF 18 TESTS', bits:'', alt:'Linux 64 验证通过，18 项测试全部通过'
})
</script>
```

- Eva.draw(kind, options) 输出整个 SVG。采用 704×480 坐标，route 用 1200×504。Eva.plates[kind](options) 只返回内部图层。支持 alt 设置可访问名称。等比缩放。电影取景可加 eva film 两个类，正文和小尺寸关掉 film。
- 组合新仪表用 Eva.label(x,baseline,width,fontSize,text,fill,'latin',700)、jp(x,baseline,width,fontSize,text,fill)、line(pathData,color,strokeWidth)、box(x,y,w,h,fill,stroke,strokeWidth,radius)、group(transform,innerSVG)、ticks(x,y,count,step,color)、digit(0到9,color)。字面宽通过 textLength 控制，空字符串直接省略该层。检查字距和字腔，短词重配宽度，长词换行或移到次级行。不要让同一宽度硬塞所有语言。
- vote 的 names 与 colors 数组顺序均为左、上、右。另传 title、decision、code、status、details 四行。把结论与每席状态均写明，不能只换颜色。clock 的 cs 是百分秒，范围 0 到 59999，mode 为 0 到 3。十分钟及以上先增设十位再布局。source 和 power 是电源双语标签，仿作 skin='fan' 只改轨道与发光色。border 的 limits 是三列阈值索引，0 到 11，12 表示整列贯通。wave 的 phase 用弧度，amplitude 为视图单位，建议 0 到 135。psych 的 heading、sub、name、phase 可换。两者曲线均为合成示范，真实监控按实测样本绘制并锁定量程。warning 接收 head、word、system、id。route 的 active 高亮一组，rows 决定各组数量，真实网络需按拓扑重接线。
- 页面保留可选文本、键盘焦点、操作反馈及文本状态。窄屏用主图加独立大号读数、下方操作行，必要时改画局部，不能仅缩小桌面。无数据、失败、超时、恢复均应有符合任务的读法。倒计时用单调时钟的差值求余量，跨后台恢复检查。不要依赖每次定时器都准时。离屏暂停高成本绘制，仅更新变化图元。

## 字面

- 先认字种。112 的四个大汉字有横细竖粗和三角收笔，配窄黑英文。81 和 162 靠无衬线大字完成全幅。108 的边标轻细。粗明朝不覆盖整页。英文可用 Arial Bold 压宽，先测大写的实际高度，字面约占字号七成。英文窄长标题按单词占位，说明行较宽。数字分清 94 正视连续数字和 140 切角段码。
- 分享版不含字体文件。assets/eva.css 优先选设备已有的日文明朝体和中文宋体。使用自有字体时在项目内显式设置 @font-face，需同步检查标题和监控页。无中日文字库时改用有覆盖的字体，先确保文字可读。
- 用 Python 和 fontTools 运行 `python scripts/glyphs.py "实际标题" --font "你的字体.otf"` 或传 @copy.txt。日文字库缺许多简体字。保留用户语言，缺字则整行采用具备中文字形的重宋体，如本机确有的思源宋体 Heavy，或确认可用的中文字体，必要时整行转为黑体。不要把中文强改成日文。小字用本地清晰黑体。等 document.fonts.ready 后用浏览器 Rendered Fonts 或 CDP CSS.getPlatformFontsForNode 检查实际字族。只看 computedStyle 或字体加载成功不能证明没回退。

## 时间与跨媒介

以下是抽样动作描述，数字是样本索引。41 份 GIF 共 1405 帧，1168 帧为 40ms，237 帧为 50ms。编码时距只提示采样。10 是局部块状占领，11 波形沿固定扫描线更新，17 条带不动而中部换字，21 各席分时点亮，25 先空再亮再计时，41 是局部状态章。取事件顺序，避免每屏都自检或闪烁。默认静止或由操作触发，尊重 prefers-reduced-motion，保留最终信息与暂停。避免大面积高频闪红。

HUD 先留出瞄准和字幕区，用 143 的异角信息与准星。警报全幅接管只在允许遮挡时使用。按实际画幅和安全区重排。PPT 将一组流程拆成状态连续的几页，保持锚点，说明放在可编辑文本框。导出前核对 SVG textLength、混合模式及字体是否被目标软件支持，必要时仅将图形高分辨率栅格化。海报可把结论字块扩到版心边缘，正文不做滤镜。

## 并排诊断

有 Pillow 时，在技能目录运行 `python scripts/compare.py references/vote.png render.png -o proof.png`。输入按相同视场裁切的截图，可追加多个版本。看缩图主形和底部色带。V 为 HSV 最大通道，S 为饱和度，均按 0–255。接近黑的微弱偏色也可能有很高 S。平均亮度、暗域和饱和比例只帮助定位差异，不能当相似度评分。不要为对齐数值改变业务状态。
普通中文功能页迁移实例见 assets/load.html。与 telemetry.png 对照，保留共享量程、彩色竖块和大编号，将操作绑定到原生 range 输入。90% 只用于这个演示。

## 网页同步控件

- assets/instruments.html 第七页 SYNC 采用可复现函数 draw(progress)。ONCE 单次计时，LOOP 在锁定后保持 0.85 秒再启动，时长 0.5 至 600 秒，默认 2.8 秒。TASK 的滑杆可预览同一进度下的几何。实际任务在页面内调用 window.setSyncProgress(completed / total)，传 0–1，0 重置，1 锁定。暂停时保持最后值，失败时显示独立错误，分母未知不可用计时冒充完成度。此示例没有自动接入外部作业。减少动态时计时模式显示终态，任务模式保留真实进度。
