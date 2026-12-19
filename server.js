const fs = require("fs");
const http = require("http");
const path = require("path");
const crypto = require("crypto");
const { spawn, spawnSync } = require("child_process");
const skillReviewService = require("./shuying_app/services/skillReviewService");
let ttsService;
try {
  ttsService = require("./shuying_app/services/ttsService");
} catch (_error) {
  ttsService = {
    handle: (_req, res) => sendJson(res, 503, { ok: false, error: "声音克隆服务入口缺失，数据反馈等本地接口不受影响。" }),
  };
}

const root = __dirname;
const port = Number(process.env.PORT || 5188);
const videoRecognitionRoot = path.join(root, "work", "video-recognition");
const videoRecognitionUploadDir = path.join(videoRecognitionRoot, "uploads");
const videoRecognitionJobDir = path.join(videoRecognitionRoot, "jobs");
const videoRecognitionBridge = path.join(root, "shuying_app", "services", "video_recognition_bridge.py");
const localApiRoot = path.join(root, "work", "local-api");
const localStorePaths = {
  appSettings: path.join(localApiRoot, "settings.json"),
  tasks: path.join(localApiRoot, "tasks.json"),
  sourceLinks: path.join(localApiRoot, "source-links.json"),
  library: path.join(localApiRoot, "learning-library.json"),
  feedback: path.join(localApiRoot, "feedback.json"),
};
const activeVideoRecognitionChildren = new Map();
const activeLocalTaskChildren = new Map();
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".svg": "image/svg+xml; charset=utf-8",
  ".mp4": "video/mp4",
  ".mov": "video/quicktime",
  ".mkv": "video/x-matroska",
  ".avi": "video/x-msvideo",
  ".wav": "audio/wav",
  ".mp3": "audio/mpeg",
  ".m4a": "audio/mp4",
  ".flac": "audio/flac",
  ".ogg": "audio/ogg",
  ".aac": "audio/aac",
};

function sendJson(res, status, payload) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(JSON.stringify(payload));
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let body = "";
    req.on("data", chunk => {
      body += chunk;
      if (body.length > 1024 * 1024) {
        reject(Object.assign(new Error("Body too large"), { statusCode: 413 }));
        req.destroy();
      }
    });
    req.on("end", () => {
      if (!body.trim()) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(body));
      } catch (error) {
        reject(Object.assign(error, { statusCode: 400 }));
      }
    });
    req.on("error", reject);
  });
}

