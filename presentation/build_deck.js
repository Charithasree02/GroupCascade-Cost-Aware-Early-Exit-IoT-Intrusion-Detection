// Builds GroupCascade_presentation.pptx   (node build_deck.js)
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const FIG = path.join(__dirname, "..", "figures");
const OUT = path.join(__dirname, "GroupCascade_presentation.pptx");

const THEME = {
  name: "GroupCascade",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "0B1F33", lt1: "FFFFFF", dk2: "1B3A57", lt2: "EEF3F7",
    accent1: "0F8B8D", accent2: "F2A541", accent3: "D1495B", accent4: "5B8DB8",
    accent5: "7A9E7E", accent6: "8C8C8C", hlink: "0F8B8D", folHlink: "5B8DB8",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.title = "GroupCascade: Cost-Aware Early-Exit IoT Intrusion Detection";
pres.author = "Sravya Missula, Snigdha Jallipalli, Charitha Shree Jangam";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333, H = 7.5, M = 0.6;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.0, w: W - 2 * M, h: 1.9, fontSize: 40,
      bold: true, color: C.background1, valign: "bottom", fontFace: THEME.headFontFace } , text: "Title" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 4.1, w: W - 2 * M, h: 2.4, fontSize: 18,
      color: "CADCFC", valign: "top" }, text: "Subtitle" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.9, fontSize: 30,
      bold: true, color: C.text1, valign: "middle", fontFace: THEME.headFontFace }, text: "Title" } },
    { text: { text: "GroupCascade  |  IoT intrusion detection", options: { x: M, y: H - 0.42, w: 6, h: 0.3,
      fontSize: 10, color: HEX.accent6 } } },
  ],
  slideNumber: { x: W - M - 0.6, y: H - 0.42, w: 0.6, h: 0.3, fontSize: 10, color: HEX.accent6, align: "right" },
});
pres.defineSlideMaster({
  title: "SECTION_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.6, w: W - 2 * M, h: 1.3, fontSize: 36,
      bold: true, color: C.background1, valign: "middle", fontFace: THEME.headFontFace }, text: "Section" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.9, w: W - 2 * M, h: 1.2, fontSize: 18,
      color: "CADCFC", valign: "top" }, text: "Sub" } },
  ],
});

// ---------------------------------------------------------------- helpers
function circleNum(slide, x, y, n, d = 0.55, fill = C.accent1) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill },
    objectName: `circle ${n}` });
  slide.addText(String(n), { x, y, w: d, h: d, fontSize: 16, bold: true, color: C.background1, align: "center",
    valign: "middle", margin: 0, isTextBox: true });
}
function card(slide, x, y, w, h, n, head, body, opts = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill || C.background2 },
    line: { color: opts.fill || C.background2 }, objectName: `card ${head}` });
  circleNum(slide, x + 0.25, y + 0.25, n, 0.5, opts.circle || C.accent1);
  slide.addText(head, { x: x + 0.9, y: y + 0.2, w: w - 1.1, h: 0.6, fontSize: 17, bold: true, color: C.text1,
    valign: "middle", margin: 0, isTextBox: true });
  slide.addText(body, { x: x + 0.25, y: y + 0.95, w: w - 0.5, h: h - 1.1, fontSize: 14, color: C.text2,
    valign: "top", margin: 0, isTextBox: true, paraSpaceAfter: 4 });
}
function stat(slide, x, y, w, big, label, color = C.accent1) {
  slide.addText(big, { x, y, w, h: 0.9, fontSize: 40, bold: true, color, margin: 0, isTextBox: true,
    fontFace: THEME.headFontFace });
  slide.addText(label, { x, y: y + 0.9, w, h: 0.75, fontSize: 13, color: C.text2, margin: 0, valign: "top",
    isTextBox: true });
}
function bullets(slide, items, x, y, w, h, size = 16) {
  slide.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontSize: size, color: C.text2, valign: "top", paraSpaceAfter: 8, isTextBox: true });
}
function img(slide, file, x, y, w, h, alt) {
  // fit inside the (x, y, w, h) box keeping the PNG's aspect ratio (width/height from the IHDR chunk)
  const buf = require("fs").readFileSync(path.join(FIG, file));
  const ratio = buf.readUInt32BE(16) / buf.readUInt32BE(20);
  let iw = w, ih = w / ratio;
  if (ih > h) { ih = h; iw = h * ratio; }
  slide.addImage({ path: path.join(FIG, file), x: x + (w - iw) / 2, y: y + (h - ih) / 2, w: iw, h: ih,
    altText: alt, objectName: alt });
}
const axisStyle = {
  catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.dk2, catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  valGridLine: { color: "D9E1E8", size: 0.5 }, catGridLine: { style: "none" },
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11, dataLabelColor: HEX.dk1,
  titleFontFace: "+mn-lt", titleFontSize: 13, titleColor: HEX.dk2, legendFontFace: "+mn-lt", legendFontSize: 12,
};

