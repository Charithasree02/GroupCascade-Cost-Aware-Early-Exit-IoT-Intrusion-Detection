// Formal project-review deck:  node build_formal_deck.js  ->  GroupCascade_Project_Review.pptx
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const FIG = path.join(__dirname, "..", "figures");
const OUT = path.join(__dirname, "GroupCascade_Project_Review.pptx");

const THEME = {
  name: "GroupCascade Formal",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "14325C", lt1: "FFFFFF", dk2: "2B3A4A", lt2: "F1F4F8",
    accent1: "2E6DA4", accent2: "C98A1B", accent3: "3A7D44", accent4: "B03A2E",
    accent5: "7A8FA6", accent6: "8C8C8C", hlink: "2E6DA4", folHlink: "7A8FA6",
  },
};
const HEX = THEME.colors;
const NAVY = HEX.dk1, BLUE = HEX.accent1, GOLD = HEX.accent2, GREEN = HEX.accent3, RED = HEX.accent4;
const INK = HEX.dk2, MUTED = "5F6B7A", LINE = "9AA7B6", PALE = HEX.lt2, PALEBLUE = "E3ECF6", PALEGREEN = "E4F0E6";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "GroupCascade: Cost-Aware Early-Exit Cascades for Lightweight IoT Intrusion Detection";
pres.author = "Sravya Missula, Snigdha Jallipalli, Charitha Shree Jangam";
pres.subject = "Project review";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333, H = 7.5, M = 0.6;
const FOOT = "Department of CSE, Amrita Vishwa Vidyapeetham, Amaravati";

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE", background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.9, y: 1.55, w: W - 1.8, h: 1.9, fontSize: 36, bold: true,
      color: C.background1, align: "center", valign: "middle", fontFace: THEME.headFontFace }, text: "Title" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.9, y: 3.65, w: W - 1.8, h: 3.2, fontSize: 17,
      color: "D6E2F0", align: "center", valign: "top" }, text: "Sub" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: C.background1 }, margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.32, w: W - 2 * M, h: 0.85, fontSize: 28, bold: true,
      color: C.text1, valign: "middle", fontFace: THEME.headFontFace }, text: "Title" } },
    { text: { text: FOOT, options: { x: M, y: H - 0.45, w: 8, h: 0.3, fontSize: 10, color: MUTED } } },
  ],
  slideNumber: { x: W - M - 0.8, y: H - 0.45, w: 0.8, h: 0.3, fontSize: 10, color: MUTED, align: "right" },
});
pres.defineSlideMaster({
  title: "CLOSING", background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.9, y: 2.4, w: W - 1.8, h: 1.3, fontSize: 40, bold: true,
      color: C.background1, align: "center", valign: "middle", fontFace: THEME.headFontFace }, text: "Thank you" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.9, y: 3.8, w: W - 1.8, h: 1.6, fontSize: 18,
      color: "D6E2F0", align: "center", valign: "top" }, text: "Sub" } },
  ],
});

// ---------------------------------------------------------------- drawing helpers
let objN = 0;
function box(s, x, y, w, h, text, o = {}) {
  s.addShape(o.shape || pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: o.radius === undefined ? 0.06 : o.radius,
    fill: { color: o.fill || PALEBLUE }, line: { color: o.line || BLUE, width: o.lw || 1.25 },
    objectName: o.name || `box ${++objN}`,
  });
  if (text !== null && text !== undefined) {
    s.addText(text, { x: x + 0.06, y: y + 0.04, w: w - 0.12, h: h - 0.08, fontSize: o.size || 13, bold: !!o.bold,
      color: o.color || INK, align: o.align || "center", valign: o.valign || "middle", margin: 0.04, isTextBox: true,
      paraSpaceAfter: o.psa || 0 });
  }
}
function arrow(s, x1, y1, x2, y2, o = {}) {
  const x = Math.min(x1, x2), y = Math.min(y1, y2);
  s.addShape(pres.shapes.LINE, {
    x, y, w: Math.max(Math.abs(x2 - x1), 0.001), h: Math.max(Math.abs(y2 - y1), 0.001),
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color: o.color || LINE, width: o.width || 1.75, endArrowType: o.noHead ? undefined : "triangle",
      dashType: o.dash || "solid" },
    objectName: o.name || `connector ${++objN}`,
  });
}
function label(s, text, x, y, w, h, o = {}) {
  s.addText(text, { x, y, w, h, fontSize: o.size || 12, bold: !!o.bold, italic: !!o.italic, color: o.color || MUTED,
    align: o.align || "left", valign: o.valign || "middle", margin: 0, isTextBox: true });
}
function bullets(s, items, x, y, w, h, size = 17, o = {}) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: o.numbered ? { type: "number" } : true,
    breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontSize: size, color: INK, valign: "top", paraSpaceAfter: o.psa || 10, isTextBox: true });
}
function num(s, x, y, n, d = 0.5, fill = BLUE) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: `number ${n}` });
  s.addText(String(n), { x, y, w: d, h: d, fontSize: 15, bold: true, color: "FFFFFF", align: "center", valign: "middle",
    margin: 0, isTextBox: true });
}
function img(s, file, x, y, w, h, alt) {
  const buf = require("fs").readFileSync(path.join(FIG, file));
  const r = buf.readUInt32BE(16) / buf.readUInt32BE(20);
  let iw = w, ih = w / r;
  if (ih > h) { ih = h; iw = h * r; }
  s.addImage({ path: path.join(FIG, file), x: x + (w - iw) / 2, y: y + (h - ih) / 2, w: iw, h: ih, altText: alt, objectName: alt });
}
function th(t) { return { text: t, options: { bold: true, color: "FFFFFF", fill: { color: NAVY } } }; }
function hl(t) { return { text: t, options: { bold: true, color: BLUE, fill: { color: PALEBLUE } } }; }
const tableOpts = (o) => Object.assign({ fontSize: 12, color: INK, border: { type: "solid", color: "C9D3DE", pt: 0.75 },
  fill: { color: "FFFFFF" }, valign: "middle", margin: 0.06 }, o);