function readBinaryBody(req, limitBytes = 2 * 1024 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", chunk => {
      size += chunk.length;
      if (size > limitBytes) {
        reject(Object.assign(new Error("Uploaded file is too large"), { statusCode: 413 }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}

async function readMultipartFile(req) {
  const contentType = req.headers["content-type"] || "";
  const match = /boundary=(?:"([^"]+)"|([^;]+))/i.exec(contentType);
  if (!match) throw Object.assign(new Error("缺少 multipart boundary"), { statusCode: 400 });
  const boundary = match[1] || match[2];
  const body = await readBinaryBody(req, 12 * 1024 * 1024 * 1024);
  const raw = body.toString("latin1");
  const parts = raw.split(`--${boundary}`);
  for (const part of parts) {
    if (!/filename=/i.test(part)) continue;
    const headerEnd = part.indexOf("\r\n\r\n");
    if (headerEnd < 0) continue;
    const headers = part.slice(0, headerEnd);
    let fileBody = part.slice(headerEnd + 4);
    if (fileBody.endsWith("\r\n")) fileBody = fileBody.slice(0, -2);
    const filenameMatch = /filename="([^"]*)"/i.exec(headers);
    return {
      filename: filenameMatch ? filenameMatch[1] : "video.mp4",
      data: Buffer.from(fileBody, "latin1"),
    };
  }
  throw Object.assign(new Error("没有找到上传的视频文件"), { statusCode: 400 });
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function safeUploadName(value) {
  const text = String(value || "video.mp4")
    .replace(/[<>:"/\\|?*\x00-\x1F]/g, "_")
    .replace(/\s+/g, " ")
    .trim();
  return text || "video.mp4";
}

function writeJsonFile(filePath, payload) {
  ensureDir(path.dirname(filePath));
  const tempPath = `${filePath}.${process.pid}.tmp`;
  fs.writeFileSync(tempPath, JSON.stringify(payload, null, 2), "utf8");
  fs.renameSync(tempPath, filePath);
}

function readJsonFile(filePath, fallback = null) {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch (_error) {
    return fallback;
  }
}

function normalizeAccountId(value) {
  return String(value || "local-user").trim().toLowerCase().replace(/[^a-z0-9@._-]/g, "").slice(0, 80) || "local-user";
}

function localDateTime(value = new Date()) {
  const date = value instanceof Date ? value : new Date(value);
  const safeDate = Number.isNaN(date.getTime()) ? new Date() : date;
  const two = part => String(part).padStart(2, "0");
  return `${safeDate.getFullYear()}-${two(safeDate.getMonth() + 1)}-${two(safeDate.getDate())} ${two(safeDate.getHours())}:${two(safeDate.getMinutes())}`;
}

function stableLibraryId(seed = "") {
  const text = String(seed || "library-item");
  let hash = 0;
  for (let index = 0; index < text.length; index += 1) {
    hash = ((hash << 5) - hash + text.charCodeAt(index)) | 0;
  }
  return `library-${Math.abs(hash).toString(36)}`;
}

function basenameFromPath(value = "") {
  return String(value || "").trim().split(/[\\/]/).filter(Boolean).pop() || "";
}

function parseLibraryTags(value) {
  const rawTags = Array.isArray(value)
    ? value
    : String(value || "").split(/[，,、\n]/);
  const tags = rawTags
    .map(tag => String(tag || "").trim())
    .filter(Boolean)
    .map(tag => tag.slice(0, 18));
  return Array.from(new Set(tags)).slice(0, 8);
}

function isFeedbackLearningSource(source = "") {
  return ["数据反馈", "用户反馈", "反馈库"].includes(String(source || "").trim());
}

function shouldKeepLearningItem(item = {}) {
  if (item.learn === false) return false;
  if (!["字幕", "文案"].includes(item.type)) return false;
  if (item.learn === true) return true;
  if (!["可复用", "已校对", "完成"].includes(item.status)) return false;
  if (item.source === "软件提取") return true;
  if (item.source === "用户上传") return item.type === "文案";
  if (isFeedbackLearningSource(item.source)) return item.type === "文案";
  return false;
}

function normalizeLibraryItem(item = {}) {
  const type = String(item.type || "文案").trim().slice(0, 12) || "文案";
  const source = String(item.source || "用户上传").trim().slice(0, 24) || "用户上传";
  const status = String(item.status || (type === "文案" ? "可复用" : "需确认")).trim().slice(0, 16);
  const pathValue = String(item.path || "").trim().slice(0, 320);
  const content = String(item.content || item.script || "").trim().slice(0, 12000);
  const title = String(item.title || basenameFromPath(pathValue) || (type === "文案" ? "未命名文案" : "未命名资料")).trim().slice(0, 80);
  if (!title && !pathValue && !content) return null;
  const seed = [item.id, source, type, title, pathValue, item.feedbackRecordId, item.createdAt].filter(Boolean).join("|");
  const normalized = {
    id: String(item.id || stableLibraryId(seed)).slice(0, 96),
    title,
    type,
    source,
    status,
    updated: localDateTime(item.updated || item.createdAt || new Date()),
    size: String(item.size || (content ? `${content.length.toLocaleString("zh-CN")} 字` : pathValue ? "本地文件" : "已记录")).slice(0, 24),
    detail: String(item.detail || item.notes || (type === "文案" ? "文案已写入学习库，后续生成可直接调用。" : "资料只做资源归档，不进入学习库。")).trim().slice(0, 160),
    tags: parseLibraryTags(item.tags),
    path: pathValue,
    content,
    createdAt: item.createdAt || new Date().toISOString(),
    learn: typeof item.learn === "boolean" ? item.learn : undefined,
  };
  if (item.accountId) normalized.accountId = String(item.accountId).slice(0, 64);
  if (item.feedbackRecordId) normalized.feedbackRecordId = String(item.feedbackRecordId).slice(0, 80);
  normalized.learn = shouldKeepLearningItem(normalized);
  return normalized;
}

function mergeLibraryItems(...lists) {
  const merged = new Map();
  lists.flat().forEach(rawItem => {
    const item = normalizeLibraryItem(rawItem);
    if (!item || !shouldKeepLearningItem(item)) return;
    const previous = merged.get(item.id);
    merged.set(item.id, previous
      ? { ...previous, ...item, tags: Array.from(new Set([...(previous.tags || []), ...(item.tags || [])])).slice(0, 8) }
      : item);
  });
  return Array.from(merged.values()).sort((left, right) => String(right.updated || "").localeCompare(String(left.updated || "")));
}

function legacyLibraryItemsFromStore(store) {
  if (Array.isArray(store)) return store;
  if (Array.isArray(store?.items)) return store.items;
  if (!store || typeof store !== "object") return [];
  return Object.keys(store)
    .filter(key => /^\d+$/.test(key))
    .sort((left, right) => Number(left) - Number(right))
    .map(key => store[key]);
}

function readLibraryItems(accountId) {
  const id = normalizeAccountId(accountId);
  const store = readJsonFile(localStorePaths.library, { users: {} });
  return mergeLibraryItems(
    legacyLibraryItemsFromStore(store),
    store.users?.[id]?.items || [],
  );
}

function writeLibraryItems(accountId, items) {
  const id = normalizeAccountId(accountId);
  const rawStore = readJsonFile(localStorePaths.library, { users: {} }) || { users: {} };
  const store = Array.isArray(rawStore) ? { items: rawStore, users: {} } : { ...rawStore, users: rawStore.users || {} };
  Object.keys(store).filter(key => /^\d+$/.test(key)).forEach(key => delete store[key]);
  if (!Array.isArray(store.items)) store.items = legacyLibraryItemsFromStore(rawStore);
  const users = store.users || {};
  users[id] = {
    ...(users[id] || {}),
    items: mergeLibraryItems(items),
    updatedAt: new Date().toISOString(),
  };
  writeJsonFile(localStorePaths.library, { ...store, users });
  return users[id].items;
}

function libraryItemFromImportPayload(payload = {}) {
  const type = String(payload.type || "文案").trim();
  if (type !== "文案") return null;
  const pathValue = String(payload.path || "").trim();
  const notes = String(payload.notes || "").trim();
  const title = String(payload.title || basenameFromPath(pathValue) || "用户上传文案").trim();
  return normalizeLibraryItem({
    id: `upload-script-${stableLibraryId(`${title}|${pathValue}|${notes}`)}`,
    title,
    type: "文案",
    source: "用户上传",
    status: "可复用",
    updated: new Date(),
    createdAt: new Date().toISOString(),
    size: notes ? `${notes.length.toLocaleString("zh-CN")} 字` : "TXT 文案",
    detail: notes || "用户上传文案已写入学习库，后续生成可直接调用。",
    tags: [...parseLibraryTags(payload.tags), "用户上传"],
    path: pathValue,
    content: notes,
    learn: true,
  });
}

function dataFeedbackRuntimeDir() { const dir = path.join(localApiRoot,"data-feedback");ensureDir(dir);return dir; }
function dataFeedbackCandidateDirs() { return [dataFeedbackRuntimeDir()]; }

function normalizeFeedbackAccountName(value) {
  const normalized = String(value || "默认账号")
    .normalize("NFKC")
    .trim()
    .replace(/\s+/g, "")
    .replace(/[\\/:*?"<>|]+/g, "")
    .replace(/^[. ]+|[. ]+$/g, "");
  return normalized.slice(0, 40) || "默认账号";
}

function feedbackAccountSlug(name) {
  const label = normalizeFeedbackAccountName(name);
  const digest = crypto.createHash("sha1").update(label, "utf8").digest("hex").slice(0, 10);
  const ascii = label.replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "").toLowerCase() || "account";
  return `${ascii.slice(0, 24)}_${digest}`;
}

function normalizeFeedbackAccount(account = {}) {
  const name = normalizeFeedbackAccountName(account.name || account.label || account.account_name || "默认账号");
  return {
    id: String(account.id || account.accountId || feedbackAccountSlug(name)).trim().slice(0, 64) || feedbackAccountSlug(name),
    name,
    platform: sanitizeText(account.platform || "抖音", 20) || "抖音",
    fans: sanitizeText(account.fans || account.follower_count || "", 24),
    createdAt: account.createdAt || account.created_at || nowIso(),
  };
}

function normalizeFeedbackText(text) {
  return String(text || "")
    .normalize("NFKC")
    .replace(/```(?:json|txt|text|markdown)?|```/gi, "")
    .replace(/\s+/g, "")
    .trim();
}

function feedbackDigest(text) {
  return crypto.createHash("sha256").update(normalizeFeedbackText(text), "utf8").digest("hex").slice(0, 24);
}

function countFeedbackChars(text) {
  return Array.from(String(text || "").replace(/\s/g, "")).length;
}

function parseSimpleChineseNumber(text) {
  const digits = { 零: 0, 〇: 0, 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9 };
  const units = { 十: 10, 百: 100, 千: 1000, 万: 10000, 亿: 100000000 };
  let total = 0;
  let section = 0;
  let number = 0;
  for (const char of String(text || "")) {
    if (Object.prototype.hasOwnProperty.call(digits, char)) {
      number = digits[char];
    } else if (char === "万" || char === "亿") {
      section = (section + number) || 1;
      total += section * units[char];
      section = 0;
      number = 0;
    } else if (Object.prototype.hasOwnProperty.call(units, char)) {
      section += (number || 1) * units[char];
      number = 0;
    }
  }
  return total + section + number;
}

function parseFeedbackMetricNumber(value) {
  const text = String(value ?? "").trim().replace(/[,，\s]/g, "").replace(/%/g, "");
  if (!text || ["-", "--", "暂无", "空", "无", "未知"].includes(text)) return null;
  let number = null;
  const arabic = text.match(/-?\d+(?:\.\d+)?/);
  if (arabic) {
    number = Number(arabic[0]);
    const suffix = text.slice(arabic.index + arabic[0].length, arabic.index + arabic[0].length + 1);
    if (suffix === "亿" && Math.abs(number) < 100000000) number *= 100000000;
    else if (suffix === "万" && Math.abs(number) < 10000) number *= 10000;
    else if (suffix === "千" && Math.abs(number) < 1000) number *= 1000;
    else if (suffix === "百" && Math.abs(number) < 100) number *= 100;
  } else {
    const chinese = text.match(/[零〇一二两三四五六七八九十百千万亿]+/);
    if (chinese) number = parseSimpleChineseNumber(chinese[0]);
  }
  return Number.isFinite(number) ? number : null;
}

function clampFeedbackPercent(value) {
  const number = parseFeedbackMetricNumber(value);
  if (number == null) return null;
  return Math.max(0, Math.min(100, number));
}

function feedbackRatio(views, fans) {
  const viewCount = parseFeedbackMetricNumber(views);
  const fanCount = parseFeedbackMetricNumber(fans);
  if (viewCount == null || fanCount == null || fanCount <= 0) return null;
  return Math.round((Math.max(0, viewCount) / fanCount) * 10000) / 10000;
}

const defaultFeedbackThresholds = {
  viral_ratio: 8,
  strong_ratio: 3,
  expected_ratio: 1,
  low_ratio: 0.5,
  source: "体量分桶兜底",
  bucket: "未知体量",
};

const feedbackFollowerBuckets = [
  { max: 10000, bucket: "一万粉以下", viral_ratio: 8, strong_ratio: 3, expected_ratio: 1, low_ratio: 0.45 },
  { max: 100000, bucket: "一万到十万粉", viral_ratio: 5, strong_ratio: 2, expected_ratio: 0.7, low_ratio: 0.3 },
  { max: 1000000, bucket: "十万到百万粉", viral_ratio: 2.5, strong_ratio: 1, expected_ratio: 0.35, low_ratio: 0.15 },
  { max: Infinity, bucket: "百万粉以上", viral_ratio: 1.2, strong_ratio: 0.55, expected_ratio: 0.2, low_ratio: 0.08 },
];

function followerBucketThresholds(fans) {
  const fanCount = parseFeedbackMetricNumber(fans);
  if (fanCount == null || fanCount <= 0) return { ...defaultFeedbackThresholds };
  const bucket = feedbackFollowerBuckets.find(item => fanCount <= item.max) || feedbackFollowerBuckets[feedbackFollowerBuckets.length - 1];
  return { ...defaultFeedbackThresholds, ...bucket, source: "体量分桶兜底" };
}

function percentile(values, ratio) {
  const sorted = values.map(Number).filter(value => Number.isFinite(value) && value >= 0).sort((left, right) => left - right);
  if (!sorted.length) return 0;
  if (sorted.length === 1) return sorted[0];
  const pos = (sorted.length - 1) * Math.max(0, Math.min(1, ratio));
  const lower = Math.floor(pos);
  const upper = Math.ceil(pos);
  if (lower === upper) return sorted[lower];
  return sorted[lower] * (1 - (pos - lower)) + sorted[upper] * (pos - lower);
}

function normalizePerformanceThresholds(thresholds = {}, fans = null) {
  const base = { ...followerBucketThresholds(fans), ...(thresholds && typeof thresholds === "object" ? thresholds : {}) };
  let low = Math.max(Number(base.low_ratio) || 0.01, 0.01);
  let expected = Math.max(Number(base.expected_ratio) || low, low);
  let strong = Math.max(Number(base.strong_ratio) || expected, expected);
  let viral = Math.max(Number(base.viral_ratio) || strong, strong);
  if (expected <= low) expected = low * 1.2;
  if (strong <= expected) strong = expected * 1.4;
  if (viral <= strong) viral = strong * 1.5;
  return {
    viral_ratio: Number(viral.toFixed(4)),
    strong_ratio: Number(strong.toFixed(4)),
    expected_ratio: Number(expected.toFixed(4)),
    low_ratio: Number(low.toFixed(4)),
    source: sanitizeText(base.source || "体量分桶兜底", 24),
    bucket: sanitizeText(base.bucket || "未知体量", 24),
  };
}

function buildPerformanceThresholds(ratios = [], fans = []) {
  const ratioValues = ratios.map(Number).filter(value => Number.isFinite(value) && value >= 0);
  const fanValues = fans.map(parseFeedbackMetricNumber).filter(value => value != null && value > 0);
  const medianFans = fanValues.length ? percentile(fanValues, 0.5) : null;
  if (ratioValues.length < 8) return normalizePerformanceThresholds({}, medianFans);
  return normalizePerformanceThresholds({
    viral_ratio: percentile(ratioValues, 0.9),
    strong_ratio: percentile(ratioValues, 0.75),
    expected_ratio: percentile(ratioValues, 0.5),
    low_ratio: percentile(ratioValues, 0.25),
    source: "账号历史校准",
    bucket: followerBucketThresholds(medianFans).bucket,
  }, medianFans);
}

function classifyFeedbackPerformance(ratio, thresholds = {}) {
  const value = Number(ratio);
  if (!Number.isFinite(value)) return "";
  const line = normalizePerformanceThresholds(thresholds);
  if (value >= line.viral_ratio) return "爆款";
  if (value >= line.strong_ratio) return "高表现";
  if (value >= line.expected_ratio) return "达标";
  if (value >= line.low_ratio) return "一般";
  return "低于账号体量";
}

function feedbackAgeWeight(period, customTime = "") {
  const age = String(period || "").trim();
  if (age === "今天数据" || age === "当天数据") return 0.4;
  if (age === "昨天数据") return 0.75;
  if (age === "两天数据") return 1;
  const detail = String(customTime || "").trim();
  if (/(小时|0\s*-\s*6|0到6|当天|当日|今天|今日)/.test(detail)) return 0.45;
  if (/(昨天|昨日|24\s*小时|第\s*2\s*天|第二天)/.test(detail)) return 0.75;
  if (/(两天|2天|二天|48\s*小时)/.test(detail)) return 1;
  if (/(三天|3天|第\s*3\s*天|第三天|72\s*小时)/.test(detail)) return 0.9;
  return 0.7;
}

function feedbackReachScore(views, fans, thresholds = {}) {
  const viewCount = parseFeedbackMetricNumber(views);
  if (viewCount == null) return 0;
  const ratio = feedbackRatio(viewCount, fans);
  if (ratio == null) return Math.log10(Math.max(viewCount, 1) + 1) * 8;
  const line = normalizePerformanceThresholds(thresholds, fans);
  const absoluteSignal = Math.log10(Math.max(viewCount, 1) + 1) * 2;
  let relativeSignal = 0;
  if (ratio >= line.viral_ratio) {
    relativeSignal = 42 + Math.min(Math.log10((ratio / Math.max(line.viral_ratio, 0.01)) + 1) * 8, 10);
  } else if (ratio >= line.strong_ratio) {
    relativeSignal = 32 + ((ratio - line.strong_ratio) / Math.max(line.viral_ratio - line.strong_ratio, 0.01)) * 8;
  } else if (ratio >= line.expected_ratio) {
    relativeSignal = 22 + ((ratio - line.expected_ratio) / Math.max(line.strong_ratio - line.expected_ratio, 0.01)) * 8;
  } else if (ratio >= line.low_ratio) {
    relativeSignal = 12 + ((ratio - line.low_ratio) / Math.max(line.expected_ratio - line.low_ratio, 0.01)) * 8;
  } else {
    relativeSignal = Math.max(0, ratio / Math.max(line.low_ratio, 0.01) * 8);
    relativeSignal -= Math.min(((line.low_ratio - ratio) / Math.max(line.low_ratio, 0.01)) * 8, 8);
  }
  return Math.max(0, absoluteSignal + relativeSignal);
}

function isFeedbackDialogueLine(line) {
  return /^\s*[\[【（(][^\]】）)]{1,18}[\]】）)]/.test(String(line || ""));
}

function isFeedbackIncrementLine(line) {
  return /^\s*(?:\[?增量\]?|【增量】|新增|补充|转折|反转)/.test(String(line || ""));
}

function feedbackVerdictFromScore(score) {
  const value = Number(score) || 0;
  if (value >= 105) return "爆款";
  if (value >= 82) return "高表现";
  if (value >= 58) return "达标";
  if (value > 0) return "避坑";
  return "待学习";
}

function scoreFeedbackRecord(record = {}, thresholds = {}) {
  const script = String(record.script || "");
  const charCount = countFeedbackChars(script);
  const lines = script.split(/\r?\n/).filter(line => line.trim());
  const lineCount = Math.max(lines.length, 1);
  const dialogueRatio = lines.filter(isFeedbackDialogueLine).length / lineCount;
  const incrementCount = lines.filter(isFeedbackIncrementLine).length;
  let score = 0;
  const completion = clampFeedbackPercent(record.completionRate);
  const fiveSec = clampFeedbackPercent(record.fiveSecRate);
  const twoSec = clampFeedbackPercent(record.twoSecRate);
  if (completion != null) score += Math.min(completion, 100) * 0.42;
  if (fiveSec != null) score += Math.min(fiveSec, 100) * 0.18;
  if (twoSec != null) score += Math.min(twoSec, 100) * 0.12;
  if (parseFeedbackMetricNumber(record.plays) != null) score += feedbackReachScore(record.plays, record.fans, thresholds);
  for (const [key, weight] of [["likes", 6], ["comments", 4], ["shares", 5], ["saves", 3.5], ["follows", 6.5]]) {
    const value = parseFeedbackMetricNumber(record[key]);
    if (value != null) score += Math.log10(Math.max(value, 1) + 1) * weight;
  }
  const avgWatch = parseFeedbackMetricNumber(record.avgWatchTime);
  if (avgWatch != null) score += Math.min(Math.max(avgWatch, 0), 1200) / 22;
  if (charCount >= 500) score += Math.min(charCount / 12000, 1) * 7;
  if (lineCount >= 18) score += Math.min(lineCount / 90, 1) * 5;
  if (dialogueRatio > 0.08) score += 4;
  if (incrementCount > 0) score += Math.min(incrementCount, 8) * 1.2;
  if (record.source === "精选作品") score += 2;
  else if (record.source === "爆款洗稿") score += 1.2;
  else if (record.source === "视频识别文案") score += 0.8;
  return Number((score * feedbackAgeWeight(record.period, record.customTime)).toFixed(3));
}

function feedbackMetricSummary(record = {}) {
  const parts = [
    ["平台", record.platform],
    ["当前粉丝数", record.fans],
    ["播放量", record.plays],
    ["完播率", record.completionRate],
    ["平均观看时长", record.avgWatchTime],
    ["5秒完播率", record.fiveSecRate],
    ["2秒完播率", record.twoSecRate],
    ["点赞", record.likes],
    ["评论", record.comments],
    ["分享", record.shares],
    ["收藏", record.saves],
    ["关注", record.follows],
    ["备注", record.note],
  ].filter(([, value]) => String(value || "").trim());
  return parts.map(([label, value]) => `${label}：${value}`).join("\n");
}

function normalizeFeedbackRecord(record = {}, account = {}) {
  const accountId = String(record.accountId || account.id || "").slice(0, 64);
  if (!accountId) return null;
  const normalized = {
    id: String(record.id || record.legacyEntryId || `feedback-${Date.now()}`).slice(0, 80),
    legacyEntryId: String(record.legacyEntryId || record.id || "").slice(0, 80),
    accountId,
    createdAt: record.createdAt || record.created_at || nowIso(),
    period: sanitizeText(record.period || record.data_age || "两天数据", 24),
    customTime: sanitizeText(record.customTime || record.data_age_detail || "", 36),
    source: sanitizeText(record.source || "数据反馈", 24),
    platform: sanitizeText(record.platform || account.platform || "", 20),
    fans: sanitizeText(record.fans || record.follower_count || account.fans || "", 24),
    plays: sanitizeText(record.plays || record.views || "", 24),
    completionRate: sanitizeText(record.completionRate || record.completion_rate || "", 24),
    avgWatchTime: sanitizeText(record.avgWatchTime || record.avg_watch_seconds || "", 24),
    fiveSecRate: sanitizeText(record.fiveSecRate || record.five_second_completion_rate || "", 24),
    twoSecRate: sanitizeText(record.twoSecRate || record.two_second_completion_rate || "", 24),
    likes: sanitizeText(record.likes || "", 24),
    comments: sanitizeText(record.comments || "", 24),
    shares: sanitizeText(record.shares || "", 24),
    saves: sanitizeText(record.saves || record.favorites || "", 24),
    follows: sanitizeText(record.follows || "", 24),
    note: String(record.note || "").trim().slice(0, 160),
    script: String(record.script || "").trim().slice(0, 12000),
  };
  const score = Number(record.score);
  normalized.score = Number.isFinite(score) ? Number(score.toFixed(3)) : scoreFeedbackRecord(normalized);
  normalized.verdict = sanitizeText(record.verdict || feedbackVerdictFromScore(normalized.score), 16);
  if (record.performanceLevel) normalized.performanceLevel = sanitizeText(record.performanceLevel, 24);
  if (record.viewFollowerRatio != null) normalized.viewFollowerRatio = Number(record.viewFollowerRatio);
  if (record.followerBucket) normalized.followerBucket = sanitizeText(record.followerBucket, 24);
  if (record.performanceThresholdsSource) normalized.performanceThresholdsSource = sanitizeText(record.performanceThresholdsSource, 24);
  return normalized;
}

function feedbackRecordToLegacyEntry(record = {}, account = {}, thresholds = {}) {
  const summary = feedbackMetricSummary(record);
  const script = String(record.script || "").trim();
  const textForDigest = script || summary || JSON.stringify(record);
  const digest = feedbackDigest(textForDigest);
  const lines = script.split(/\r?\n/).filter(line => line.trim());
  const dialogueCount = lines.filter(isFeedbackDialogueLine).length;
  const ratio = feedbackRatio(record.plays, record.fans);
  const line = normalizePerformanceThresholds(thresholds, record.fans);
  const score = scoreFeedbackRecord(record, line);
  return {
    id: String(record.legacyEntryId || record.id || digest).slice(0, 80),
    created_at: new Date(record.createdAt || nowIso()).toISOString().slice(0, 19),
    source: sanitizeText(record.source || "数据反馈", 24),
    account_name: normalizeFeedbackAccountName(account.name),
    platform: sanitizeText(record.platform || account.platform || "", 20),
    movie_name: "",
    presenter_name: "",
    data_age: sanitizeText(record.period || "两天数据", 24),
    data_age_detail: sanitizeText(record.customTime || "", 36),
    script,
    script_is_metric_summary: !script && Boolean(summary),
    metric_summary: summary,
    script_digest: digest,
    char_count: countFeedbackChars(script),
    line_count: lines.length,
    dialogue_line_count: dialogueCount,
    increment_line_count: lines.filter(isFeedbackIncrementLine).length,
    dialogue_ratio: Number((dialogueCount / Math.max(lines.length, 1)).toFixed(3)),
    follower_count: parseFeedbackMetricNumber(record.fans),
    views: parseFeedbackMetricNumber(record.plays),
    view_follower_ratio: ratio,
    performance_level: classifyFeedbackPerformance(ratio, line),
    performance_thresholds_source: line.source,
    follower_bucket: line.bucket,
    completion_rate: clampFeedbackPercent(record.completionRate),
    five_second_completion_rate: clampFeedbackPercent(record.fiveSecRate),
    two_second_completion_rate: clampFeedbackPercent(record.twoSecRate),
    avg_watch_seconds: parseFeedbackMetricNumber(record.avgWatchTime),
    likes: parseFeedbackMetricNumber(record.likes),
    comments: parseFeedbackMetricNumber(record.comments),
    shares: parseFeedbackMetricNumber(record.shares),
    favorites: parseFeedbackMetricNumber(record.saves),
    follows: parseFeedbackMetricNumber(record.follows),
    published_at: "",
    note: String(record.note || "").trim().slice(0, 160),
    score,
    weight: feedbackAgeWeight(record.period, record.customTime),
    sample_file: `samples/${String(record.legacyEntryId || record.id || digest).slice(0, 80)}.txt`,
  };
}

function legacyEntryToFeedbackRecord(entry = {}, account = {}, accountDir = "") {
  let script = String(entry.script || "").trim();
  if (!script && entry.sample_file && accountDir) {
    const samplePath = path.resolve(accountDir, String(entry.sample_file));
    try {
      if (samplePath.startsWith(path.resolve(accountDir)) && fs.statSync(samplePath).isFile()) {
        script = fs.readFileSync(samplePath, "utf8").trim();
      }
    } catch (_error) {
      script = "";
    }
  }
  if (entry.script_is_metric_summary) script = "";
  const record = normalizeFeedbackRecord({
    id: entry.id || entry.script_digest,
    legacyEntryId: entry.id || entry.script_digest,
    accountId: account.id,
    createdAt: entry.created_at,
    period: entry.data_age || "两天数据",
    customTime: entry.data_age_detail || "",
    source: entry.source || "数据反馈",
    platform: entry.platform || account.platform,
    fans: entry.follower_count ?? account.fans,
    plays: entry.views,
    completionRate: entry.completion_rate,
    avgWatchTime: entry.avg_watch_seconds,
    fiveSecRate: entry.five_second_completion_rate,
    twoSecRate: entry.two_second_completion_rate,
    likes: entry.likes,
    comments: entry.comments,
    shares: entry.shares,
    saves: entry.favorites,
    follows: entry.follows,
    note: entry.note || entry.metric_summary || "",
    script,
    score: Number(entry.score),
    verdict: feedbackVerdictFromScore(entry.score),
    performanceLevel: entry.performance_level,
    viewFollowerRatio: entry.view_follower_ratio,
    followerBucket: entry.follower_bucket,
    performanceThresholdsSource: entry.performance_thresholds_source,
  }, account);
  return record;
}

function buildFeedbackProfile(records = [], account = {}) {
  const normalizedRecords = records.map(record => normalizeFeedbackRecord(record, account)).filter(Boolean);
  const preliminaryEntries = normalizedRecords.map(record => feedbackRecordToLegacyEntry(record, account));
  const thresholds = buildPerformanceThresholds(
    preliminaryEntries.map(entry => entry.view_follower_ratio).filter(value => value != null),
    preliminaryEntries.map(entry => entry.follower_count).filter(value => value != null),
  );
  const entries = normalizedRecords.map(record => feedbackRecordToLegacyEntry(record, account, thresholds));
  if (!entries.length) {
    return {
      version: 1,
      profile_schema_version: 2,
      updated_at: nowIso().slice(0, 19),
      sample_count: 0,
      source_counts: {},
      avg_score: 0,
      avg_completion_rate: 0,
      avg_five_second_completion_rate: 0,
      avg_two_second_completion_rate: 0,
      avg_views: 0,
      avg_follower_count: parseFeedbackMetricNumber(account.fans) || 0,
      avg_view_follower_ratio: 0,
      performance_counts: {},
      performance_thresholds: normalizePerformanceThresholds({}, account.fans),
      avg_char_count: 0,
      avg_dialogue_ratio: 0,
      top_examples: [],
      anti_patterns: [],
    };
  }
  const sourceCounts = {};
  const performanceCounts = {};
  const values = {
    score: [],
    completion_rate: [],
    five_second_completion_rate: [],
    two_second_completion_rate: [],
    views: [],
    follower_count: [],
    view_follower_ratio: [],
    char_count: [],
    dialogue_ratio: [],
  };
  entries.forEach(entry => {
    sourceCounts[entry.source || "unknown"] = (sourceCounts[entry.source || "unknown"] || 0) + 1;
    if (entry.performance_level) performanceCounts[entry.performance_level] = (performanceCounts[entry.performance_level] || 0) + 1;
    Object.keys(values).forEach(key => {
      const value = Number(entry[key]);
      if (Number.isFinite(value)) values[key].push(value);
    });
  });
  const average = key => values[key].length ? values[key].reduce((sum, value) => sum + value, 0) / values[key].length : 0;
  const topEntries = [...entries].sort((left, right) => (Number(right.score) || 0) - (Number(left.score) || 0));
  const bottomEntries = [...entries].sort((left, right) => (Number(left.score) || 0) - (Number(right.score) || 0));
  const topLimit = Math.min(8, Math.max(1, Math.ceil(entries.length / 2)));
  const bottomLimit = Math.min(8, Math.floor(entries.length / 2));
  const topKeys = new Set();
  const topExamples = [];
  for (const entry of topEntries) {
    if (entry.script_is_metric_summary || !entry.script) continue;
    topExamples.push(String(entry.script).slice(0, 240));
    topKeys.add(entry.id || entry.script_digest);
    if (topExamples.length >= topLimit) break;
  }
  const antiPatterns = [];
  for (const entry of bottomEntries) {
    if (antiPatterns.length >= bottomLimit) break;
    if (topKeys.has(entry.id || entry.script_digest)) continue;
    if (entry.script_is_metric_summary || !entry.script) continue;
    antiPatterns.push(String(entry.script).slice(0, 220));
  }
  return {
    version: 1,
    profile_schema_version: 2,
    updated_at: nowIso().slice(0, 19),
    sample_count: entries.length,
    source_counts: sourceCounts,
    avg_score: Number(average("score").toFixed(3)),
    avg_completion_rate: Number(average("completion_rate").toFixed(2)),
    avg_five_second_completion_rate: Number(average("five_second_completion_rate").toFixed(2)),
    avg_two_second_completion_rate: Number(average("two_second_completion_rate").toFixed(2)),
    avg_views: Number(average("views").toFixed(1)),
    avg_follower_count: Number(average("follower_count").toFixed(1)),
    avg_view_follower_ratio: Number(average("view_follower_ratio").toFixed(4)),
    performance_counts: performanceCounts,
    performance_thresholds: thresholds,
    avg_char_count: Number(average("char_count").toFixed(1)),
    avg_dialogue_ratio: Number(average("dialogue_ratio").toFixed(3)),
    top_examples: topExamples,
    anti_patterns: antiPatterns,
  };
}

function buildFeedbackInstruction(profile = {}, account = {}) {
  const sampleCount = Number(profile.sample_count) || 0;
  if (sampleCount <= 0) return "";
  const sourceText = Object.entries(profile.source_counts || {}).map(([key, value]) => `${key}${value}条`).join("、") || "无";
  const performanceText = Object.entries(profile.performance_counts || {}).map(([key, value]) => `${key}${value}条`).join("、") || "暂无";
  const thresholds = normalizePerformanceThresholds(profile.performance_thresholds || {}, profile.avg_follower_count);
  const positiveText = (profile.top_examples || []).slice(0, 6).map(item => `- ${String(item).replace(/\s+/g, " ").slice(0, 120)}`).join("\n") || "- 暂无高分样本";
  const antiText = (profile.anti_patterns || []).slice(0, 6).map(item => `- ${String(item).replace(/\s+/g, " ").slice(0, 120)}`).join("\n") || "- 暂无低分样本";
  return [
    "[数据反馈库]",
    `当前调用账号：${account.name || "默认账号"}。这是该账号用户确认过的数据表现反馈，不是风格记忆。创作时要一起参考它，目标是提升这个账号下一次播放、完播和互动。`,
    `样本数：${sampleCount} 条。来源分布：${sourceText}。`,
    `平均反馈分：${profile.avg_score || 0}；平均完播率：${profile.avg_completion_rate || 0}%；平均5秒完播率：${profile.avg_five_second_completion_rate || 0}%；平均2秒完播率：${profile.avg_two_second_completion_rate || 0}%；平均播放量：${profile.avg_views || 0}；平均粉丝数：${profile.avg_follower_count || 0}；平均播放/粉丝倍数：${profile.avg_view_follower_ratio || 0}x；体量判断分布：${performanceText}；判断方式：${thresholds.source}；体量档位：${thresholds.bucket}；当前判断线：爆款≥${thresholds.viral_ratio}x，高表现≥${thresholds.strong_ratio}x，达标≥${thresholds.expected_ratio}x。`,
    "如果样本里有当前粉丝数，判断爆款和低数据必须按播放量除以粉丝数，不要只看绝对播放量；同样播放量在不同粉丝体量下含义不同。",
    `高分样本更像这样：\n${positiveText}`,
    `低分样本要避开：\n${antiText}`,
    "写作时优先学高分样本的节奏、开头、承接和增量嵌入方式；遇到低分样本里常见的问题，要主动避开同样的说法、结构和节奏。",
  ].join("\n");
}

function normalizeFeedbackState(feedback = {}) {
  const accounts = (Array.isArray(feedback.accounts) ? feedback.accounts : [])
    .map(normalizeFeedbackAccount)
    .filter(Boolean);
  const accountById = new Map(accounts.map(account => [account.id, account]));
  const records = (Array.isArray(feedback.records) ? feedback.records : [])
    .map(record => normalizeFeedbackRecord(record, accountById.get(record.accountId)))
    .filter(record => record && accountById.has(record.accountId));
  const selectedAccountId = accountById.has(feedback.selectedAccountId)
    ? String(feedback.selectedAccountId)
    : accounts[0]?.id || "";
  const profiles = {};
  accounts.forEach(account => {
    const accountRecords = records.filter(record => record.accountId === account.id);
    const profile = buildFeedbackProfile(accountRecords, account);
    profiles[account.id] = profile;
    const thresholds = profile.performance_thresholds || {};
    accountRecords.forEach(record => {
      const entry = feedbackRecordToLegacyEntry(record, account, thresholds);
      record.score = entry.score;
      record.verdict = feedbackVerdictFromScore(entry.score);
      record.performanceLevel = entry.performance_level;
      record.viewFollowerRatio = entry.view_follower_ratio;
      record.followerBucket = entry.follower_bucket;
      record.performanceThresholdsSource = entry.performance_thresholds_source;
      record.legacyEntryId = entry.id;
    });
  });
  const selectedAccount = accounts.find(account => account.id === selectedAccountId) || accounts[0] || {};
  const profile = profiles[selectedAccountId] || buildFeedbackProfile([], selectedAccount);
  return {
    selectedAccountId,
    accounts,
    records,
    profile,
    profiles,
    context: {
      instruction: buildFeedbackInstruction(profile, selectedAccount),
      account_name: selectedAccount.name || "",
      sample_count: profile.sample_count || 0,
      avg_score: profile.avg_score || 0,
      avg_completion_rate: profile.avg_completion_rate || 0,
      avg_five_second_completion_rate: profile.avg_five_second_completion_rate || 0,
      avg_two_second_completion_rate: profile.avg_two_second_completion_rate || 0,
      avg_views: profile.avg_views || 0,
      avg_follower_count: profile.avg_follower_count || 0,
      avg_view_follower_ratio: profile.avg_view_follower_ratio || 0,
      performance_counts: profile.performance_counts || {},
      performance_thresholds: profile.performance_thresholds || {},
      source_counts: profile.source_counts || {},
      top_examples: (profile.top_examples || []).slice(0, 6),
      anti_patterns: (profile.anti_patterns || []).slice(0, 6),
    },
    updatedAt: feedback.updatedAt || nowIso(),
  };
}

function mergeFeedbackStates(primary = {}, secondary = {}) {
  const accountMap = new Map();
  [...(secondary.accounts || []), ...(primary.accounts || [])].forEach(account => {
    const normalized = normalizeFeedbackAccount(account);
    if (!normalized) return;
    const existing = accountMap.get(normalized.id);
    accountMap.set(normalized.id, existing ? { ...existing, ...normalized } : normalized);
  });
  const accounts = Array.from(accountMap.values());
  const recordMap = new Map();
  const accountIds = new Set(accounts.map(account => account.id));
  [...(secondary.records || []), ...(primary.records || [])].forEach(record => {
    const normalized = normalizeFeedbackRecord(record, accountMap.get(record.accountId));
    if (!normalized || !accountIds.has(normalized.accountId)) return;
    recordMap.set(normalized.id, { ...(recordMap.get(normalized.id) || {}), ...normalized });
  });
  return normalizeFeedbackState({
    selectedAccountId: primary.selectedAccountId || secondary.selectedAccountId,
    accounts,
    records: Array.from(recordMap.values()),
  });
}

function readLegacyFeedbackState() {
  const accountMap = new Map();
  const records = [];
  for (const dir of dataFeedbackCandidateDirs()) {
    const accountsPath = path.join(dir, "accounts.json");
    const legacyIndexPath = path.join(dir, "data_feedback_index.json");
    const accountsData = readJsonFile(accountsPath, null);
    const rawAccounts = Array.isArray(accountsData?.accounts) ? accountsData.accounts : [];
    if (!rawAccounts.length && !fileExists(legacyIndexPath)) continue;
    const accounts = rawAccounts.length
      ? rawAccounts.map(normalizeFeedbackAccount)
      : [{ id: feedbackAccountSlug("默认账号"), name: "默认账号", platform: "抖音", fans: "", createdAt: nowIso() }];
    accounts.forEach(account => accountMap.set(account.id, account));
    for (const account of accounts) {
      const accountDir = path.join(dir, "accounts", account.id);
      const indexPath = path.join(accountDir, "data_feedback_index.json");
      const index = readJsonFile(indexPath, null) || (account.name === "默认账号" ? readJsonFile(legacyIndexPath, null) : null);
      const entries = Array.isArray(index?.entries) ? index.entries : [];
      entries.forEach(entry => {
        const record = legacyEntryToFeedbackRecord(entry, account, accountDir);
        if (record) records.push(record);
      });
    }
  }
  return normalizeFeedbackState({
    selectedAccountId: Array.from(accountMap.values())[0]?.id || "",
    accounts: Array.from(accountMap.values()),
    records,
  });
}

function writeLegacyFeedbackState(feedback = {}) {
  const dir = dataFeedbackRuntimeDir();
  const state = normalizeFeedbackState(feedback);
  writeJsonFile(path.join(dir, "accounts.json"), {
    version: 1,
    active_account: state.accounts.find(account => account.id === state.selectedAccountId)?.name || state.accounts[0]?.name || "默认账号",
    accounts: state.accounts,
  });
  state.accounts.forEach(account => {
    const accountDir = path.join(dir, "accounts", account.id);
    const records = state.records.filter(record => record.accountId === account.id);
    const profile = state.profiles[account.id] || buildFeedbackProfile(records, account);
    const entries = records
      .map(record => feedbackRecordToLegacyEntry(record, account, profile.performance_thresholds || {}))
      .sort((left, right) => String(right.created_at || "").localeCompare(String(left.created_at || "")))
      .slice(0, 300);
    writeJsonFile(path.join(accountDir, "data_feedback_index.json"), { version: 1, entries });
    writeJsonFile(path.join(accountDir, "data_feedback_profile.json"), profile);
    entries.forEach(entry => {
      if (!entry.script) return;
      const samplePath = path.join(accountDir, entry.sample_file);
      ensureDir(path.dirname(samplePath));
      fs.writeFileSync(samplePath, entry.script, "utf8");
    });
  });
  return state;
}

function readFeedbackState(accountId) {
  const id = normalizeAccountId(accountId);
  const store = readJsonFile(localStorePaths.feedback, { users: {} }) || { users: {} };
  const rawState = store.users?.[id]
    || (Array.isArray(store.accounts) || Array.isArray(store.records)
      ? { selectedAccountId: store.selectedAccountId || "", accounts: store.accounts || [], records: store.records || [] }
      : { selectedAccountId: "", accounts: [], records: [] });
  return mergeFeedbackStates(normalizeFeedbackState(rawState), readLegacyFeedbackState());
}

function writeFeedbackState(accountId, feedback = {}) {
  const id = normalizeAccountId(accountId);
  const store = readJsonFile(localStorePaths.feedback, { users: {} }) || { users: {} };
  const users = store.users || {};
  const state = normalizeFeedbackState(feedback);
  users[id] = state;
  writeJsonFile(localStorePaths.feedback, { ...store, users });
  writeLegacyFeedbackState(state);
  return state;
}

function compactText(value, max = 76) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  return text.length <= max ? text : `${text.slice(0, max - 1)}…`;
}

function feedbackRecordToLibraryItem(record = {}, feedbackAccounts = []) {
  const script = String(record.script || "").trim();
  if (!script) return null;
  const owner = feedbackAccounts.find(account => account.id === record.accountId) || {};
  const title = compactText(record.note, 34)
    || `${owner.name || owner.platform || "反馈文案"} · ${record.period || "数据反馈"}`;
  return normalizeLibraryItem({
    id: `feedback-script-${record.id}`,
    feedbackRecordId: record.id,
    accountId: record.accountId,
    title,
    type: "文案",
    source: "数据反馈",
    status: "可复用",
    updated: record.createdAt || new Date(),
    createdAt: record.createdAt || new Date().toISOString(),
    size: `${script.length.toLocaleString("zh-CN")} 字`,
    detail: `${owner.name || "反馈库"} 保存的已发布文案，反馈分 ${record.score || "待计算"}，后续生成会参考。`,
    tags: ["反馈库", record.verdict, owner.platform].filter(Boolean),
    content: script,
    learn: true,
  });
}

function syncFeedbackScriptsToLibrary(accountId, feedback = {}) {
  const records = Array.isArray(feedback.records) ? feedback.records : [];
  const accounts = Array.isArray(feedback.accounts) ? feedback.accounts : [];
  const scriptRecordIds = new Set(records.filter(record => String(record.script || "").trim()).map(record => record.id));
  const derivedItems = records
    .map(record => feedbackRecordToLibraryItem(record, accounts))
    .filter(Boolean);
  const keptItems = readLibraryItems(accountId).filter(item => {
    const itemId = String(item.id || "");
    const recordId = item.feedbackRecordId || (itemId.startsWith("feedback-script-") ? itemId.replace(/^feedback-script-/, "") : "");
    if (!recordId && !isFeedbackLearningSource(item.source)) return true;
    return recordId ? scriptRecordIds.has(recordId) : true;
  });
  return writeLibraryItems(accountId, mergeLibraryItems(keptItems, derivedItems));
}

let localSettings = { apiPlatform: "自定义兼容服务", apiBaseUrl: "", recognitionModel:"", apiKey:"" };
function publicAccountSettings(account = localSettings) {
  return {apiBaseUrl:account.apiBaseUrl, recognitionModel:account.recognitionModel, apiPlatform:"自定义兼容服务", apiKeySaved:Boolean(account.apiKey)};
}
function settingsFor(input={}) {
  const raw=String(input.apiBaseUrl ?? localSettings.apiBaseUrl).trim();
  if (!raw) throw new Error("请先填写模型服务的基础地址。");
  const target=new URL(raw);
  if (target.username || target.password || target.search || target.hash || !(target.protocol==="https:" || (target.protocol==="http:" && ["127.0.0.1","localhost","[::1]"].includes(target.hostname)))) throw new Error("请使用 HTTPS 或本机 HTTP 基础地址，不附加凭据和查询参数。");
  const apiBaseUrl=target.href.replace(/\/+$/,"");
  const apiKey=String(input.apiKey || (apiBaseUrl===localSettings.apiBaseUrl ? localSettings.apiKey : "")).trim();
  if(!apiKey || /[\r\n]/.test(apiKey)) throw new Error("请填写该服务的 API 令牌。");
  const recognitionModel=String(input.recognitionModel ?? localSettings.recognitionModel).trim();
  if(!recognitionModel) throw new Error("请填写模型标识。");
  return {apiPlatform:"自定义兼容服务",apiBaseUrl,apiKey,recognitionModel};
}

function nowIso() {
  return new Date().toISOString();
}

function readLocalJson(filePath, fallback) {
  const value = readJsonFile(filePath, fallback);
  return value == null ? fallback : value;
}

function defaultSourceLinks() {
  return [{ id: "source-vjvideo", name: "VJ 视频素材", url: "https://vj.vjvideo.cn/", createdAt: nowIso() }];
}

function defaultLibraryItems() {
  const updated = nowIso().slice(0, 16).replace("T", " ");
  return [
    {
      id: "learn-local-subtitle",
      title: "字幕提取结果示例",
      type: "字幕",
      source: "软件提取",
      status: "可复用",
      updated,
      size: "12 KB",
      detail: "本地字幕 OCR / ASR 任务完成后会沉淀到这里。",
      tags: ["字幕", "OCR", "本地"],
      learn: true,
    },
    {
      id: "learn-local-recognition",
      title: "视频识别文案示例",
      type: "文案",
      source: "软件提取",
      status: "可复用",
      updated,
      size: "8 KB",
      detail: "视频识别或洗稿任务完成后会写入学习库。",
      tags: ["识别", "文案"],
      learn: true,
    },
  ];
}

function readSourceLinks() {
  const links = readLocalJson(localStorePaths.sourceLinks, null);
  if (Array.isArray(links)) return links;
  const defaults = defaultSourceLinks();
  writeJsonFile(localStorePaths.sourceLinks, defaults);
  return defaults;
}

function readSeedLibraryItems() {
  const items = readLocalJson(localStorePaths.library, null);
  if (Array.isArray(items)) return items;
  const defaults = defaultLibraryItems();
  writeJsonFile(localStorePaths.library, defaults);
  return defaults;
}

function readFeedbackStore() {
  return readLocalJson(localStorePaths.feedback, { accounts: [], records: [] });
}

function readAppSettings() {
  return readLocalJson(localStorePaths.appSettings, { bucketProxy: {}, subtitleSettings: {}, updateConfig: {}, savedAt: "" });
}

function readTasks() {
  const tasks = readLocalJson(localStorePaths.tasks, []);
  return Array.isArray(tasks) ? tasks : [];
}

function writeTasks(tasks) {
  writeJsonFile(localStorePaths.tasks, Array.isArray(tasks) ? tasks.slice(0, 200) : []);
}

function sanitizeText(value, limit = 160) {
  return String(value || "").trim().replace(/[\r\n\t]+/g, " ").slice(0, limit);
}

function countChineseCopyChars(text) {
  return String(text || "").replace(/\s+/g, "").length;
}

function selectedTaskLines(text) {
  return String(text || "")
    .split(/\r?\n/)
    .map(line => line.trim())
    .filter(Boolean);
}

function selectedTaskPrimaryRole(text) {
  const roles = [];
  for (const line of selectedTaskLines(text)) {
    const match = line.match(/^\[([^\]\r\n]{1,12})\]\s*\S+/);
    if (match && !["旁白", "解说"].includes(match[1]) && !roles.includes(match[1])) roles.push(match[1]);
  }
  if (roles.length) return roles[0];
  const compact = String(text || "");
  if (compact.includes("少帅")) return "少帅";
  if (compact.includes("张学良")) return "张学良";
  return "主角";
}