// ---------------------------------------------------------------- 1 title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Introduction" });
s.addText("GroupCascade: Cost-Aware Early-Exit Cascades for Lightweight IoT Intrusion Detection", { placeholder: "title" });
s.addText([
  { text: "Extending He et al., IEEE IoT Journal 2024, on real IoT traffic (IoT-23, MedBIoT)", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Sravya Missula, Snigdha Jallipalli, Charitha Shree Jangam", options: { breakLine: true } },
  { text: "Department of CSE, Amrita Vishwa Vidyapeetham, Amaravati" },
], { placeholder: "body" });
s.addNotes("Introduce the project: we start from a published lightweight IoT intrusion detection method, reproduce it on real public traffic, find where its evaluation is optimistic, and propose GroupCascade, which detects attacks earlier and cheaper.");

// ---------------------------------------------------------------- 2 motivation
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
s.addText("IoT devices need intrusion detection that is cheap and fast", { placeholder: "title" });
card(s, M, 1.7, 3.85, 3.0, 1, "Weak devices", "IoT devices have little CPU and memory, so heavy deep-learning IDS rarely fit on a gateway or device.");
card(s, M + 4.07, 1.7, 3.85, 3.0, 2, "Fast attacks", "Mirai-style botnets scan and flood within seconds; an IDS that waits for a whole session reacts late.");
card(s, M + 8.14, 1.7, 3.85, 3.0, 3, "Trustworthy numbers", "Many IoT IDS papers report 99 %+ accuracy; we must check whether those numbers survive realistic evaluation.");
s.addText("Goal: detect attacks early, compute as little as possible, and report numbers that hold on new traffic.", { x: M, y: 5.2, w: W - 2 * M, h: 0.6, fontSize: 18, italic: true, color: C.accent1, isTextBox: true });
s.addNotes("Three requirements drive the work: low cost, early detection and honest evaluation.");

// ---------------------------------------------------------------- 3 base paper
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
s.addText("Base paper: feature grouping for lightweight IDS", { placeholder: "title" });
bullets(s, [
  "Parse raw PCAPs into interpretable protocol-header features",
  "Merge sessions by 5-tuple; keep the first k sessions",
  "Group features by protocol role: basic info, flags, status, communication, payload",
  "Ablation keeps features whose F1 > 30 %",
  "DT / RF / KNN / XGB reach > 99.5 % accuracy on Bot-IoT, MedBIoT, MQTT-IoT-IDS2020",
], M, 1.55, 5.6, 4.8, 17);
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.75, y: 1.6, w: 5.98, h: 3.3, rectRadius: 0.08,
  fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "citation card" });