const chartStyle = {
  catAxisLabelColor: INK, valAxisLabelColor: INK, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, valGridLine: { color: "DCE3EA", size: 0.5 }, catGridLine: { style: "none" },
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11, dataLabelColor: INK, titleFontFace: "+mn-lt", titleFontSize: 13,
  titleColor: INK, legendFontFace: "+mn-lt", legendFontSize: 12, valAxisTitleFontFace: "+mn-lt", catAxisTitleFontFace: "+mn-lt",
  valAxisTitleColor: MUTED, catAxisTitleColor: MUTED, valAxisTitleFontSize: 12, catAxisTitleFontSize: 12,
};
function content(title, section) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}

// ================================================================= 1. Title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Introduction" });
s.addText("GroupCascade: Cost-Aware Early-Exit Cascades for Lightweight IoT Intrusion Detection", { placeholder: "title" });
s.addText([
  { text: "Project Review", options: { bold: true, color: "FFFFFF", breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Sravya Missula   |   Snigdha Jallipalli   |   Charitha Shree Jangam", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Department of Computer Science and Engineering", options: { breakLine: true } },
  { text: "Amrita Vishwa Vidyapeetham, Amaravati" },
], { placeholder: "body" });
s.addNotes("Introduce the team and the project title.");

// ================================================================= 2. Outline
s = content("Outline", "Introduction");
const outline = ["Introduction", "Problem Statement", "Objectives", "Literature Survey", "Base Paper", "Research Gaps",
  "Proposed System Architecture", "Feature Groups and Cost Model", "GroupCascade Workflow", "Datasets and Experimental Setup",
  "Results and Analysis", "Conclusion and Future Scope", "References"];
outline.forEach((t, i) => {
  const col = i < 7 ? 0 : 1, row = i < 7 ? i : i - 7;
  const x = M + 0.2 + col * 6.1, y = 1.45 + row * 0.74;
  num(s, x, y, i + 1, 0.46, col === 0 ? BLUE : NAVY);
  label(s, t, x + 0.65, y, 5.2, 0.46, { size: 18, color: INK });
});

// ================================================================= 3. Introduction
s = content("Introduction", "Introduction");
bullets(s, [
  "IoT devices (cameras, smart plugs, locks, sensors) have little CPU, memory and built-in security",
  "Botnets such as Mirai, BashLite and Torii infect them and launch scans, C&C traffic and DDoS floods",
  "A Network Intrusion Detection System (NIDS) on the gateway can watch the traffic on behalf of the devices",
  "Such an IDS must be accurate, cheap enough for the gateway, and fast enough to alert before an attack completes",
], M, 1.5, 7.2, 5.0, 18);
const ix = 8.3;
box(s, ix, 1.55, 4.4, 1.05, "IoT devices", { fill: PALEBLUE, bold: true, size: 15 });
box(s, ix, 3.15, 4.4, 1.05, "Gateway with lightweight IDS", { fill: PALEGREEN, line: GREEN, bold: true, size: 15 });
box(s, ix, 4.75, 4.4, 1.05, "Internet (attackers, C&C servers)", { fill: "F7E9E7", line: RED, bold: true, size: 15 });
arrow(s, ix + 2.2, 2.6, ix + 2.2, 3.15);
arrow(s, ix + 2.2, 4.2, ix + 2.2, 4.75);
label(s, "traffic is inspected here", ix, 6.0, 4.4, 0.4, { align: "center", italic: true });

// ================================================================= 4. Problem statement
s = content("Problem Statement", "Introduction");
box(s, M, 1.55, W - 2 * M, 1.35,
  "Design an IoT intrusion detection system that classifies network flows accurately while computing as few features as possible and deciding as early as possible, and evaluate it so that its accuracy holds on traffic recorded later.",
  { fill: PALE, line: NAVY, size: 18, align: "left", valign: "middle" });
const probs = [
  ["High cost", "Existing feature-based methods compute every feature over the whole session for every flow."],
  ["Late decision", "A session must end before it can be classified, so alerts come seconds after the attack starts."],
  ["Optimistic accuracy", "Random train/test splits of repetitive IoT traffic can report 99 %+ that does not hold on new traffic."],
];
probs.forEach(([h, b], i) => {
  const x = M + i * 4.08;
  box(s, x, 3.3, 3.85, 2.75, null, { fill: "FFFFFF", line: "C9D3DE" });
  num(s, x + 0.25, 3.5, i + 1, 0.5, RED);
  label(s, h, x + 0.9, 3.5, 2.8, 0.5, { size: 17, bold: true, color: INK });
  s.addText(b, { x: x + 0.25, y: 4.15, w: 3.35, h: 1.75, fontSize: 15, color: INK, valign: "top", margin: 0, isTextBox: true });
});

// ================================================================= 5. Objectives
s = content("Objectives", "Introduction");
const objs = [
  ["Reproduce", "Re-implement the base paper's feature-grouping IDS on real public IoT traffic."],
  ["Reduce cost", "Classify each flow with only the feature groups it needs (GroupCascade)."],
  ["Detect early", "Decide from the first packets of a flow instead of the complete session."],
  ["Strengthen features", "Add timing, packet-size and host-context feature groups."],
  ["Evaluate honestly", "Use temporal and leave-one-capture-out tests and check for shortcut features."],
];
objs.forEach(([h, b], i) => {
  const y = 1.45 + i * 1.0;
  num(s, M + 0.1, y + 0.12, i + 1, 0.52);
  label(s, h, M + 0.85, y, 3.0, 0.76, { size: 18, bold: true, color: NAVY });
  label(s, b, M + 3.9, y, 8.2, 0.76, { size: 16, color: INK });
});

// ================================================================= 6. Literature survey
pres.addSection({ title: "Background" });
s = content("Literature Survey", "Background");
s.addTable([
  [th("Work"), th("Approach"), th("Data"), th("Observation")],
  ["Doshi et al., 2018 [6]", "Flow features + classical ML for DDoS", "Consumer IoT testbed", "Few features suffice for DDoS; single attack type"],
  ["Meidan et al., 2018 [7]", "Deep autoencoders per device (N-BaIoT)", "9 IoT devices", "High accuracy; one model per device"],
  ["Mirsky et al., 2018 [8]", "Online ensemble of autoencoders (Kitsune)", "IoT / IP camera traffic", "Per-packet online detection; anomaly only"],
  ["Ullah and Mahmoud, 2021 [9]", "CNN-based IDS", "Bot-IoT, MQTT, IoT-23", "Accurate but compute-heavy for gateways"],
  ["Kumar et al., 2022 [10]", "Comparison of ML classifiers", "IoT traffic datasets", "Tree ensembles are strong and cheap"],
  [hl("He et al., 2024 [1] (base)"), hl("Semantic header features grouped by protocol role"), hl("Bot-IoT, MedBIoT, MQTT"), hl("> 99.5 % accuracy; full sessions, random split")],
], tableOpts({ x: M, y: 1.45, w: W - 2 * M, colW: [2.75, 3.6, 2.6, 3.18], rowH: 0.62, fontSize: 13 }));

// ================================================================= 7. Base paper
s = content("Base Paper: Feature Grouping for IoT IDS", "Background");
label(s, "M. He et al., \"A Lightweight and Efficient IoT Intrusion Detection Method Based on Feature Grouping,\" IEEE Internet of Things Journal, vol. 11, no. 2, 2024.",
  M, 1.25, W - 2 * M, 0.5, { size: 13, italic: true });
const bp = [["Fast protocol\nparsing", "PCAP to packet\nmetadata"], ["Session\nmerging", "5-tuple, keep\nfirst k sessions"],
  ["Feature\ngrouping", "basic, flags, status,\ncommunication, payload"], ["Classification", "DT, RF, KNN,\nXGBoost"]];
bp.forEach(([h, sub], i) => {
  const x = M + 0.1 + i * 3.1;
  box(s, x, 2.05, 2.6, 1.25, h, { fill: NAVY, line: NAVY, color: "FFFFFF", bold: true, size: 16 });
  label(s, sub, x, 3.4, 2.6, 0.8, { size: 13, align: "center", color: INK });
  if (i < 3) arrow(s, x + 2.6, 2.675, x + 3.1, 2.675, { color: NAVY });
});
box(s, M, 4.55, 5.9, 1.75, null, { fill: PALE, line: "C9D3DE" });
label(s, "Reported results", M + 0.25, 4.65, 5.4, 0.45, { size: 16, bold: true, color: NAVY });
bullets(s, ["> 99.5 % accuracy and F1 on three public datasets", "Lower parsing and training cost than CNN baselines"], M + 0.2, 5.1, 5.5, 1.2, 15, { psa: 4 });
box(s, M + 6.25, 4.55, 5.88, 1.75, null, { fill: "FBF3E6", line: GOLD });
label(s, "Stated future work", M + 6.5, 4.65, 5.4, 0.45, { size: 16, bold: true, color: GOLD });
bullets(s, ["Train detection models per attack and combine them", "Relate features across different protocols"], M + 6.45, 5.1, 5.5, 1.2, 15, { psa: 4 });

// ================================================================= 8. Research gaps
s = content("Research Gaps", "Background");
const gaps = [
  ["Groups are not used at inference", "Feature groups explain attacks after training, but every feature is still computed on the full session for every flow."],
  ["Feature selection ignores cost", "The F1 > 30 % rule keeps 28 to 34 of 43 features on our data, including all port and TTL fields."],
  ["Evaluation may be optimistic", "A random 70/30 split lets near-identical scan and flood sessions appear in both training and test data."],
];
gaps.forEach(([h, b], i) => {
  const y = 1.5 + i * 1.6;
  box(s, M, y, 0.28, 1.35, null, { fill: RED, line: RED, radius: 0, shape: pres.shapes.RECTANGLE });
  box(s, M + 0.28, y, W - 2 * M - 0.28, 1.35, null, { fill: PALE, line: PALE, radius: 0, shape: pres.shapes.RECTANGLE });
  label(s, h, M + 0.6, y + 0.12, 11, 0.5, { size: 18, bold: true, color: INK });
  label(s, b, M + 0.6, y + 0.62, 11.4, 0.62, { size: 15, color: INK });
});

// ================================================================= 9. Architecture (native diagram)
pres.addSection({ title: "Proposed System" });
s = content("Proposed System Architecture", "Proposed System");
// row 1: offline pipeline
const r1 = [["Raw PCAP", "IoT-23, MedBIoT"], ["Fast parser", "vectorised headers,\nIP-fragment reassembly"],
  ["Sessions + labels", "Zeek ground truth /\nsessioniser"], ["Feature groups", "8 groups at packet\ndepth 1, 2, 3, 5, 8, full"]];
r1.forEach(([h, sub], i) => {
  const x = M + 0.15 + i * 3.1;
  box(s, x, 1.45, 2.65, 1.3, [{ text: h, options: { bold: true, breakLine: true, fontSize: 15, color: NAVY } },
    { text: sub, options: { fontSize: 12, color: INK } }], { fill: PALEBLUE, line: BLUE });
  if (i < 3) arrow(s, x + 2.65, 2.1, x + 3.1, 2.1, { color: BLUE });
});
label(s, "Data preparation (re-implemented base pipeline)", M + 0.15, 1.05, 8, 0.35, { size: 12, bold: true, color: BLUE });
// row 2: proposed modules
const r2 = [["Cost model", "measured µs per\npacket per group"], ["CAGS search", "cost-aware choice of\ngroups and depth"],
  ["Cascade training", "stage models +\nthresholds (temporal)"], ["Online detection", "per-packet extractor\n+ early exit"]];
r2.forEach(([h, sub], i) => {
  const x = M + 0.15 + i * 3.1;
  box(s, x, 3.55, 2.65, 1.3, [{ text: h, options: { bold: true, breakLine: true, fontSize: 15, color: GREEN } },
    { text: sub, options: { fontSize: 12, color: INK } }], { fill: PALEGREEN, line: GREEN });
  if (i < 3) arrow(s, x + 2.65, 4.2, x + 3.1, 4.2, { color: GREEN });
});
label(s, "Proposed modules (this work)", M + 0.15, 3.15, 8, 0.35, { size: 12, bold: true, color: GREEN });
arrow(s, M + 0.15 + 3 * 3.1 + 1.325, 2.75, M + 0.15 + 3 * 3.1 + 1.325, 2.9, { color: LINE, noHead: true });
arrow(s, M + 0.15 + 3 * 3.1 + 1.325, 2.9, M + 0.15 + 1.325, 2.9, { color: LINE, noHead: true });
arrow(s, M + 0.15 + 1.325, 2.9, M + 0.15 + 1.325, 3.55, { color: LINE });
// row 3: outputs
box(s, M + 0.15 + 3 * 3.1, 5.55, 2.65, 0.95, "Alert: attack class,\nstage, packets used", { fill: "FBF3E6", line: GOLD, size: 13, bold: true });
arrow(s, M + 0.15 + 3 * 3.1 + 1.325, 4.85, M + 0.15 + 3 * 3.1 + 1.325, 5.55, { color: GOLD });
box(s, M + 0.15, 5.55, 5.75, 0.95, "Evaluation: random, de-duplicated, temporal and leave-one-capture-out protocols", { fill: PALE, line: "C9D3DE", size: 13 });

// ================================================================= 10. Feature groups + cost chart
s = content("Feature Groups and Measured Cost", "Proposed System");
const groups = [["B", "Basic", "ports, protocol, TTL, app signature", 0], ["F", "Flags", "SYN/ACK/FIN/RST/PSH/URG counts", 0],
  ["S", "Status", "connection state, handshake", 0], ["C", "Communication", "duration, bytes, packets", 0],
  ["P", "Payload", "payload size, entropy, printable", 0], ["T", "Timing", "inter-arrival, response latency", 1],
  ["Z", "Size", "packet-length statistics, windows", 1], ["H", "Host context", "host activity in past 60 s", 1]];
groups.forEach(([k, n, d, isNew], i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const x = M + col * 3.55, y = 1.4 + row * 1.28;
  box(s, x, y, 3.35, 1.1, null, { fill: isNew ? PALEGREEN : PALEBLUE, line: isNew ? GREEN : BLUE });
  s.addText(k, { x: x + 0.12, y: y + 0.15, w: 0.75, h: 0.8, fontSize: 28, bold: true, color: isNew ? GREEN : BLUE, align: "center",
    valign: "middle", margin: 0, isTextBox: true, fontFace: THEME.headFontFace });
  label(s, n + (isNew ? "  (new)" : ""), x + 0.95, y + 0.12, 2.3, 0.4, { size: 14, bold: true, color: INK });
  label(s, d, x + 0.95, y + 0.52, 2.35, 0.5, { size: 11.5, color: MUTED, valign: "top" });
});
s.addChart(pres.charts.BAR, [{ name: "µs per packet", labels: ["B", "C", "S", "F", "T", "Z", "P"], values: [0.37, 0.89, 1.05, 1.21, 1.24, 1.72, 2.43] }], {
  x: 7.85, y: 1.35, w: 4.9, h: 4.9, barDir: "bar", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd",
  dataLabelFormatCode: "0.00", showLegend: false, showTitle: true, title: "Measured extraction cost (µs per packet)",
  valAxisMinVal: 0, valAxisMaxVal: 3, ...chartStyle });
label(s, "H costs 17.2 µs once per flow. Measured on 790,000 real packets.", 7.85, 6.3, 4.9, 0.4, { size: 12, italic: true });

// ================================================================= 11. GroupCascade flowchart
s = content("GroupCascade Workflow", "Proposed System");
const sx = [0.75, 3.85, 6.95];
const st = [["Stage 1", "basic header fields\nof the 1st packet"], ["Stage 2", "+ communication\nfeatures, 2 packets"], ["Stage k", "more groups and\npackets (full session)"]];
box(s, 0.75, 1.35, 2.5, 0.75, "New flow arrives", { fill: NAVY, line: NAVY, color: "FFFFFF", bold: true, size: 14 });
arrow(s, 2.0, 2.1, 2.0, 2.45, { color: NAVY });
st.forEach(([h, sub], i) => {
  const x = sx[i];
  box(s, x, 2.45, 2.5, 1.2, [{ text: h, options: { bold: true, breakLine: true, fontSize: 15, color: NAVY } },
    { text: sub, options: { fontSize: 12, color: INK } }], { fill: PALEBLUE, line: BLUE });
  if (i < 2) {
    s.addShape(pres.shapes.FLOWCHART_DECISION, { x: x + 0.35, y: 4.05, w: 1.8, h: 1.05, fill: { color: "FBF3E6" },
      line: { color: GOLD, width: 1.25 }, objectName: `decision ${i + 1}` });
    label(s, "confident?", x + 0.35, 4.05, 1.8, 1.05, { size: 12, bold: true, align: "center", color: INK });
    arrow(s, x + 1.25, 3.65, x + 1.25, 4.05);
    arrow(s, x + 1.25, 5.1, x + 1.25, 5.75, { color: GREEN });
    label(s, "yes", x + 1.35, 5.25, 0.6, 0.3, { size: 12, color: GREEN, bold: true });
    arrow(s, x + 2.15, 4.575, x + 2.65, 4.575, { noHead: true });
    arrow(s, x + 2.65, 4.575, x + 2.65, 3.05, { noHead: true });
    arrow(s, x + 2.65, 3.05, sx[i + 1], 3.05);
    label(s, "no", x + 2.2, 4.2, 0.5, 0.3, { size: 12, color: RED, bold: true });
  } else {
    arrow(s, x + 1.25, 3.65, x + 1.25, 5.75, { color: GREEN });
    label(s, "always decides", x + 1.35, 4.5, 1.6, 0.3, { size: 12, color: GREEN, bold: true });
  }
});
box(s, 0.75, 5.75, 8.7, 0.8, "Decision: Benign / PortScan / C&C / DDoS / Attack  (with stage and packets used)",
  { fill: PALEGREEN, line: GREEN, bold: true, size: 14 });
box(s, 9.85, 1.35, 2.85, 5.2, null, { fill: PALE, line: "C9D3DE" });
label(s, "Key ideas", 10.05, 1.5, 2.5, 0.4, { size: 16, bold: true, color: NAVY });
bullets(s, ["Most attack flows are decided at Stage 1", "Hard flows pay for more groups and packets",
  "Stricter threshold for 'attack' than for 'benign' keeps false alarms low"], 10.0, 2.0, 2.6, 4.4, 14, { psa: 8 });

// ================================================================= 12. CAGS algorithm
s = content("CAGS: Cost-Aware Group Selection", "Proposed System");
const cs = [["Start", "no features,\ndepth = 1 packet"], ["Try moves", "add one group, or\nread one more packet"],
  ["Score", "F1 gain per µs of\nextra cost"], ["Pick best", "apply the best move,\nrecord a stage"], ["Tune", "thresholds on the\nlatest 25 % of data"]];
cs.forEach(([h, sub], i) => {
  const x = M + 0.05 + i * 2.46;
  box(s, x, 1.55, 2.1, 1.6, [{ text: h, options: { bold: true, breakLine: true, fontSize: 16, color: "FFFFFF" } },
    { text: sub, options: { fontSize: 12, color: "E6EEF7" } }], { fill: i === 4 ? GREEN : BLUE, line: i === 4 ? GREEN : BLUE });
  if (i < 4) arrow(s, x + 2.1, 2.35, x + 2.46, 2.35, { color: NAVY });
});
arrow(s, M + 0.05 + 3 * 2.46 + 1.05, 3.15, M + 0.05 + 3 * 2.46 + 1.05, 3.5, { noHead: true });
arrow(s, M + 0.05 + 3 * 2.46 + 1.05, 3.5, M + 0.05 + 1 * 2.46 + 1.05, 3.5, { noHead: true });
arrow(s, M + 0.05 + 1 * 2.46 + 1.05, 3.5, M + 0.05 + 1 * 2.46 + 1.05, 3.15);
label(s, "repeat until no move improves F1", M + 2.95, 3.55, 5, 0.35, { size: 12, italic: true, align: "center" });
box(s, M, 4.3, 6.0, 2.1, null, { fill: PALE, line: "C9D3DE" });
label(s, "Gain of a move", M + 0.25, 4.42, 5.5, 0.4, { size: 15, bold: true, color: NAVY });
label(s, "gain = (F1 after - F1 before) / (cost after - cost before)", M + 0.25, 4.95, 5.6, 0.5, { size: 15, color: INK });
label(s, "Example path found on IoT-23:  B@1  ->  BC@2  ->  BCS@2  ->  BCSZ@3  ->  ...", M + 0.25, 5.55, 5.6, 0.6, { size: 13, color: MUTED });
box(s, M + 6.25, 4.3, 5.88, 2.1, null, { fill: "FBF3E6", line: GOLD });
label(s, "Compared with the base paper", M + 6.5, 4.42, 5.4, 0.4, { size: 15, bold: true, color: GOLD });
bullets(s, ["Uses measured cost, not only accuracy", "Chooses groups and packet depth together", "About 100 light model fits (about 2 minutes)"],
  M + 6.45, 4.9, 5.5, 1.5, 14, { psa: 4 });

// ================================================================= 13. Datasets & setup
pres.addSection({ title: "Experiments" });
s = content("Datasets and Experimental Setup", "Experiments");
s.addTable([
  [th("Dataset"), th("Captures"), th("Packets"), th("Sessions used"), th("Classes")],
  ["IoT-23 (Stratosphere Lab)", "10", "3.0 M", "116,538", "Benign, PortScan, C&C, DDoS, Attack"],
  ["MedBIoT (TalTech)", "33", "7.5 M", "109,252", "Benign, Mirai C&C/Spread, BashLite C&C/Spread, Torii"],
], tableOpts({ x: M, y: 1.4, w: W - 2 * M, colW: [3.0, 1.3, 1.3, 1.8, 4.73], rowH: 0.55, fontSize: 13 }));
label(s, "Evaluation protocols", M, 3.35, 6, 0.4, { size: 16, bold: true, color: NAVY });
const prots = [["Random 70/30", "as in the base paper"], ["De-duplicated", "test rows seen in training removed"],
  ["Temporal", "latest 30 % of each capture is the test set"], ["Leave-one-out", "an entire capture or device is unseen"]];
prots.forEach(([h, sub], i) => {
  const x = M + i * 3.07;
  box(s, x, 3.85, 2.85, 1.25, [{ text: h, options: { bold: true, breakLine: true, fontSize: 15, color: NAVY } },
    { text: sub, options: { fontSize: 12, color: INK } }], { fill: i === 2 ? PALEGREEN : PALEBLUE, line: i === 2 ? GREEN : BLUE });
});
label(s, "Models: Decision Tree, Random Forest, KNN, XGBoost (as in the base paper) and an MLP. Metrics: macro-F1, false-positive rate, cost (µs per flow), time to decision. Five seeds; McNemar test for significance.",
  M, 5.4, W - 2 * M, 0.9, { size: 14, color: INK, valign: "top" });

// ================================================================= 14. Result: reproduction + shortcut audit
pres.addSection({ title: "Results" });
s = content("Result 1: Reproduction and Shortcut Audit", "Results");
s.addChart(pres.charts.BAR, [
  { name: "Random split (base paper)", labels: ["Base features", "Base, no ports/TTL", "All groups, no ports/TTL", "Ports + TTL only"], values: [0.9994, 0.8758, 0.9982, 0.9842] },
  { name: "Temporal split", labels: ["Base features", "Base, no ports/TTL", "All groups, no ports/TTL", "Ports + TTL only"], values: [0.9694, 0.8723, 0.9933, 0.7955] },
], { x: M, y: 1.35, w: 7.7, h: 5.25, barDir: "col", barGrouping: "clustered", chartColors: [BLUE, GOLD], showValue: true,
  dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", valAxisMinVal: 0.7, valAxisMaxVal: 1.05, valAxisMajorUnit: 0.05,
  showLegend: true, legendPos: "b", showTitle: true, title: "IoT-23, Random Forest, macro-F1 (mean of 5 seeds)", ...chartStyle });
box(s, 8.6, 1.45, 4.13, 5.1, null, { fill: PALE, line: "C9D3DE" });
label(s, "Findings", 8.85, 1.6, 3.7, 0.4, { size: 16, bold: true, color: NAVY });
bullets(s, ["Base paper reproduced: 0.9994 macro-F1", "Ports and TTL alone reach 0.984 under a random split but only 0.796 on later traffic",
  "Without these identifiers the base features drop to 0.876", "Our added groups keep 0.993 on later traffic"], 8.8, 2.1, 3.8, 4.3, 14.5, { psa: 8 });

// ================================================================= 15. Result: early detection (native line chart)
s = content("Result 2: Early Detection", "Results");
const depths = ["1", "2", "3", "5", "8", "full"];
s.addChart(pres.charts.LINE, [
  { name: "Base paper groups", labels: depths, values: [0.775, 0.983, 0.991, 0.995, 0.995, 0.995] },
  { name: "All groups (ours)", labels: depths, values: [0.971, 0.990, 0.993, 0.994, 0.994, 0.995] },
], { x: M, y: 1.35, w: 7.7, h: 5.25, chartColors: [BLUE, GREEN], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 8,
  showValue: false, valAxisMinVal: 0.75, valAxisMaxVal: 1.0, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00",
  showLegend: true, legendPos: "b", showTitle: true, title: "IoT-23, macro-F1 vs packets observed per flow (temporal split)",
  showCatAxisTitle: true, catAxisTitle: "Packets observed per flow", ...chartStyle });
box(s, 8.6, 1.45, 4.13, 2.3, null, { fill: PALEGREEN, line: GREEN });
s.addText("0.971", { x: 8.85, y: 1.6, w: 3.7, h: 0.9, fontSize: 44, bold: true, color: GREEN, margin: 0, isTextBox: true, fontFace: THEME.headFontFace });
label(s, "macro-F1 at the very first packet with all groups (base groups: 0.775)", 8.85, 2.55, 3.7, 1.0, { size: 14, color: INK, valign: "top" });
bullets(s, ["Host context alone reaches 0.971 before any reply arrives", "Same trend on MedBIoT: 0.873 vs 0.989 at the first packet"],
  8.6, 4.05, 4.13, 2.4, 14.5, { psa: 8 });

// ================================================================= 16. Result: GroupCascade
s = content("Result 3: GroupCascade vs Baselines (Temporal Split)", "Results");
s.addTable([
  [th("Method"), th("IoT-23 F1"), th("Cost (µs)"), th("Delay (s)"), th("MedBIoT F1"), th("Cost (µs)"), th("Delay (s)")],
  ["Base paper: Random Forest", "0.969", "58.7", "8.09", "0.996", "93.8", "26.1"],
  ["All groups, XGBoost (full)", "0.995", "100.5", "8.09", "0.996", "150.4", "26.1"],
  ["Static model, same budget", "0.902", "11.5", "0.23", "0.942", "4.4", "0.13"],
  [hl("GroupCascade (proposed)"), hl("0.992"), hl("17.5"), hl("3.22"), hl("0.989"), hl("5.6"), hl("0.29")],
], tableOpts({ x: M, y: 1.4, w: W - 2 * M, colW: [3.43, 1.45, 1.45, 1.45, 1.45, 1.45, 1.45], rowH: 0.5, fontSize: 13, align: "center" }));
const stats = [["3.4–27x", "lower feature-extraction cost"], ["2.5–90x", "faster decision"], ["44–62 %", "flows decided at the first packet"],
  ["19 / 20", "runs better than a static model with equal budget"]];
stats.forEach(([b, l], i) => {
  const x = M + i * 3.07;
  box(s, x, 4.25, 2.85, 1.65, null, { fill: PALE, line: "C9D3DE" });
  s.addText(b, { x: x + 0.15, y: 4.35, w: 2.55, h: 0.75, fontSize: 30, bold: true, color: i === 3 ? GOLD : BLUE, align: "center",
    margin: 0, isTextBox: true, fontFace: THEME.headFontFace });
  label(s, l, x + 0.15, 5.1, 2.55, 0.7, { size: 13, align: "center", color: INK, valign: "top" });
});
label(s, "False-positive rate 0.16 % (IoT-23) and 0.11 % (MedBIoT). Macro-F1 is 0.3 / 0.7 points below the best full model.",
  M, 6.15, W - 2 * M, 0.4, { size: 13, italic: true });

// ================================================================= 17. Result: cost & delay charts
s = content("Result 4: Cost and Time to Decision", "Results");
s.addChart(pres.charts.BAR, [{ name: "IoT-23", labels: ["Base RF", "Full XGBoost", "GroupCascade"], values: [58.7, 100.5, 17.5] },
  { name: "MedBIoT", labels: ["Base RF", "Full XGBoost", "GroupCascade"], values: [93.8, 150.4, 5.6] }], {
  x: M, y: 1.35, w: 5.95, h: 5.0, barDir: "col", barGrouping: "clustered", chartColors: [BLUE, GOLD], showValue: true,
  dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, showLegend: true, legendPos: "b", showTitle: true,
  title: "Feature-extraction cost per flow (µs, lower is better)", ...chartStyle });
s.addChart(pres.charts.BAR, [{ name: "IoT-23", labels: ["Base RF", "Full XGBoost", "GroupCascade"], values: [8.09, 8.09, 3.22] },
  { name: "MedBIoT", labels: ["Base RF", "Full XGBoost", "GroupCascade"], values: [26.13, 26.13, 0.29] }], {
  x: M + 6.2, y: 1.35, w: 5.95, h: 5.0, barDir: "col", barGrouping: "clustered", chartColors: [BLUE, GOLD], showValue: true,
  dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", valAxisMinVal: 0, showLegend: true, legendPos: "b", showTitle: true,
  title: "Mean time to decision (s, lower is better)", ...chartStyle });
label(s, "Temporal split, mean of 5 seeds.", M, 6.4, 6, 0.35, { size: 12, italic: true });

// ================================================================= 18. Interpretability
s = content("Result 5: Which Features Explain Each Attack", "Results");
img(s, "iot23/fig_shap_groups.png", M, 1.4, 6.6, 4.9, "Share of SHAP attribution per feature group and class");
box(s, 7.55, 1.45, 5.18, 4.85, null, { fill: PALE, line: "C9D3DE" });
label(s, "Interpretation (SHAP)", 7.8, 1.6, 4.7, 0.4, { size: 16, bold: true, color: NAVY });
bullets(s, ["DDoS: 99 % from TCP flags (Mirai's URG/ACK/PSH flood)", "PortScan: connection state + many hosts on one port",
  "C&C: host context (regular beaconing)", "MedBIoT BashLite C&C: printable payload (plain-text commands)"], 7.75, 2.1, 4.85, 4.1, 14.5, { psa: 8 });

// ================================================================= 19. Implementation & demo
s = content("Implementation and Live Detection", "Results");
box(s, M, 1.45, 6.4, 3.55, null, { fill: NAVY, line: NAVY });
s.addText([
  { text: "$ python -m gcids.detect run --pcap Mirai-34-1.pcap", options: { color: "CFE0F5", breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "ALERT C&C       stage=1  pkts=1  conf=1.000", options: { color: "F2C46D", breakLine: true } },
  { text: "ALERT PortScan  stage=1  pkts=1  conf=0.988", options: { color: "F2C46D", breakLine: true } },
  { text: "ALERT DDoS      stage=1  pkts=1  ...", options: { color: "F2C46D", breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Mirai capture: 4,275 alerts, median 1 packet", options: { color: "FFFFFF", breakLine: true } },
  { text: "Benign Echo capture: 0 alerts in 1,227 flows", options: { color: "FFFFFF" } },
], { x: M + 0.3, y: 1.65, w: 5.9, h: 3.2, fontSize: 13, fontFace: "Courier New", valign: "top", isTextBox: true });
s.addTable([
  [th("Component"), th("Technology")],
  ["Language", "Python 3"], ["Packet parsing", "NumPy (vectorised), own PCAP reader"], ["Models", "scikit-learn, XGBoost"],
  ["Explainability", "SHAP (TreeSHAP)"], ["Testing", "pytest, 12 unit tests"],
], tableOpts({ x: 7.3, y: 1.45, w: 5.43, colW: [2.0, 3.43], rowH: 0.55, fontSize: 13 }));
label(s, "The demo model was trained on all captures; the held-out results are on the previous slides.", M, 5.3, W - 2 * M, 0.4,
  { size: 12, italic: true });

// ================================================================= 20. Conclusion
pres.addSection({ title: "Conclusion" });
s = content("Conclusion", "Conclusion");
const concl = [["Reproduced", "The base paper's 99.9 % holds under its own random-split protocol."],
  ["Audited", "Ports and TTL alone reach 98 % there; the result drops on later traffic."],
  ["Proposed", "GroupCascade classifies each flow with only the feature groups it needs."],
  ["Achieved", "3.4–27x lower cost and 2.5–90x faster decisions, within 0.3–0.7 F1 points."]];
concl.forEach(([h, b], i) => {
  const y = 1.5 + i * 1.2;
  num(s, M + 0.1, y + 0.18, i + 1, 0.55, i === 3 ? GREEN : BLUE);
  label(s, h, M + 0.9, y, 2.4, 0.9, { size: 19, bold: true, color: NAVY });
  label(s, b, M + 3.3, y, 8.9, 0.9, { size: 17, color: INK });
});

// ================================================================= 21. Future scope
s = content("Limitations and Future Scope", "Conclusion");
box(s, M, 1.45, 5.95, 4.9, null, { fill: "F7E9E7", line: RED });
label(s, "Limitations", M + 0.25, 1.6, 5.4, 0.45, { size: 17, bold: true, color: RED });
bullets(s, ["Unseen malware families are detected only partly (47–73 %) by every feature set",
  "Costs measured with a Python reference implementation", "Two datasets; Bot-IoT and MQTT-IoT-IDS2020 need registration"],
  M + 0.2, 2.15, 5.5, 4.0, 15, { psa: 10 });
box(s, M + 6.2, 1.45, 5.93, 4.9, null, { fill: PALEGREEN, line: GREEN });
label(s, "Future scope", M + 6.45, 1.6, 5.4, 0.45, { size: 17, bold: true, color: GREEN });
bullets(s, ["Improve detection of unseen malware families", "Evaluate on more IoT datasets",
  "Deploy on a real gateway (e.g. Raspberry Pi) with a compiled extractor"], M + 6.4, 2.15, 5.5, 4.0, 15, { psa: 10 });

// ================================================================= 22. References
s = content("References", "Conclusion");
s.addText([
  "[1] M. He, Y. Huang, X. Wang, P. Wei, and X. Wang, \"A lightweight and efficient IoT intrusion detection method based on feature grouping,\" IEEE Internet Things J., vol. 11, no. 2, pp. 2935–2949, 2024.",
  "[2] S. Garcia, A. Parmisano, and M. J. Erquiaga, \"IoT-23: A labeled dataset with malicious and benign IoT network traffic,\" Zenodo, 2020.",
  "[3] A. Guerra-Manzanares, J. Medina-Galindo, H. Bahsi, and S. Nõmm, \"MedBIoT: Generation of an IoT botnet dataset in a medium-sized IoT network,\" in Proc. ICISSP, 2020, pp. 207–218.",
  "[4] M. Antonakakis et al., \"Understanding the Mirai botnet,\" in Proc. USENIX Security, 2017, pp. 1093–1110.",
  "[5] D. Arp et al., \"Dos and don'ts of machine learning in computer security,\" in Proc. USENIX Security, 2022.",
  "[6] R. Doshi, N. Apthorpe, and N. Feamster, \"Machine learning DDoS detection for consumer IoT devices,\" in Proc. IEEE SPW, 2018, pp. 29–35.",
  "[7] Y. Meidan et al., \"N-BaIoT—Network-based detection of IoT botnet attacks using deep autoencoders,\" IEEE Pervasive Comput., vol. 17, no. 3, 2018.",
  "[8] Y. Mirsky, T. Doitshman, Y. Elovici, and A. Shabtai, \"Kitsune: An ensemble of autoencoders for online network intrusion detection,\" in Proc. NDSS, 2018.",
  "[9] I. Ullah and Q. H. Mahmoud, \"Design and development of a deep learning-based model for anomaly detection in IoT networks,\" IEEE Access, vol. 9, 2021.",
  "[10] R. Kumar, M. Swarnkar, G. Singal, and N. Kumar, \"IoT network traffic classification using machine learning algorithms,\" IEEE Internet Things J., vol. 9, no. 2, 2022.",
].map((t, i, a) => ({ text: t, options: { breakLine: i < a.length - 1 } })),
  { x: M, y: 1.35, w: W - 2 * M, h: 5.3, fontSize: 12, color: INK, valign: "top", paraSpaceAfter: 6, isTextBox: true });

// ================================================================= 23. Thank you
s = pres.addSlide({ masterName: "CLOSING", sectionTitle: "Conclusion" });
s.addText("Thank You", { placeholder: "title" });
s.addText([{ text: "Questions and discussion", options: { breakLine: true } }, { text: " ", options: { breakLine: true } },
  { text: "Sravya Missula   |   Snigdha Jallipalli   |   Charitha Shree Jangam" }], { placeholder: "body" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