function selectedTaskSceneHint(text) {
  const line = selectedTaskLines(text)
    .map(item => item.replace(/^\[[^\]\r\n]{1,24}\]\s*/, "").trim())
    .find(item => item && !/^(电影名|片名|署名|标题|原稿|文案)\s*[:：]/.test(item));
  const clean = String(line || "眼前这场局面还没稳住")
    .split(/[。！？!?；;\n]/)[0]
    .replace(/\s+/g, "")
    .slice(0, 24)
    .replace(/[，,：:；;、]+$/g, "");
  return clean || "眼前这场局面还没稳住";
}

function selectedOpeningLengthContract(payload = {}, sourceText = "") {
  const plan = payload.wordPlan && typeof payload.wordPlan === "object" ? payload.wordPlan : {};
  const basis = Number(plan.target || plan.max || plan.sourceWords || countChineseCopyChars(sourceText)) || 0;
  if (basis > 0 && basis <= 700) return { minChars: 55, targetChars: 70, maxChars: 90 };
  if (basis > 0 && basis <= 1500) return { minChars: 75, targetChars: 95, maxChars: 120 };
  if (basis > 0 && basis <= 3000) return { minChars: 100, targetChars: 125, maxChars: 150 };
  return { minChars: 130, targetChars: 155, maxChars: 180 };
}