s.addText([
  { text: "He, Huang, Wang, Wei, Wang", options: { bold: true, breakLine: true } },
  { text: "\"A Lightweight and Efficient IoT Intrusion Detection Method Based on Feature Grouping\"", options: { italic: true, breakLine: true } },
  { text: "IEEE Internet of Things Journal, vol. 11, no. 2, pp. 2935-2949, Jan. 2024", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Their own future work: per-attack models and relating features across protocols.", options: { color: C.accent1, bold: true } },
], { x: 7.05, y: 1.85, w: 5.4, h: 2.9, fontSize: 16, color: C.text2, valign: "top", isTextBox: true });
s.addNotes("Summarise the base paper. Note the future-work sentence; our host-context group addresses it.");

// ---------------------------------------------------------------- 4 gaps
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
s.addText("Three gaps we found", { placeholder: "title" });
card(s, M, 1.7, 3.85, 3.2, 1, "Groups used only after the fact", "Every feature of every group is still computed on the entire session, although groups differ in cost and in how early they become informative.", { circle: C.accent3 });
card(s, M + 4.07, 1.7, 3.85, 3.2, 2, "Ablation barely selects", "The F1 > 30 % rule keeps 28-34 of 43 features on our data, including all port and TTL fields.", { circle: C.accent3 });
card(s, M + 8.14, 1.7, 3.85, 3.2, 3, "Optimistic evaluation", "A random 70/30 split puts near-identical scan and flood sessions in both train and test; ports and TTL identify the capture.", { circle: C.accent3 });
s.addText("Each gap becomes one contribution: groups priced at inference time, cost-aware selection, leakage-aware evaluation.", { x: M, y: 5.35, w: W - 2 * M, h: 0.6, fontSize: 18, italic: true, color: C.accent1, isTextBox: true });
s.addNotes("Each gap maps to one contribution on the next slide.");

// ---------------------------------------------------------------- 5 contributions
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
s.addText("Our contributions", { placeholder: "title" });
const contrib = [
  ["Faithful re-implementation on real PCAPs", "Vectorised parser with IP-fragment reassembly; 99.98-100 % of packets matched to ground truth; online and offline extractors verified identical."],
  ["GroupCascade", "Measured cost per feature group, Cost-Aware Group Selection (CAGS) over groups and packet depth, asymmetric confidence gating."],
  ["Three new groups", "Timing, size/shape and a causal cross-flow host context: robust when identifier features are removed."],
  ["Leakage-aware evaluation", "De-duplicated, temporal and leave-one-capture-out protocols, identifier audit, 5 seeds, McNemar tests."],
];
contrib.forEach(([h, b], i) => {
  const y = 1.55 + i * 1.22;
  circleNum(s, M, y + 0.1, i + 1);
  s.addText(h, { x: M + 0.8, y, w: 11.3, h: 0.45, fontSize: 18, bold: true, color: C.text1, margin: 0, isTextBox: true });
  s.addText(b, { x: M + 0.8, y: y + 0.45, w: 11.3, h: 0.6, fontSize: 14, color: C.text2, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("Contribution 2 is the main novelty; 4 makes the comparison trustworthy.");

// ---------------------------------------------------------------- 6 data
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Real data only: two public IoT datasets", { placeholder: "title" });
stat(s, M, 1.7, 2.9, "2.6 GB", "raw PCAP traffic from 43 captures");
stat(s, M + 3.05, 1.7, 2.9, "10.5 M", "packets parsed");
stat(s, M + 6.1, 1.7, 2.9, "2.6 M", "labelled sessions");
stat(s, M + 9.15, 1.7, 2.9, "99.98 %", "of IoT-23 packets matched to Zeek ground truth", C.accent2);
s.addTable([
  [{ text: "Dataset", options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } },
   { text: "Captures", options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } },
   { text: "Classes", options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } }],
  ["IoT-23 (Stratosphere Lab)", "10: Mirai, Torii, Hakai, Muhstik, Hide&Seek, Trojan + 3 benign devices", "Benign, PortScan, C&C, DDoS, Attack"],
  ["MedBIoT (TalTech, used by the base paper)", "33: Mirai, BashLite, Torii on fan, light, lock, switch, Raspberry Pi", "Benign, Mirai/BashLite C&C and Spread, Torii"],
], { x: M, y: 4.1, w: W - 2 * M, colW: [3.4, 4.9, 3.83], fontSize: 13, color: HEX.dk2, border: { type: "solid", color: "D9E1E8", pt: 0.75 },
  fill: { color: HEX.lt1 }, valign: "middle", rowH: [0.45, 0.65, 0.65] });
s.addNotes("The previous version of this project used synthetic data. Everything now comes from public captures; the Zeek labels released with IoT-23 are joined to our sessions packet by packet.");

// ---------------------------------------------------------------- 7 architecture
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Pipeline: base paper re-implemented, GroupCascade added", { placeholder: "title" });
img(s, "fig_overview.png", 1.35, 1.35, 10.6, 4.86, "Pipeline overview diagram");
s.addNotes("Blue: the base-paper pipeline we re-implemented. Orange: our additions, the cost model, the CAGS search and the cascade.");

// ---------------------------------------------------------------- 8 costs (native chart)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Feature groups differ 6x in what they cost", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "Cost per packet (us)", labels: ["B basic", "C communication", "S status", "F flags", "T timing*", "Z size*", "P payload"],
  values: [0.37, 0.89, 1.05, 1.21, 1.24, 1.72, 2.43] }], {
  x: M, y: 1.4, w: 7.4, h: 5.2, barDir: "bar", chartColors: [HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: "0.00", showLegend: false, showTitle: true, title: "Measured extraction cost (microseconds per packet)",
  valAxisMinVal: 0, valAxisMaxVal: 3, ...axisStyle,
});
bullets(s, [
  "Measured by running the online extractor one group at a time over 790 000 real packets",
  "Payload inspection (P) is the most expensive and the least useful in the first packets",
  "Host context (H*) costs 17 us once per flow",
  "* = groups added in this work",
], 8.4, 1.6, 4.3, 4.8, 15);
s.addNotes("This cost model is what the cascade optimises. Absolute numbers come from a Python reference extractor; only the ratios matter.");