function buildSelectedContractOpening(payload = {}) {
  const sourceText = String(payload.text || payload.before || "");
  const movie = sanitizeText(payload.movieTitle || payload.title || "这部作品", 18).replace(/^《|》$/g, "") || "这部作品";
  const presenter = sanitizeText(payload.signature || payload.presenterName || "述影", 16) || "述影";
  const role = sanitizeText(selectedTaskPrimaryRole(sourceText), 8) || "主角";
  const scene = selectedTaskSceneHint(sourceText);
  const variants = [
    [
      `${scene}，真正值得追下去的，是${role}接下来会怎么回应。`,
      `眼前的动作只改变了一小步，可人物关系已经承受了新的压力。`,
      `我是${presenter}，这次从《${movie}》的这个现场讲起。`,
    ],
    [
      `${scene}之后，${role}已经没有轻松退回去的余地。`,
      `这一步会带来什么后果，要等局势继续往前推才会看清。`,
      `我是${presenter}，我们从《${movie}》的开场把这条因果线讲明白。`,
    ],
    [
      `${scene}，现场最反常的不是动作本身，而是${role}必须立刻作出选择。`,
      `观众现在掌握的事实还不够，但新的麻烦已经出现。`,
      `我是${presenter}，这次就沿着《${movie}》的真实时间线继续看下去。`,
    ],
  ];
  const variantIndex = Array.from(`${scene}${role}`).reduce((sum, char) => sum + char.charCodeAt(0), 0) % variants.length;
  return variants[variantIndex].join("\n");
}