// ---------------------------------------------------------------- 9 cascade
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("GroupCascade: decide each flow as early as it is safe", { placeholder: "title" });
const steps = [
  ["CAGS search", "Greedy path over (group set, packet depth); each step takes the move with the best F1 gain per microsecond."],
  ["Nested stages", "e.g. B@1 -> BC@2 -> BCS@2 -> ... -> full; later stages only add groups or packets."],
  ["Asymmetric gating", "Exit when confident: lenient threshold for benign, strict for malicious, so cheap stages cannot raise false alarms."],
  ["Temporal tuning", "Thresholds tuned on the latest 25 % of training data, so they survive traffic drift."],
];
steps.forEach(([h, b], i) => {
  const x = M + i * 3.05;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.7, w: 2.8, h: 3.6, rectRadius: 0.08, fill: { color: C.background2 },
    line: { color: C.background2 }, objectName: `step ${i + 1}` });
  circleNum(s, x + 0.25, 1.95, i + 1);
  s.addText(h, { x: x + 0.25, y: 2.65, w: 2.35, h: 0.5, fontSize: 17, bold: true, color: C.text1, margin: 0, isTextBox: true });
  s.addText(b, { x: x + 0.25, y: 3.2, w: 2.35, h: 1.9, fontSize: 14, color: C.text2, margin: 0, valign: "top", isTextBox: true });
  if (i < 3) s.addShape(pres.shapes.RIGHT_TRIANGLE, { x: x + 2.85, y: 3.35, w: 0.15, h: 0.3, rotate: 0, fill: { color: C.accent6 },
    line: { color: C.accent6 }, flipH: false, objectName: `arrow ${i + 1}` });
});
s.addText("Cost of exiting at stage i = group costs x packets seen + models evaluated so far", { x: M, y: 5.6, w: W - 2 * M, h: 0.45,
  fontSize: 14, italic: true, color: C.accent1, isTextBox: true });
s.addNotes("Explain the four ingredients. The key idea: most attack flows are stereotyped, so the first packet's header fields often suffice.");

// ---------------------------------------------------------------- 10 shortcut audit (native chart)
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Finding 1: the 99.9 % reproduces, but identifiers carry it", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Random split (paper)", labels: ["Paper features", "Paper w/o ports+TTL", "All groups (ours) w/o ports+TTL", "Ports + TTL only"], values: [0.9994, 0.8758, 0.9982, 0.9842] },
  { name: "Temporal split", labels: ["Paper features", "Paper w/o ports+TTL", "All groups (ours) w/o ports+TTL", "Ports + TTL only"], values: [0.9694, 0.8723, 0.9933, 0.7955] },
], { x: M, y: 1.4, w: 7.6, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent4, HEX.accent2],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", valAxisMinVal: 0.7, valAxisMaxVal: 1.05, valAxisMajorUnit: 0.05,
  showLegend: true, legendPos: "b", showTitle: true, title: "IoT-23, Random Forest, macro-F1 (5 seeds)", ...axisStyle });