function buildSelectedLocalResult(payload = {}) {
  const sourceText = String(payload.text || payload.before || "").trim();
  const supplementOpening = payload.supplementOpening !== false && payload.supplement_opening !== false;
  const supplementEnding = !!(payload.supplementEnding || payload.supplement_ending);
  const tvEnding = !!(payload.tvEnding || payload.tv_ending);
  const body = selectedTaskLines(sourceText).join("\n");
  const parts = [];
  if (supplementOpening) {
    parts.push(buildSelectedContractOpening(payload), `故事先从${selectedTaskSceneHint(sourceText)}说起。`);
  }
  if (body) parts.push(body);
  if (supplementEnding) {
    parts.push("故事到这里就结束了，但真正压人的不是答案浮出水面，而是每个人都为自己的选择付出了代价。");
  } else if (tvEnding) {
    parts.push("这一集先停在这里，表面看局面暂时稳住了，可下一步要面对的压力，才刚刚露头。");
  }
  const text = parts.join("\n").trim();
  return {
    text,
    productText: text,
    sourceText,
    wordCount: countChineseCopyChars(text),
    bodyWordCount: countChineseCopyChars(body),
    supplementOpening,
    supplementEnding,
    tvEnding,
    openingContract: supplementOpening
      ? {
          ...selectedOpeningLengthContract(payload, sourceText),
          requiredCapabilities: ["首场戏事实", "具体压力", "观看动力", "自然署名与片名承接"],
          fixedPhraseTemplate: false,
        }
      : null,
  };
}

function normalizeSourceUrl(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  try {
    return new URL(raw.includes("://") ? raw : `https://${raw}`).toString();
  } catch (_error) {
    return "";
  }
}

function fileExists(filePath) {
  try {
    return Boolean(filePath) && fs.statSync(filePath).isFile();
  } catch (_error) {
    return false;
  }
}

function dirExists(dirPath) {
  try {
    return Boolean(dirPath) && fs.statSync(dirPath).isDirectory();
  } catch (_error) {
    return false;
  }
}

function firstExisting(candidates, wantDir = false) {
  for (const candidate of candidates.filter(Boolean)) {
    const resolved = path.resolve(String(candidate));
    if (wantDir ? dirExists(resolved) : fileExists(resolved)) return resolved;
  }
  return "";
}

function whereCommand(name) {
  const result = spawnSync("where.exe", [name], { encoding: "utf8", windowsHide: true, timeout: 1800 });
  if (result.status !== 0) return "";
  return String(result.stdout || "").split(/\r?\n/).map(line => line.trim()).find(fileExists) || "";
}

function legacyRoots() { return [root]; }

function underLegacy(...parts) {
  return legacyRoots().map(base => path.join(base, ...parts));
}

function findFfmpeg() {
  return firstExisting([
    process.env.SHUYING_FFMPEG_PATH,
    process.env.FFMPEG_PATH,
    ...underLegacy("runtime_local", "resources", "extra_resources", "ffmpeg", "bin", "ffmpeg.exe"),
    ...underLegacy("runtime_local", "resources", "extra_resources", "ffmpeg", "ffmpeg.exe"),
    ...underLegacy("extra_resources", "ffmpeg", "bin", "ffmpeg.exe"),
    ...underLegacy("extra_resources", "ffmpeg", "ffmpeg.exe"),
    ...underLegacy("vendor", "ffmpeg", "bin", "ffmpeg.exe"),
    whereCommand("ffmpeg"),
  ]);
}

function findDownloader(name) {
  const executable = name === "lux" ? "lux.exe" : "N_m3u8DL-RE.exe";
  const runtimeDir = name === "lux" ? "lux" : "N_m3u8DL-RE";
  return firstExisting([
    process.env[name === "lux" ? "SHUYING_LUX_PATH" : "SHUYING_M3U8DL_PATH"],
    ...underLegacy("runtime_local", "resources", "extra_resources", "downloaders", executable),
    ...underLegacy("runtime_local", "resources", "extra_resources", "downloaders", runtimeDir, executable),
    ...underLegacy("extra_resources", "downloaders", executable),
    ...underLegacy("extra_resources", "downloaders", name, executable),
    ...underLegacy("vendor", "downloaders", executable),
    whereCommand(executable),
  ]);
}

function findPython() {
  return firstExisting([process.env.SHUYING_PYTHON,path.join(root,".venv","Scripts","python.exe"),path.join(root,".venv","bin","python"),whereCommand("python"),whereCommand("python3")]);
}

function findSubocrDir() {
  return firstExisting([
    process.env.SHUYING_SUBOCR_DIR,
    ...underLegacy("runtime_local", "resources", "extra_resources", "subocr"),
    ...underLegacy("runtime_local", "resources", "extra_resources", "SubtitleOCR"),
    ...underLegacy("extra_resources", "subocr"),
    ...underLegacy("extra_resources", "SubtitleOCR"),
    ...underLegacy("extra_resources", "subtitleocr"),
    ...underLegacy("vendor", "subocr"),
    ...underLegacy("vendor", "SubtitleOCR"),
  ], true);
}

function findRunnerWithVendor(filename) {
  for (const base of legacyRoots()) {
    const runner = path.join(base, filename);
    const vendorDir = path.join(base, "runtime_local", "deps", "vendor");
    if (fileExists(runner) && dirExists(vendorDir)) return runner;
  }
  return firstExisting([path.join(root, filename), ...underLegacy(filename)]);
}

function findFastAsrModel() {
  return firstExisting([
    process.env.SHUYING_FAST_ASR_MODEL,
    ...underLegacy("runtime_local", "deps", "vendor", "faster_whisper_models", "large-v3-turbo"),
    ...underLegacy("vendor", "faster_whisper_models", "large-v3-turbo"),
    ...underLegacy("runtime_local", "deps", "vendor", "whisper", "ggml-large-v3-turbo-q5_0.bin"),
  ], true) || firstExisting([
    process.env.SHUYING_WHISPER_MODEL,
    ...underLegacy("runtime_local", "deps", "vendor", "whisper", "ggml-large-v3-turbo-q5_0.bin"),
  ]);
}

function runtimeStatus() {
  const ffmpeg = findFfmpeg();
  const lux = findDownloader("lux");
  const m3u8 = findDownloader("n_m3u8dl_re");
  const python = findPython();
  const subocrRunner = firstExisting([path.join(root, "subocr_runner.py"), ...underLegacy("subocr_runner.py")]);
  const subocrDir = findSubocrDir();
  const fastAsrRunner = findRunnerWithVendor("faster_whisper_runner.py");
  const fastAsrModel = findFastAsrModel();
  return {
    root,
    legacyRoots: legacyRoots().filter(dirExists),
    ffmpeg: {
      ready: Boolean(ffmpeg),
      path: ffmpeg,
      message: ffmpeg ? "FFmpeg 可用，转码会直接调用本地执行器。" : "未找到 FFmpeg，视频转码会进入阻塞状态。",
    },
    downloaders: {
      ready: Boolean(lux || m3u8),
      lux,
      n_m3u8dl_re: m3u8,
      message: lux || m3u8 ? "已找到下载引擎。" : "未找到 lux / N_m3u8DL-RE，视频提取任务会提示缺运行时。",
    },
    subtitleOcr: {
      ready: Boolean(python && fileExists(subocrRunner) && subocrDir),
      python,
      runner: fileExists(subocrRunner) ? subocrRunner : "",
      subocrDir,
      message: python && fileExists(subocrRunner) && subocrDir
        ? "SubtitleOCR runner 可调用。"
        : "字幕 OCR 需要 Python、subocr_runner.py 和 SubtitleOCR 运行目录。",
    },
    subtitleAsr: {
      ready: Boolean(python && fileExists(fastAsrRunner) && fastAsrModel),
      python,
      runner: fileExists(fastAsrRunner) ? fastAsrRunner : "",
      model: fastAsrModel,
      message: python && fileExists(fastAsrRunner) && fastAsrModel
        ? "faster-whisper ASR runner 可调用。"
        : "语音 ASR 需要 Python、faster_whisper_runner.py 和本地 faster-whisper 模型。",
    },
    voiceClone: {
      ready: fileExists(path.join(root, "shuying_app", "services", "ttsService.js")),
      message: fileExists(path.join(root, "shuying_app", "services", "ttsService.js"))
        ? "声音克隆已接入 /api/tts，仅使用本机 IndexTTS 1.5 常驻后台。"
        : "声音克隆服务入口缺失；数据反馈、学习库和识别接口可继续使用。",
    },
  };
}

function addLibraryItem(rawItem, accountId = rawItem?.accountId || "") {
  const item = {
    id: rawItem.id || `learn-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
    title: sanitizeText(rawItem.title, 80) || "未命名资料",
    type: sanitizeText(rawItem.type, 20) || "文案",
    source: sanitizeText(rawItem.source, 20) || "用户上传",
    status: sanitizeText(rawItem.status, 20) || "需确认",
    updated: nowIso().slice(0, 16).replace("T", " "),
    size: sanitizeText(rawItem.size, 20) || "本地",
    detail: sanitizeText(rawItem.detail, 220) || "本地导入资料。",
    tags: Array.isArray(rawItem.tags)
      ? rawItem.tags.map(tag => sanitizeText(tag, 18)).filter(Boolean).slice(0, 6)
      : String(rawItem.tags || "").split(/[,，\s]+/).map(tag => sanitizeText(tag, 18)).filter(Boolean).slice(0, 6),
    path: sanitizeText(rawItem.path, 500),
    learn: rawItem.learn !== false,
  };
  if (accountId) {
    const items = readLibraryItems(accountId);
    writeLibraryItems(accountId, mergeLibraryItems([item], items));
    return item;
  }
  const items = readSeedLibraryItems();
  writeJsonFile(localStorePaths.library, [item, ...items.filter(existing => existing.id !== item.id)]);
  return item;
}

function updateTask(taskId, patch) {
  const tasks = readTasks();
  const index = tasks.findIndex(task => task.id === taskId);
  if (index < 0) return null;
  tasks[index] = { ...tasks[index], ...patch, updatedAt: nowIso() };
  writeTasks(tasks);
  return tasks[index];
}

function appendTaskLog(taskId, message, level = "INFO") {
  const task = readTasks().find(item => item.id === taskId);
  if (!task) return null;
  const logs = Array.isArray(task.logs) ? task.logs : [];
  logs.push({
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    level,
    message: String(message || "").slice(0, 1200),
  });
  return updateTask(taskId, { logs: logs.slice(-240) });
}

function scrubTaskPayload(type, payload = {}) {
  const safe = payload && typeof payload === "object" ? { ...payload } : {};
  if (safe.apiSettings && typeof safe.apiSettings === "object") {
    safe.apiSettings = { ...safe.apiSettings };
    delete safe.apiSettings.apiKey;
  }
  if (type === "proof") {
    delete safe.apiKey;
    delete safe.token;
    delete safe.secret;
  }
  return safe;
}

function resolveLocalInputPath(value = "") {
  const text = String(value || "").trim().replace(/^["']|["']$/g, "");
  return text ? path.resolve(text) : "";
}

function proofAccountSettings(payload = {}) {
  const accountId="local";
  const account=localSettings;
  return {
    accountId,
    apiPlatform: String(account.apiPlatform || "自定义兼容服务").slice(0, 32),
    apiBaseUrl: String(account.apiBaseUrl || "").trim().slice(0, 180),
    model: String(payload.model || account.recognitionModel || "").slice(0, 80),
    apiKey: String(account.apiKey || "").trim().slice(0, 512),
  };
}

function createLocalTask(type, payload = {}) {
  const safePayload = scrubTaskPayload(type, payload);
  const labels = {
    transcode: "视频转码",
    "video-download": "视频提取",
    "subtitle-ocr": "字幕提取",
    "voice-clone": "声音克隆",
    recognition: "视频识别文案",
    rewrite: "爆款洗稿",
    selected: "精选作品",
    proof: "字幕校对",
  };
  const titleHint = sanitizeText(safePayload.title || safePayload.videoPath || safePayload.txtPath || safePayload.path || safePayload.url, 48);
  const task = {
    id: `task-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
    type: sanitizeText(type, 40) || "generic",
    title: titleHint ? `${labels[type] || "述影任务"}：${titleHint}` : (labels[type] || "述影任务"),
    status: "queued",
    progress: 0,
    message: "任务已加入本地队列。",
    payload: safePayload,
    logs: [],
    result: null,
    createdAt: nowIso(),
    updatedAt: nowIso(),
  };
  writeTasks([task, ...readTasks()]);
  setTimeout(() => runLocalTask(task.id), 20);
  return task;
}

function uniqueOutputPath(outputDir, inputPath) {
  const parsed = path.parse(inputPath || `shuying_${Date.now()}.mp4`);
  const dir = outputDir && dirExists(outputDir) ? outputDir : (parsed.dir || path.join(root, "outputs"));
  ensureDir(dir);
  const base = safeUploadName(parsed.name || "video").replace(/\.[^.]+$/, "");
  let candidate = path.join(dir, `${base}_述影转码.mp4`);
  let index = 1;
  while (fileExists(candidate)) {
    candidate = path.join(dir, `${base}_述影转码_${index}.mp4`);
    index += 1;
  }
  return candidate;
}

function runCommand(command, args, options = {}) {
  return new Promise(resolve => {
    const child = spawn(command, args, {
      cwd: options.cwd || root,
      env: { ...process.env, PYTHONIOENCODING: "utf-8" },
      windowsHide: true,
    });
    let stdout = "";
    let stderr = "";
    const timeout = options.timeoutMs ? setTimeout(() => child.kill("SIGTERM"), options.timeoutMs) : null;
    child.stdout.on("data", chunk => {
      stdout = (stdout + chunk.toString("utf8")).slice(-20000);
    });
    child.stderr.on("data", chunk => {
      stderr = (stderr + chunk.toString("utf8")).slice(-20000);
    });
    child.on("error", error => {
      if (timeout) clearTimeout(timeout);
      resolve({ code: 1, stdout, stderr: error.message });
    });
    child.on("close", code => {
      if (timeout) clearTimeout(timeout);
      resolve({ code, stdout, stderr });
    });
  });
}