bullets(s, [
  "Paper protocol reproduces: 0.9994 macro-F1",
  "Five identifier fields alone score 0.984 under the random split, only 0.796 on later traffic",
  "Without identifiers the paper groups drop to 0.87",
  "Our added groups keep 0.993 without any identifier",
], 8.6, 1.6, 4.1, 4.8, 15);
s.addNotes("This is the honest-evaluation result: the paper's protocol rewards recognising the capture environment. 26 % of random-split test sessions are exact duplicates of training sessions.");

// ---------------------------------------------------------------- 11 early detection
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Finding 2: one packet is often enough", { placeholder: "title" });
img(s, "iot23/fig_depth_heatmap.png", M, 1.3, 6.3, 5.3, "Macro-F1 per feature group and packet depth heatmap");
stat(s, 7.4, 1.6, 2.6, "0.971", "macro-F1 at the first packet with all groups (paper groups: 0.775)");
stat(s, 10.2, 1.6, 2.6, "0.989", "same on MedBIoT (paper groups: 0.873)", C.accent2);
bullets(s, [
  "Host context (H) alone reaches 0.971 before any reply arrives",
  "Payload (P) is uninformative for the first 3 packets: postpone it",
], 7.4, 3.9, 5.3, 2.5, 15);
s.addNotes("Read the heatmap left to right: columns are packets observed per flow.");

// ---------------------------------------------------------------- 12 main result
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Main result: same accuracy class, far less work", { placeholder: "title" });
stat(s, M, 1.5, 3.0, "3.4-27x", "less feature-extraction cost per flow");
stat(s, M + 3.1, 1.5, 3.0, "2.5-90x", "faster mean time to decision");
stat(s, M + 6.2, 1.5, 3.0, "44-62 %", "of flows decided at the first packet");
stat(s, M + 9.3, 1.5, 2.8, "19 / 20", "runs better than a static model with the same budget", C.accent2);
const th = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } });
const hi = (t) => ({ text: t, options: { bold: true, color: HEX.accent1 } });
s.addTable([
  [th("Temporal split, 5 seeds"), th("IoT-23 macro-F1"), th("Extraction (us)"), th("Delay (s)"), th("MedBIoT macro-F1"), th("Extraction (us)"), th("Delay (s)")],
  ["Base paper RF", "0.969", "58.7", "8.09", "0.996", "93.8", "26.1"],
  ["All groups, monolithic XGB", "0.995", "100.5", "8.09", "0.996", "150.4", "26.1"],
  [hi("GroupCascade (ours)"), hi("0.992"), hi("17.5"), hi("3.22"), hi("0.989"), hi("5.6"), hi("0.29")],
], { x: M, y: 3.55, w: W - 2 * M, colW: [3.13, 1.5, 1.5, 1.3, 1.6, 1.6, 1.5], fontSize: 13, color: HEX.dk2, align: "center",
  border: { type: "solid", color: "D9E1E8", pt: 0.75 }, fill: { color: HEX.lt1 }, valign: "middle", rowH: 0.48 });
s.addText("FPR 0.16 % / 0.11 %. Cost: 0.3 / 0.7 F1 points below the best monolithic model.", { x: M, y: 5.65, w: W - 2 * M, h: 0.45,
  fontSize: 14, italic: true, color: C.text2, isTextBox: true });
s.addNotes("Give the trade-off honestly: big savings in cost and latency for a small, statistically significant accuracy loss versus the best full model; clearly better than the base paper's own RF on IoT-23.");

// ---------------------------------------------------------------- 13 pareto
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Accuracy vs cost and delay (IoT-23, temporal split)", { placeholder: "title" });
img(s, "iot23/fig_pareto_temporal.png", 1.0, 1.3, 11.33, 5.59, "Macro-F1 versus extraction cost and decision delay");
s.addNotes("One marker per seed. GroupCascade sits at low cost and low delay; the paper's RF is costlier and less accurate; a static model with the same budget is unstable.");

// ---------------------------------------------------------------- 14 explain
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Groups explain the attack mechanism", { placeholder: "title" });
img(s, "iot23/fig_shap_groups.png", M, 1.4, 6.6, 3.82, "SHAP share per feature group and class");
bullets(s, [
  "DDoS: 99 % from TCP flags, Mirai's URG/ACK/PSH flood",
  "PortScan: connection state (unanswered SYNs) + many hosts on one port",
  "C&C: host context, i.e. periodic beaconing",
  "MedBIoT: BashLite C&C found by printable payload (plain-text IRC commands)",
], 7.5, 1.6, 5.2, 4.8, 15);
s.addNotes("This automates the base paper's manual mechanism analysis with group-level SHAP.");

// ---------------------------------------------------------------- 15 limitations
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Honest limits: unseen malware families", { placeholder: "title" });
img(s, "iot23/fig_loco.png", M, 1.35, 6.4, 4.4, "Detection rate on held-out malware captures");
bullets(s, [
  "Leave-one-capture-out: unseen family detected 47-73 % on average, for every feature set",
  "Removing ports/TTL raises unseen-family detection (0.53 -> 0.73)",
  "Cascade training takes ~2 min (offline, once)",
  "Bot-IoT and MQTT-IoT-IDS2020 need registration: future work",
], 7.3, 1.6, 5.4, 4.8, 15);
s.addNotes("Closed-world multi-class accuracy, ours included, overstates zero-day ability. Stating this strengthens the paper.");

// ---------------------------------------------------------------- 16 demo
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Live demo: packet-by-packet detection", { placeholder: "title" });
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 1.5, w: 7.6, h: 3.3, rectRadius: 0.06, fill: { color: C.text1 },
  line: { color: C.text1 }, objectName: "terminal" });
s.addText([
  { text: "$ python -m gcids.detect run --pcap Mirai-34-1.pcap", options: { color: "CADCFC", breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "ALERT C&C      stage=1 pkts=1 t+0.000s conf=1.000", options: { color: HEX.accent2, breakLine: true } },
  { text: "ALERT PortScan stage=1 pkts=1 t+0.000s conf=0.988", options: { color: HEX.accent2, breakLine: true } },
  { text: "ALERT DDoS     stage=1 pkts=1 t+0.000s ...", options: { color: HEX.accent2, breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "median packets to decision: 1", options: { color: "FFFFFF", breakLine: true } },
  { text: "benign Amazon Echo capture: 0 alerts / 1,227 flows", options: { color: "FFFFFF" } },
], { x: M + 0.3, y: 1.75, w: 7.0, h: 2.9, fontSize: 14, fontFace: "Courier New", valign: "top", isTextBox: true });
bullets(s, [
  "Online extractor keeps state only for the groups the cascade uses",
  "Alerts at the first packet of each attack flow",
  "Functional demo: the model saw these captures in training; held-out numbers are on slide 12",
], 8.6, 1.6, 4.1, 4.8, 15);
s.addNotes("Run the command live if time allows; otherwise show this slide.");

// ---------------------------------------------------------------- 17 conclusion
pres.addSection({ title: "Conclusion" });
s = pres.addSlide({ masterName: "SECTION_DARK", sectionTitle: "Conclusion" });
s.addText("Conclusion", { placeholder: "title" });
s.addText([
  { text: "Reproduced the base paper on real traffic and exposed its identifier shortcut", options: { bullet: true, breakLine: true } },
  { text: "GroupCascade: 3.4-27x cheaper, 2.5-90x earlier, within 0.3-0.7 F1 points", options: { bullet: true, breakLine: true } },
  { text: "Next: unseen-family generalisation, more datasets, on-gateway deployment", options: { bullet: true } },
], { placeholder: "body" });
s.addNotes("Close with the three take-aways and invite questions.");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