async function runTranscodeTask(task, runtime) {
  const inputPath = path.resolve(String(task.payload?.path || task.payload?.inputPath || ""));
  if (!task.payload?.path && !task.payload?.inputPath) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "请填写本地视频绝对路径，浏览器临时文件不能直接交给 FFmpeg。" });
    return;
  }
  if (!fileExists(inputPath)) {
    updateTask(task.id, { status: "blocked", progress: 0, message: `本地视频不存在：${inputPath}` });
    return;
  }
  if (!runtime.ffmpeg.ready) {
    updateTask(task.id, { status: "blocked", progress: 0, message: runtime.ffmpeg.message });
    return;
  }
  const outputPath = uniqueOutputPath(task.payload?.outputDir ? path.resolve(String(task.payload.outputDir)) : "", inputPath);
  const common = ["-hide_banner", "-y", "-i", inputPath, "-map", "0:v:0?", "-map", "0:a?", "-sn", "-dn"];
  updateTask(task.id, { status: "running", progress: 22, message: "正在执行 FFmpeg 快速封装。" });
  let result = await runCommand(runtime.ffmpeg.path, [...common, "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart", outputPath], { timeoutMs: 6 * 60 * 60 * 1000 });
  if (result.code !== 0) {
    updateTask(task.id, { progress: 52, message: "快速封装失败，正在切换 H.264 重新编码。" });
    result = await runCommand(runtime.ffmpeg.path, [...common, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", outputPath], { timeoutMs: 12 * 60 * 60 * 1000 });
  }
  if (result.code !== 0) {
    updateTask(task.id, { status: "failed", progress: 100, message: (result.stderr || result.stdout || "FFmpeg 执行失败。").slice(-1000), result: { outputPath } });
    return;
  }
  const libraryItem = addLibraryItem({
    title: path.basename(outputPath),
    type: "成片",
    source: "软件提取",
    status: "可复用",
    path: outputPath,
    detail: `由 ${path.basename(inputPath)} 转码生成。`,
    tags: ["转码", "MP4", "FFmpeg"],
    learn: true,
  }, task.payload?.accountId);
  updateTask(task.id, { status: "done", progress: 100, message: "转码完成，已写入学习库。", result: { outputPath, libraryItem } });
}

function parseSubtitleStamp(value) {
  const text = String(value || "").trim().replace(",", ".");
  const parts = text.split(":").map(part => Number.parseFloat(part));
  if (parts.some(part => !Number.isFinite(part))) return 0;
  if (parts.length === 3) return Math.max(0, parts[0] * 3600 + parts[1] * 60 + parts[2]);
  if (parts.length === 2) return Math.max(0, parts[0] * 60 + parts[1]);
  return Math.max(0, parts[0] || 0);
}

function normalizeSubtitleRows(rows, fallbackSource) {
  const normalized = [];
  const seen = new Set();
  for (const row of Array.isArray(rows) ? rows : []) {
    if (!row || typeof row !== "object") continue;
    const text = String(row.text || row.caption || "").replace(/\s+/g, " ").trim();
    if (!text) continue;
    const start = Math.max(0, Number(row.start) || 0);
    const rawEnd = Number(row.end);
    const end = Number.isFinite(rawEnd) && rawEnd > start
      ? rawEnd
      : start + Math.max(0.8, Math.min(4.2, text.length / 5.5));
    const source = sanitizeText(row.source || fallbackSource || "识别文本", 24);
    const key = `${start.toFixed(2)}|${text}`;
    if (seen.has(key)) continue;
    seen.add(key);
    normalized.push({ start, end, text, source });
  }
  return normalized.sort((left, right) => left.start - right.start || left.end - right.end);
}

function parseBracketSubtitleRows(text, source) {
  const rows = [];
  String(text || "").split(/\r?\n/).forEach(line => {
    const match = /^\s*\[([^\]-]+?)\s*-\s*([^\]]+?)\]\s*(.+?)\s*$/.exec(line);
    if (!match) return;
    rows.push({
      start: parseSubtitleStamp(match[1]),
      end: parseSubtitleStamp(match[2]),
      text: match[3],
      source,
    });
  });
  return normalizeSubtitleRows(rows, source);
}

function parseSubocrOutput(stdout) {
  const rows = [];
  let doneText = "";
  String(stdout || "").split(/\r?\n/).forEach(line => {
    const trimmed = line.trim();
    if (!trimmed.startsWith("{")) return;
    try {
      const event = JSON.parse(trimmed);
      if (event.event === "subtitle" && event.subtitle) {
        const start = Math.max(0, Number(event.subtitle.start_us || 0) / 1000000);
        const end = Math.max(start, Number(event.subtitle.end_us || 0) / 1000000);
        (event.subtitle.texts || []).forEach(text => {
          rows.push({ start, end, text, source: "OCR 字幕" });
        });
      }
      if (event.event === "done" && event.text) doneText = event.text;
    } catch (_error) {
      // Ignore non-JSON progress lines from native runners.
    }
  });
  return normalizeSubtitleRows(rows.length ? rows : parseBracketSubtitleRows(doneText, "OCR 字幕"), "OCR 字幕");
}

function parseSrtRows(filePath, source) {
  if (!fileExists(filePath)) return [];
  const blocks = fs.readFileSync(filePath, "utf8").split(/\r?\n\r?\n/);
  const rows = [];
  blocks.forEach(block => {
    const lines = block.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
    const timeLine = lines.find(line => line.includes("-->"));
    if (!timeLine) return;
    const [startText, endText] = timeLine.split("-->").map(part => part.trim());
    const timeIndex = lines.indexOf(timeLine);
    const text = lines.slice(timeIndex + 1).join(" ").trim();
    if (!text) return;
    rows.push({
      start: parseSubtitleStamp(startText),
      end: parseSubtitleStamp(endText),
      text,
      source,
    });
  });
  return normalizeSubtitleRows(rows, source);
}

function formatSrtStamp(seconds) {
  const totalMs = Math.max(0, Math.round((Number(seconds) || 0) * 1000));
  const ms = totalMs % 1000;
  const totalSeconds = Math.floor(totalMs / 1000);
  const sec = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const min = totalMinutes % 60;
  const hour = Math.floor(totalMinutes / 60);
  return `${String(hour).padStart(2, "0")}:${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")},${String(ms).padStart(3, "0")}`;
}

function writeSubtitleResultFiles(task, inputPath, rows, ocrRows, asrRows) {
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const outputDir = path.join(root, "outputs", "subtitles", stamp);
  ensureDir(outputDir);
  const baseName = safeUploadName(path.parse(inputPath).name || "subtitle");
  const jsonPath = path.join(outputDir, `${baseName}.json`);
  const txtPath = path.join(outputDir, `${baseName}.txt`);
  const srtPath = path.join(outputDir, `${baseName}.srt`);
  writeJsonFile(jsonPath, {
    taskId: task.id,
    inputPath,
    source: asrRows.length ? "ASR+OCR" : "OCR",
    rows,
    ocrRows,
    asrRows,
    createdAt: nowIso(),
  });
  fs.writeFileSync(txtPath, rows.map(row => row.text).join("\n"), "utf8");
  fs.writeFileSync(srtPath, rows.map((row, index) => (
    `${index + 1}\n${formatSrtStamp(row.start)} --> ${formatSrtStamp(row.end)}\n${row.text}`
  )).join("\n\n"), "utf8");
  return { outputDir, jsonPath, txtPath, srtPath };
}

async function runSubtitleOcrTask(task, runtime) {
  const inputPath = path.resolve(String(task.payload?.path || task.payload?.inputPath || ""));
  if (!task.payload?.path && !task.payload?.inputPath) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "请填写本地视频绝对路径后再运行 OCR / ASR。" });
    return;
  }
  if (!fileExists(inputPath)) {
    updateTask(task.id, { status: "blocked", progress: 0, message: `本地视频不存在：${inputPath}` });
    return;
  }
  if (!runtime.subtitleOcr.ready && !runtime.subtitleAsr.ready) {
    updateTask(task.id, { status: "blocked", progress: 0, message: `${runtime.subtitleOcr.message} ${runtime.subtitleAsr.message}` });
    return;
  }

  const messages = [];
  let ocrRows = [];
  let asrRows = [];

  if (runtime.subtitleOcr.ready) {
    updateTask(task.id, { status: "running", progress: 18, message: "正在执行硬字幕 OCR。" });
    const ocrResult = await runCommand(runtime.subtitleOcr.python || pythonCommand(), [
      runtime.subtitleOcr.runner,
      "--video", inputPath,
      "--subocr-dir", runtime.subtitleOcr.subocrDir,
      "--mode", task.payload?.mode === "anchors" ? "anchors" : "pipeline",
      "--fps", String(Math.max(1, Number(task.payload?.fps) || 12)),
      "--min-subtitle-ms", String(Math.max(100, Number(task.payload?.minDuration) || 250)),
      "--target-language", "zh",
    ], { timeoutMs: 6 * 60 * 60 * 1000 });
    if (ocrResult.code === 0) {
      ocrRows = parseSubocrOutput(ocrResult.stdout);
      messages.push(`OCR 返回 ${ocrRows.length} 行`);
    } else {
      messages.push(`OCR 失败：${(ocrResult.stderr || ocrResult.stdout || "未知错误").slice(-280)}`);
    }
  } else {
    messages.push(runtime.subtitleOcr.message);
  }

  if (runtime.subtitleAsr.ready) {
    updateTask(task.id, { status: "running", progress: 62, message: "正在执行语音 ASR。" });
    const asrBase = path.join(root, "outputs", "subtitles", `asr-${Date.now()}`, "audio");
    const asrResult = await runCommand(runtime.subtitleAsr.python || runtime.subtitleOcr.python || pythonCommand(), [
      runtime.subtitleAsr.runner,
      "-m", runtime.subtitleAsr.model,
      "-f", inputPath,
      "-l", "zh",
      "-of", asrBase,
      "-otxt",
      "-osrt",
      "--allow-cpu-fallback",
    ], { timeoutMs: 12 * 60 * 60 * 1000 });
    if (asrResult.code === 0) {
      asrRows = parseSrtRows(`${asrBase}.srt`, "ASR 语音");
      messages.push(`ASR 返回 ${asrRows.length} 行`);
    } else {
      messages.push(`ASR 失败：${(asrResult.stderr || asrResult.stdout || "未知错误").slice(-280)}`);
    }
  } else {
    messages.push(runtime.subtitleAsr.message);
  }

  const rows = normalizeSubtitleRows(asrRows.length ? asrRows : ocrRows, asrRows.length ? "ASR 语音" : "OCR 字幕");
  if (!rows.length) {
    updateTask(task.id, {
      status: "failed",
      progress: 100,
      message: messages.join("；") || "OCR / ASR 未返回可用字幕文本。",
      result: { rows: [], ocrRows, asrRows, messages },
    });
    return;
  }

  const output = writeSubtitleResultFiles(task, inputPath, rows, ocrRows, asrRows);
  const libraryItem = addLibraryItem({
    title: `${path.basename(inputPath)} 字幕提取`,
    type: "字幕",
    source: "软件提取",
    status: "可复用",
    size: `${rows.length} 行`,
    detail: `来自本地 ${asrRows.length ? "ASR + OCR" : "OCR"} 字幕任务。`,
    tags: asrRows.length ? ["字幕", "ASR", "OCR"] : ["字幕", "OCR"],
    path: output.txtPath,
    learn: true,
  }, task.payload?.accountId);
  updateTask(task.id, {
    status: "done",
    progress: 100,
    message: `字幕提取完成：${messages.join("；")}。`,
    result: {
      source: asrRows.length ? "ASR+OCR" : "OCR",
      rows,
      ocrRows,
      asrRows,
      output,
      libraryItem,
      messages,
    },
  });
}

function resolveProofOutputDir(payload = {}) {
  const outputDir = resolveLocalInputPath(payload.outputDir || "");
  return outputDir || path.join(root, "outputs", "proof");
}

function parseProofRunnerLine(line = "") {
  const text = String(line || "").trim();
  if (!text) return { event: "log", message: "" };
  try {
    return JSON.parse(text);
  } catch (_error) {
    return { event: "log", message: text };
  }
}

function handleProofRunnerEvent(taskId, payload = {}) {
  const event = payload.event;
  if (event === "progress") {
    const progress = Math.max(0, Math.min(100, Number(payload.progress) || 0));
    const message = sanitizeText(payload.message || "字幕校对处理中", 220);
    updateTask(taskId, { status: "running", progress, message });
    return;
  }
  if (event === "log" || event === "status") {
    const message = sanitizeText(payload.message || "", 500);
    if (message) appendTaskLog(taskId, message, "INFO");
    return;
  }
  if (event === "result") {
    const outputPath = String(payload.output_path || payload.outputPath || "").trim();
    const productText = String(payload.product_text || payload.productText || "").trim();
    const previewRows = Array.isArray(payload.preview_rows || payload.previewRows)
      ? (payload.preview_rows || payload.previewRows).slice(0, 300)
      : [];
    const stats = payload.stats && typeof payload.stats === "object" ? payload.stats : {};
    updateTask(taskId, {
      result: {
        outputPath,
        productText,
        previewRows,
        stats,
        model: sanitizeText(payload.model || "", 80),
      },
    });
    appendTaskLog(taskId, outputPath ? `成品已写出：${outputPath}` : "成品已生成", "INFO");
    return;
  }
  if (event === "error") {
    const message = sanitizeText(payload.message || "字幕校对失败", 1000);
    updateTask(taskId, { status: "failed", progress: 100, message });
    appendTaskLog(taskId, message, "ERROR");
  }
}

async function runProofTask(task, runtime) {
  const payload = task.payload || {};
  const videoPath = resolveLocalInputPath(payload.videoPath || payload.path || payload.video || "");
  const txtPath = resolveLocalInputPath(payload.txtPath || payload.subtitlePath || payload.txt || "");
  const runnerPath = path.join(root, "dialogue_proof_runner.py");
  const settings = proofAccountSettings(payload);

  if (!videoPath) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "请先填写原视频本地绝对路径。" });
    return;
  }
  if (!txtPath) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "请先填写 TXT 字幕本地绝对路径。" });
    return;
  }
  if (!fileExists(videoPath)) {
    updateTask(task.id, { status: "blocked", progress: 0, message: `原视频不存在：${videoPath}` });
    return;
  }
  if (!fileExists(txtPath)) {
    updateTask(task.id, { status: "blocked", progress: 0, message: `TXT 字幕不存在：${txtPath}` });
    return;
  }
  if (!fileExists(runnerPath)) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "缺少 dialogue_proof_runner.py，无法启动字幕校对。" });
    return;
  }
  if (!runtime.subtitleOcr.ready) {
    updateTask(task.id, { status: "blocked", progress: 0, message: runtime.subtitleOcr.message });
    return;
  }
  if (!settings.apiKey) {
    updateTask(task.id, { status: "blocked", progress: 0, message: "请先在全局设置里保存 AI API 令牌，再运行字幕校对。" });
    return;
  }

  const outputDir = resolveProofOutputDir(payload);
  ensureDir(outputDir);
  updateTask(task.id, {
    status: "running",
    progress: 2,
    message: "字幕校对已启动，正在读取 TXT 和原视频字幕。",
    payload: {
      ...payload,
      videoPath,
      txtPath,
      outputDir,
      model: settings.model,
      accountId: settings.accountId,
    },
  });
  appendTaskLog(task.id, `原视频：${videoPath}`, "INFO");
  appendTaskLog(task.id, `TXT 字幕：${txtPath}`, "INFO");

  await new Promise(resolve => {
    let finishedByRunner = false;
    let buffer = "";
    const args = [
      runnerPath,
      "--root",
      root,
      "--video",
      videoPath,
      "--txt",
      txtPath,
      "--output-dir",
      outputDir,
      "--subocr-runner",
      runtime.subtitleOcr.runner,
      "--subocr-dir",
      runtime.subtitleOcr.subocrDir,
      "--model",
      settings.model || "",
      "--api-base-url",
      settings.apiBaseUrl || "",
      "--fps",
      String(Math.max(1, Math.min(Number(payload.fps) || 12, 30))),
      "--min-subtitle-ms",
      String(Math.max(100, Math.min(Number(payload.minDuration || payload.minSubtitleMs) || 250, 5000))),
    ];
    const child = spawn(pythonCommand(), args, {
      cwd: root,
      env: {
        ...process.env,
        PYTHONIOENCODING: "utf-8",
        SHUYING_PROOF_API_KEY: settings.apiKey,
        SHUYING_PROOF_API_BASE_URL: settings.apiBaseUrl || "",
        SHUYING_PROOF_MODEL: settings.model || "",
      },
      windowsHide: true,
    });
    activeLocalTaskChildren.set(task.id, child);

    const flushLine = line => {
      const eventPayload = parseProofRunnerLine(line);
      if (eventPayload.event === "result") finishedByRunner = true;
      handleProofRunnerEvent(task.id, eventPayload);
    };
    child.stdout.on("data", chunk => {
      buffer += chunk.toString("utf8");
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() || "";
      lines.forEach(flushLine);
    });
    child.stderr.on("data", chunk => {
      const text = chunk.toString("utf8").trim();
      if (text) appendTaskLog(task.id, text, "WARN");
    });
    child.on("error", error => {
      updateTask(task.id, { status: "failed", progress: 100, message: error.message || "字幕校对进程启动失败。" });
      appendTaskLog(task.id, error.message, "ERROR");
    });
    child.on("close", code => {
      if (buffer.trim()) flushLine(buffer);
      activeLocalTaskChildren.delete(task.id);
      const latest = readTasks().find(item => item.id === task.id) || {};
      if (latest.status === "cancelled") {
        resolve();
        return;
      }
      if (code === 0 && finishedByRunner && latest.result?.productText) {
        const libraryItem = addLibraryItem({
          title: path.basename(latest.result.outputPath || txtPath),
          type: "字幕",
          source: "软件提取",
          status: "已校对",
          path: latest.result.outputPath || "",
          size: `${String(latest.result.productText || "").length.toLocaleString("zh-CN")} 字`,
          detail: `来自字幕校对任务，原视频 ${path.basename(videoPath)}，TXT ${path.basename(txtPath)}。`,
          tags: ["字幕校对", "TXT", "OCR"],
          learn: true,
        }, settings.accountId);
        updateTask(task.id, {
          status: "done",
          progress: 100,
          message: "字幕校对完成，成品已保存。",
          result: { ...latest.result, libraryItem },
        });
      } else if (!["failed", "blocked"].includes(latest.status)) {
        updateTask(task.id, {
          status: "failed",
          progress: 100,
          message: code === 0 ? "字幕校对结束，但没有生成成品。" : `字幕校对进程退出码：${code}`,
        });
      }
      resolve();
    });
  });
}

async function runLocalTask(taskId) {
  const task = readTasks().find(item => item.id === taskId);
  if (!task || !["queued", "running"].includes(task.status)) return;
  const runtime = runtimeStatus();
  updateTask(task.id, { status: "running", progress: 8, message: "本地任务开始执行。" });
  if (task.type === "transcode") {
    await runTranscodeTask(task, runtime);
    return;
  }
  if (task.type === "video-download") {
    const url = normalizeSourceUrl(task.payload?.url || task.payload?.path || "");
    if (!url) updateTask(task.id, { status: "blocked", progress: 0, message: "请粘贴可访问的视频链接或 m3u8 地址。" });
    else if (!runtime.downloaders.ready) updateTask(task.id, { status: "blocked", progress: 0, message: runtime.downloaders.message });
    else updateTask(task.id, { status: "blocked", progress: 0, message: "下载引擎已找到；该 Web 队列已记录任务，正式下载请走本机视频提取 runner。" });
    return;
  }
  if (task.type === "subtitle-ocr") {
    await runSubtitleOcrTask(task, runtime);
    return;
  }
  if (task.type === "proof") {
    await runProofTask(task, runtime);
    return;
  }
  if (task.type === "selected") {
    const result = buildSelectedLocalResult(task.payload || {});
    if (!result.text) {
      updateTask(task.id, { status: "blocked", progress: 0, message: "请先导入或填写精选作品原稿 TXT。" });
      return;
    }
    const libraryItem = addLibraryItem({
      title: `${sanitizeText(task.payload?.movieTitle || task.payload?.title || "精选作品", 42)}_精选成稿.txt`,
      type: "文案",
      source: "精选作品",
      status: "完成",
      content: result.text,
      size: `${result.wordCount.toLocaleString("zh-CN")} 字`,
      detail: result.supplementOpening
        ? "已按精选电影解说动态开头合同生成本地队列结果。"
        : "已按原稿开头结构生成本地队列结果。",
      tags: ["精选作品", result.supplementOpening ? "补开头" : "不补开头"],
      learn: true,
    });
    updateTask(task.id, {
      status: "done",
      progress: 100,
      message: result.supplementOpening
        ? "精选文案已生成，补开头已按本次实际字数与首场戏动态锁定。"
        : "精选文案已生成，未补开头。",
      result: { ...result, libraryItem },
    });
    return;
  }
  if (task.type === "recognition") {
    updateTask(task.id, { status: "blocked", progress: 0, message: "该流程需要真实视频路径和 API 令牌；视频识别页的上传接口已保留可用。" });
    return;
  }
  updateTask(task.id, { status: "done", progress: 100, message: "任务已记录到本地队列。", result: {} });
}

function handleWorkspaceApi(req, res, url) {
  if (url.pathname === "/api/source-links") {
    if (req.method === "GET") sendJson(res, 200, { ok: true, links: readSourceLinks() });
    else if (req.method === "POST") {
      readJsonBody(req).then(payload => {
        const linkUrl = normalizeSourceUrl(payload.url);
        if (!linkUrl) {
          sendJson(res, 400, { ok: false, error: "网址 URL 不可用。" });
          return;
        }
        const link = { id: payload.id || `source-${Date.now()}`, name: sanitizeText(payload.name, 32) || "自定义素材网", url: linkUrl, createdAt: nowIso() };
        const links = [link, ...readSourceLinks().filter(item => item.id !== link.id)];
        writeJsonFile(localStorePaths.sourceLinks, links);
        sendJson(res, 200, { ok: true, link, links });
      }).catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "Invalid request" }));
    } else if (req.method === "DELETE") {
      readJsonBody(req).then(payload => {
        const id = sanitizeText(payload.id || url.searchParams.get("id"), 80);
        const links = readSourceLinks().filter(item => item.id !== id);
        writeJsonFile(localStorePaths.sourceLinks, links);
        sendJson(res, 200, { ok: true, links });
      }).catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "Invalid request" }));
    } else sendJson(res, 405, { ok: false, error: "Method not allowed" });
    return true;
  }
  if (url.pathname === "/api/library" && req.method === "GET") {
    sendJson(res, 200, { ok: true, items: readSeedLibraryItems() });
    return true;
  }
  if (url.pathname === "/api/settings/test-api" && req.method === "POST") {
    readJsonBody(req).then(async payload => {
      const model=settingsFor(payload);
      const result=await fetch(model.apiBaseUrl+"/models",{redirect:"error",signal:AbortSignal.timeout(15000),headers:{Authorization:"Bearer "+model.apiKey,Accept:"application/json"}});
      if (!result.ok) throw new Error("模型接口返回 HTTP "+result.status);
      const data=await result.json();
      if(!Array.isArray(data.data) && !Array.isArray(data.models) && !Array.isArray(data)) throw new Error("服务未返回模型列表，请检查基础地址。");
      sendJson(res,200,{ok:true,message:"已连接到自定义模型服务，模型列表可读取。"});
    }).catch(error=>sendJson(res,400,{ok:false,error:error.message || "连接失败"}));
    return true;
  }
  if (url.pathname === "/api/settings") {
    if (req.method === "GET") sendJson(res, 200, { ok: true, settings: readAppSettings() });
    else if (req.method === "POST") {
      readJsonBody(req).then(payload => {
        const { bucketProxy = {}, subtitleSettings = {}, settingsForm = {} } = payload.settings || payload;
        const next = JSON.parse(JSON.stringify({
          bucketProxy, subtitleSettings, savedAt: nowIso(),
          settingsForm: { apiBaseUrl: settingsForm.apiBaseUrl, recognitionModel: settingsForm.recognitionModel }
        }, (key, value) => /key|token|credential|secret|password/i.test(key) ? undefined : value));
        writeJsonFile(localStorePaths.appSettings, next);
        sendJson(res, 200, { ok: true, settings: next });
      }).catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "Invalid request" }));
    } else sendJson(res, 405, { ok: false, error: "Method not allowed" });
    return true;
  }
  if (url.pathname === "/api/backup" && req.method === "POST") {
    const backupDir = path.join(root, "outputs", "backups");
    ensureDir(backupDir);
    const backupPath = path.join(backupDir, `shuying-backup-${Date.now()}.json`);
    writeJsonFile(backupPath, { exportedAt: nowIso(), sourceLinks: readSourceLinks(), libraryItems: readSeedLibraryItems(), feedback: readFeedbackStore(), appSettings: readAppSettings(), tasks: readTasks() });
    sendJson(res, 200, { ok: true, backupPath });
    return true;
  }
  return false;
}

function recognitionJobPath(jobId) {
  const id = String(jobId || "");
  if (!/^[a-z0-9-]+$/i.test(id)) return "";
  return path.join(videoRecognitionJobDir, `${id}.json`);
}

function readRecognitionJob(jobId) {
  const filePath = recognitionJobPath(jobId);
  if (!filePath || !fs.existsSync(filePath)) return null;
  return readJsonFile(filePath, null);
}

function writeRecognitionJob(job) {
  ensureDir(videoRecognitionJobDir);
  const next = { ...job, updatedAt: new Date().toISOString() };
  writeJsonFile(recognitionJobPath(next.id), next);
  return next;
}

function updateRecognitionJob(jobId, patch) {
  const job = readRecognitionJob(jobId);
  if (!job) return null;
  return writeRecognitionJob({ ...job, ...patch });
}

function publicRecognitionJob(job) {
  if (!job) return null;
  const { videoPath, apiSettings, traceback, ...safe } = job;
  return {
    ...safe,
    ok: true,
    jobId: job.id,
    hasTraceback: Boolean(traceback),
  };
}

function appendRecognitionLog(jobId, message, level = "INFO") {
  const job = readRecognitionJob(jobId);
  if (!job) return;
  const logs = Array.isArray(job.logs) ? job.logs : [];
  logs.push({
    time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
    level,
    message: String(message || "").slice(0, 1200),
  });
  writeRecognitionJob({ ...job, logs: logs.slice(-360) });
}

function recognitionAccountSettings(payload={}) {
  const settings=settingsFor(payload.apiSettings||{});
  if (settings.apiBaseUrl !== localSettings.apiBaseUrl || settings.apiKey !== localSettings.apiKey) throw new Error("请先保存当前模型服务设置。");
  return publicAccountSettings(settings);
}

function pythonCommand() {
  return findPython() || "python";
}

function startRecognitionBridge(jobId, command, extraArgs = []) {
  const jobFile = recognitionJobPath(jobId);
  if (!jobFile || !fs.existsSync(jobFile)) throw new Error("任务不存在");
  const existing = activeVideoRecognitionChildren.get(jobId);
  if (existing && !existing.killed) throw new Error("该任务已有后台进程在运行");
  const child = spawn(pythonCommand(), [videoRecognitionBridge, command, "--job", jobFile, ...extraArgs], {
    cwd: root,
    env: { ...process.env, PYTHONIOENCODING:"utf-8", SHUYING_LAB_KEY:localSettings.apiKey, SHUYING_LAB_BASE:localSettings.apiBaseUrl },
    windowsHide: true,
  });
  activeVideoRecognitionChildren.set(jobId, child);
  child.stdout.on("data", chunk => {
    const text = chunk.toString("utf8").trim();
    if (text) appendRecognitionLog(jobId, text, "INFO");
  });
  child.stderr.on("data", chunk => {
    const text = chunk.toString("utf8").trim();
    if (text) appendRecognitionLog(jobId, text, "WARN");
  });
  child.on("error", error => {
    updateRecognitionJob(jobId, {
      status: "error",
      stage: "后台启动失败",
      detail: error.message,
    });
  });
  child.on("exit", code => {
    activeVideoRecognitionChildren.delete(jobId);
    const job = readRecognitionJob(jobId);
    if (job && code !== 0 && !["error", "done"].includes(job.status)) {
      updateRecognitionJob(jobId, {
        status: "error",
        stage: "后台进程退出",
        detail: `旧后台进程退出码：${code}`,
      });
    }
  });
  return child;
}

function handleAccountSettingsApi(req,res) {
  if (req.method === "GET") return sendJson(res,200,{ok:true,settings:publicAccountSettings()});
  if (req.method !== "POST") return sendJson(res,405,{ok:false,error:"不支持该方法"});
  readJsonBody(req).then(body=>{
    localSettings=settingsFor(body.settings||{});
    sendJson(res,200,{ok:true,settings:publicAccountSettings()});
  }).catch(error=>sendJson(res,400,{ok:false,error:error.message}));
}

function handleVideoRecognitionApi(req, res, url) {
  if (url.pathname === "/api/video-recognition/upload" && req.method === "POST") {
    readMultipartFile(req)
      .then(({ filename, data }) => {
        ensureDir(videoRecognitionUploadDir);
        const id = crypto.randomUUID();
        const cleanName = safeUploadName(filename);
        const savedPath = path.join(videoRecognitionUploadDir, `${id}-${cleanName}`);
        fs.writeFileSync(savedPath, data);
        const job = writeRecognitionJob({
          id,
          status: "ready",
          progress: 0,
          stage: "等待开始",
          detail: "视频已上传到本机后台，点击开始识别会调用本机视频识别链路。",
          videoName: cleanName,
          videoSize: data.length,
          videoPath: savedPath,
          logs: [{
            time: new Date().toLocaleTimeString("zh-CN", { hour12: false }),
            level: "INFO",
            message: `视频已上传：${cleanName}`,
          }],
          messages: [],
          createdAt: new Date().toISOString(),
        });
        sendJson(res, 200, publicRecognitionJob(job));
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "上传失败" });
      });
    return true;
  }

  if (url.pathname === "/api/video-recognition/start" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const job = readRecognitionJob(payload.jobId);
        if (!job) {
          sendJson(res, 404, { ok: false, error: "任务不存在" });
          return;
        }
        const next = updateRecognitionJob(job.id, {
          status: "queued",
          stage: "准备启动",
          detail: "正在唤起本机视频识别后台。",
          recognitionModel: payload.recognitionModel || "auto",
          chatModel: payload.chatModel || "auto",
          originalRatio: payload.originalRatio || "",
          granularity: payload.granularity || "standard",
          apiSettings: recognitionAccountSettings(payload),
        });
        startRecognitionBridge(job.id, "run");
        sendJson(res, 200, publicRecognitionJob(next));
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "启动失败" });
      });
    return true;
  }

  if (url.pathname === "/api/video-recognition/chat" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const job = readRecognitionJob(payload.jobId);
        const prompt = String(payload.prompt || "").trim();
        if (!job) {
          sendJson(res, 404, { ok: false, error: "任务不存在" });
          return;
        }
        if (!prompt) {
          sendJson(res, 400, { ok: false, error: "请输入文案要求" });
          return;
        }
        const next = updateRecognitionJob(job.id, {
          status: "chat-queued",
          stage: "准备生成文案",
          detail: "正在把要求提交给本机文案生成后台。",
          chatModel: payload.chatModel || job.chatModel || "auto",
          originalRatio: payload.originalRatio ?? job.originalRatio ?? "",
          granularity: payload.granularity || job.granularity || "standard",
          apiSettings: recognitionAccountSettings(payload),
        });
        startRecognitionBridge(job.id, "chat", ["--prompt", prompt]);
        sendJson(res, 200, publicRecognitionJob(next));
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "提交失败" });
      });
    return true;
  }

  if (url.pathname === "/api/video-recognition/status" && req.method === "GET") {
    const job = readRecognitionJob(url.searchParams.get("jobId"));
    if (!job) sendJson(res, 404, { ok: false, error: "任务不存在" });
    else sendJson(res, 200, publicRecognitionJob(job));
    return true;
  }

  if (url.pathname === "/api/video-recognition/export" && req.method === "GET") {
    const job = readRecognitionJob(url.searchParams.get("jobId"));
    if (!job) {
      sendJson(res, 404, { ok: false, error: "任务不存在" });
      return true;
    }
    const script = String(job.script || "");
    if (!script.trim()) {
      sendJson(res, 404, { ok: false, error: "当前任务还没有可导出的文案" });
      return true;
    }
    const filename = encodeURIComponent(`${path.parse(job.videoName || "视频识别文案").name || "视频识别文案"}.txt`);
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Content-Disposition": `attachment; filename*=UTF-8''${filename}`,
      "Cache-Control": "no-store",
    });
    res.end(script);
    return true;
  }

  return false;
}

function handleSkillReviewApi(req, res, url) {
  try {
    if (req.method === "GET" && url.pathname === "/api/skill-review/scan") {
      sendJson(res, 200, skillReviewService.scanSkills());
      return true;
    }

    if (req.method === "POST" && url.pathname === "/api/skill-review/import") {
      readJsonBody(req)
        .then(payload => {
          sendJson(res, 200, skillReviewService.importSkillFolder(payload.path));
        })
        .catch(error => {
          sendJson(res, error.statusCode || 400, { ok: false, message: error.message || "Invalid request" });
        });
      return true;
    }

    if (req.method === "POST" && url.pathname === "/api/skill-review/toggle") {
      readJsonBody(req)
        .then(payload => {
          sendJson(res, 200, skillReviewService.setSkillEnabled(payload.id, Boolean(payload.enabled)));
        })
        .catch(error => {
          sendJson(res, error.statusCode || 400, { ok: false, message: error.message || "Invalid request" });
        });
      return true;
    }

    if (req.method === "POST" && url.pathname === "/api/skill-review/export") {
      sendJson(res, 200, skillReviewService.exportUserSkills());
      return true;
    }

    if (req.method === "POST" && url.pathname === "/api/skill-review/open-directory") {
      sendJson(res, 200, skillReviewService.openUserDirectory());
      return true;
    }
  } catch (error) {
    sendJson(res, error.statusCode || 500, { ok: false, message: error.message || "Skill review API failed" });
    return true;
  }
  return false;
}

function handleLocalApi(req, res, url) {
  if (url.pathname === "/api/bootstrap" && req.method === "GET") {
    const accountId = url.searchParams.get("account");
    const feedback = readFeedbackState(accountId);
    const hasFeedbackScripts = (feedback.records || []).some(record => String(record.script || "").trim());
    const libraryItems = hasFeedbackScripts
      ? syncFeedbackScriptsToLibrary(accountId, feedback)
      : readLibraryItems(accountId);
    sendJson(res, 200, {
      ok: true,
      runtime: runtimeStatus(),
      tasks: readTasks(),
      sourceLinks: readJsonFile(localStorePaths.sourceLinks, []),
      libraryItems,
      feedback,
      appSettings: readJsonFile(localStorePaths.appSettings, {}),
    });
    return true;
  }

  if (url.pathname === "/api/tasks") {
    if (req.method === "GET") {
      sendJson(res, 200, { ok: true, tasks: readTasks() });
      return true;
    }
    if (req.method === "POST") {
      readJsonBody(req)
        .then(payload => sendJson(res, 202, { ok: true, task: createLocalTask(payload.type, payload.payload || {}) }))
        .catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "任务创建失败" }));
      return true;
    }
    if (req.method === "DELETE") {
      readJsonBody(req)
        .catch(() => ({}))
        .then(payload => {
          const type = sanitizeText(payload.type || "", 40);
          const ids = new Set((Array.isArray(payload.ids) ? payload.ids : [payload.id]).filter(Boolean).map(String));
          const statuses = new Set((Array.isArray(payload.statuses) ? payload.statuses : []).map(String));
          const before = readTasks();
          const tasks = before.filter(task => {
            if (ids.size) return !ids.has(task.id);
            if (type && task.type !== type) return true;
            if (statuses.size) return !statuses.has(task.status);
            return ["queued", "running"].includes(task.status);
          });
          writeTasks(tasks);
          sendJson(res, 200, { ok: true, removed: before.length - tasks.length, tasks });
        })
        .catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "任务清理失败" }));
      return true;
    }
    sendJson(res, 405, { ok: false, error: "Method not allowed" });
    return true;
  }

  if (url.pathname === "/api/tasks/cancel" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const taskId = sanitizeText(payload.id || payload.taskId, 80);
        const child = activeLocalTaskChildren.get(taskId);
        if (child && !child.killed) child.kill("SIGTERM");
        const task = updateTask(taskId, { status: "cancelled", progress: 100, message: "任务已终止。" });
        appendTaskLog(taskId, "用户已请求终止任务。", "WARN");
        sendJson(res, 200, { ok: true, task });
      })
      .catch(error => sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "任务终止失败" }));
    return true;
  }

  if (url.pathname === "/api/tasks/export" && req.method === "GET") {
    const taskId = sanitizeText(url.searchParams.get("id") || url.searchParams.get("taskId"), 80);
    const task = readTasks().find(item => item.id === taskId);
    if (!task || task.type !== "proof") {
      sendJson(res, 404, { ok: false, error: "未找到可导出的字幕校对任务。" });
      return true;
    }
    const outputPath = String(task.result?.outputPath || "").trim();
    const text = outputPath && fileExists(outputPath)
      ? fs.readFileSync(outputPath, "utf8")
      : String(task.result?.productText || "");
    if (!text.trim()) {
      sendJson(res, 404, { ok: false, error: "当前任务还没有可导出的成品。" });
      return true;
    }
    const filename = encodeURIComponent(`${path.parse(outputPath || task.payload?.txtPath || "字幕校对成品").name || "字幕校对成品"}.txt`);
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Content-Disposition": `attachment; filename*=UTF-8''${filename}`,
      "Cache-Control": "no-store",
    });
    res.end(text);
    return true;
  }

  if (url.pathname === "/api/feedback") {
    if (req.method === "GET") {
      const feedback = readFeedbackState(url.searchParams.get("account"));
      sendJson(res, 200, { ok: true, feedback, ...feedback });
      return true;
    }
    if (req.method === "POST") {
      readJsonBody(req)
        .then(payload => {
          const feedback = writeFeedbackState(payload.accountId, {
            selectedAccountId: payload.selectedAccountId,
            accounts: payload.accounts,
            records: payload.records,
          });
          syncFeedbackScriptsToLibrary(payload.accountId, feedback);
          sendJson(res, 200, { ok: true, feedback, ...feedback });
        })
        .catch(error => {
          sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "反馈库保存失败" });
        });
      return true;
    }
  }

  if (url.pathname === "/api/library/import" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const accountId = payload.accountId;
        const currentItems = readLibraryItems(accountId);
        const item = libraryItemFromImportPayload(payload);
        const items = item ? writeLibraryItems(accountId, mergeLibraryItems(currentItems, [item])) : currentItems;
        sendJson(res, 200, {
          ok: true,
          skipped: !item,
          item,
          items,
        });
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "学习库导入失败" });
      });
    return true;
  }

  if (url.pathname === "/api/library/delete" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const accountId = payload.accountId;
        const ids = new Set((Array.isArray(payload.ids) ? payload.ids : []).map(String));
        const currentItems = readLibraryItems(accountId);
        const items = writeLibraryItems(accountId, currentItems.filter(item => !ids.has(item.id)));
        sendJson(res, 200, { ok: true, removed: currentItems.length - items.length, items });
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "学习库删除失败" });
      });
    return true;
  }

  if (url.pathname === "/api/library/export" && req.method === "POST") {
    readJsonBody(req)
      .then(payload => {
        const ids = new Set((Array.isArray(payload.ids) ? payload.ids : []).map(String));
        const currentItems = readLibraryItems(payload.accountId);
        const items = ids.size ? currentItems.filter(item => ids.has(item.id)) : currentItems;
        const stamp = new Date().toISOString().replace(/[:.]/g, "-");
        const exportPath = path.join(root, "outputs", "exports", `learning-library-${stamp}.json`);
        writeJsonFile(exportPath, { exportedAt: new Date().toISOString(), count: items.length, items });
        sendJson(res, 200, { ok: true, count: items.length, exportPath });
      })
      .catch(error => {
        sendJson(res, error.statusCode || 400, { ok: false, error: error.message || "学习库导出失败" });
      });
    return true;
  }

  return false;
}

const server = http.createServer((req, res) => {
  const hosts = ["127.0.0.1:"+port, "localhost:"+port];
  const host = req.headers.host;
  if (!hosts.includes(host) || (req.headers.origin && req.headers.origin !== "http://"+host) || req.headers["sec-fetch-site"] === "cross-site") {
    return sendJson(res,403,{ok:false,error:"仅允许本机同源访问。"});
  }
  let url;
  try { url=new URL(req.url,"http://"+host); } catch { res.writeHead(400);res.end();return; }
  if (url.pathname === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }

  if (handleLocalApi(req, res, url) || handleWorkspaceApi(req,res,url)) {
    return;
  }

  if (url.pathname === "/api/account-settings") {
    handleAccountSettingsApi(req, res, url);
    return;
  }

  if (url.pathname.startsWith("/api/video-recognition/")) {
    if (!handleVideoRecognitionApi(req, res, url)) {
      sendJson(res, 404, { ok: false, error: "API not found" });
    }
    return;
  }

  if (url.pathname.startsWith("/api/skill-review/")) {
    if (!handleSkillReviewApi(req, res, url)) {
      sendJson(res, 404, { ok: false, message: "API not found" });
    }
    return;
  }

  if (url.pathname.startsWith("/api/tts/")) {
    ttsService.handle(req, res, url);
    return;
  }

  const allowed = {"/":"index.html","/index.html":"index.html","/app.js":"app.js","/styles.css":"styles.css","/vendor/lucide.min.js":"vendor/lucide.min.js"};
  if (!Object.hasOwn(allowed,url.pathname) || !["GET","HEAD"].includes(req.method)) {
    res.writeHead(404);res.end("Not found");return;
  }
  const filePath = path.join(root,allowed[url.pathname]);

  fs.readFile(filePath, (error, data) => {
    if (error) {
      res.writeHead(404);
      res.end("Not found");
      return;
    }
    res.writeHead(200, {
      "Content-Type": types[path.extname(filePath)] || "application/octet-stream",
      "Cache-Control": "no-store",
    });
    res.end(data);
  });
});

server.listen(port, "127.0.0.1", () => {
  console.log(`述影新 UI 2: http://127.0.0.1:${port}`);
});
