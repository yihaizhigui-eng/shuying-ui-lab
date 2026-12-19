const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { spawn, spawnSync } = require("child_process");

const root = path.resolve(__dirname, "..", "..");
const voiceSampleDir = path.join(root, "work", "voice-samples");
const voiceOutputDir = path.join(root, "outputs", "voice");
const voiceManifestPath = path.join(voiceSampleDir, "samples.json");
const bridgePath = path.join(root, "shuying_app", "services", "voice_clone_bridge.py");

const ENGINE_ID = "indextts1";
const ENGINE_LABEL = "IndexTTS 1.5 快速克隆引擎";
const ENGINE_MODEL = "IndexTTS 1.5";
const ENGINE_REPO = "https://github.com/index-tts/index-tts";
const ENGINE_BASE_URL = "local://indextts1";
const MAIN_RUNTIME_ROOT = path.join(root, "runtime_local", "voice_clone_indextts1", "index-tts");

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function sendJson(res, status, payload) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(JSON.stringify(payload));
}

function readJsonFile(filePath, fallback) {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch (_error) {
    return fallback;
  }
}

function writeJsonFile(filePath, data) {
  ensureDir(path.dirname(filePath));
  const temporary = `${filePath}.${process.pid}.${Date.now()}.tmp`;
  fs.writeFileSync(temporary, JSON.stringify(data, null, 2), "utf8");
  fs.renameSync(temporary, filePath);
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

function firstExistingFile(paths) {
  return paths.filter(Boolean).find(fileExists) || "";
}

function firstExistingDir(paths) {
  return paths.filter(Boolean).find(dirExists) || "";
}

function appendTail(lines, line, limit = 80) {
  const text = String(line || "").trim();
  if (!text) return;
  lines.push(text);
  if (lines.length > limit) lines.splice(0, lines.length - limit);
}

function firstUsableCommand(commands) {
  for (const command of commands.filter(Boolean)) {
    const probe = spawnSync(command, ["--version"], {
      cwd: root,
      encoding: "utf8",
      windowsHide: true,
      timeout: 5000,
    });
    if (!probe.error && probe.status === 0) return command;
  }
  return commands.filter(Boolean)[0] || "python";
}

function findBridgePython() {
  return firstUsableCommand([
    process.env.SHUYING_BRIDGE_PYTHON,
    process.env.SHUYING_PYTHON,
    process.env.PYTHON,
    "python",
    "py",
  ]);
}

function whereCommand(command) {
  const probe = spawnSync("where.exe", [command], {
    encoding: "utf8",
    windowsHide: true,
    timeout: 5000,
  });
  if (probe.error || probe.status !== 0) return "";
  return String(probe.stdout || "")
    .split(/\r?\n/)
    .map(line => line.trim())
    .find(fileExists) || "";
}

function runtimeRootCandidates() {
  return [
    process.env.SHUYING_INDEXTTS1_ROOT,
    process.env.SHUYING_FAST_INDEXTTS1_ROOT,
    process.env.SHUYING_VOICE_CLONE_INDEXTTS1_ROOT,
    MAIN_RUNTIME_ROOT,
  ];
}

function findRuntimeRoot() {
  return firstExistingDir(runtimeRootCandidates()) || runtimeRootCandidates().find(Boolean) || MAIN_RUNTIME_ROOT;
}

function findFfmpeg(runtimeRoot = findRuntimeRoot()) {
  return firstExistingFile([
    process.env.SHUYING_FFMPEG_PATH,
    process.env.FFMPEG_PATH,
    path.join(runtimeRoot, "python310", "ffmpeg", "bin", "ffmpeg.exe"),
    path.join(root, "runtime_local", "resources", "extra_resources", "ffmpeg", "ffmpeg.exe"),
    path.join(root, "runtime_local", "extra_resources", "ffmpeg", "ffmpeg.exe"),
    path.join(root, "extra_resources", "ffmpeg", "ffmpeg.exe"),
    path.join(root, "vendor", "ffmpeg", "bin", "ffmpeg.exe"),
    whereCommand("ffmpeg"),
  ]);
}

function loadConfig() {
  const runtimeRoot = findRuntimeRoot();
  return {
    engine: ENGINE_LABEL,
    engineId: ENGINE_ID,
    label: ENGINE_LABEL,
    model: ENGINE_MODEL,
    repo: ENGINE_REPO,
    baseUrl: ENGINE_BASE_URL,
    runtimeRoot,
    ffmpegPath: findFfmpeg(runtimeRoot),
    statusTimeoutMs: Number(process.env.SHUYING_TTS_STATUS_TIMEOUT_MS || 15000),
    modelLoadTimeoutSeconds: Number(process.env.SHUYING_INDEXTTS1_MODEL_LOAD_TIMEOUT_SECONDS || 3 * 60),
    previewTimeoutSeconds: Number(process.env.SHUYING_TTS_PREVIEW_TIMEOUT_SECONDS || 45 * 60),
    generateTimeoutMs: Number(process.env.SHUYING_TTS_GENERATE_TIMEOUT_MS || 8 * 60 * 60 * 1000),
  };
}

function enginePayload(extra = {}) {
  return {
    ...extra,
    engine: ENGINE_LABEL,
    engineId: ENGINE_ID,
    activeEngine: ENGINE_ID,
    label: ENGINE_LABEL,
    model: ENGINE_MODEL,
    repo: ENGINE_REPO,
    baseUrl: ENGINE_BASE_URL,
  };
}

class VoiceCloneBridge {
  constructor() {
    this.process = null;
    this.buffer = "";
    this.pending = new Map();
    this.nextId = 0;
    this.outputTail = [];
    this.lastProgress = "";
    this.lastError = "";
  }

  start() {
    if (this.process && this.process.exitCode === null && !this.process.killed) return;
    if (!fs.existsSync(bridgePath)) {
      throw new Error(`缺少声音克隆桥接脚本：${bridgePath}`);
    }
    const config = loadConfig();
    const command = findBridgePython();
    const child = spawn(command, [bridgePath], {
      cwd: root,
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
      env: {
        ...process.env,
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
        SHUYING_TTS_ENGINE: ENGINE_ID,
        SHUYING_PC_VOICE_CLONE_ENGINE: ENGINE_ID,
        SHUYING_VOICE_CLONE_ENGINE: ENGINE_ID,
        SHUYING_INDEXTTS1_ROOT: config.runtimeRoot,
        SHUYING_FAST_INDEXTTS1_ROOT: config.runtimeRoot,
        SHUYING_VOICE_CLONE_INDEXTTS1_ROOT: config.runtimeRoot,
        SHUYING_VOICE_CLONE_RUNTIME: config.runtimeRoot,
        SHUYING_FFMPEG_PATH: config.ffmpegPath || process.env.SHUYING_FFMPEG_PATH || "",
      },
    });
    this.process = child;
    this.buffer = "";
    this.lastError = "";
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", chunk => this.handleStdout(chunk));
    child.stderr.on("data", chunk => {
      chunk.split(/\r?\n/).forEach(line => appendTail(this.outputTail, line));
      const text = chunk.trim();
      if (text) this.lastError = text.slice(-2000);
    });
    child.on("error", error => this.rejectAll(error));
    child.on("exit", (code, signal) => {
      this.process = null;
      const detail = this.lastError || this.outputTail.slice(-8).join("\n");
      this.rejectAll(new Error(`声音克隆桥接进程已退出：${signal || code || 0}${detail ? `\n${detail}` : ""}`));
    });
  }

  handleStdout(chunk) {
    this.buffer += chunk;
    const lines = this.buffer.split(/\r?\n/);
    this.buffer = lines.pop() || "";
    for (const line of lines) this.handleLine(line);
  }

  handleLine(line) {
    const text = String(line || "").trim();
    if (!text) return;
    let payload = null;
    try {
      payload = JSON.parse(text);
    } catch (_error) {
      appendTail(this.outputTail, text);
      this.lastProgress = text;
      return;
    }
    if (payload.type === "progress") {
      this.lastProgress = payload.message || "";
      appendTail(this.outputTail, this.lastProgress);
      const pending = this.pending.get(String(payload.id || ""));
      if (pending?.onProgress) pending.onProgress(payload);
      return;
    }
    const pending = this.pending.get(String(payload.id || ""));
    if (!pending) return;
    clearTimeout(pending.timer);
    this.pending.delete(String(payload.id || ""));
    pending.resolve(payload);
  }

  rejectAll(error) {
    for (const [id, pending] of this.pending) {
      clearTimeout(pending.timer);
      pending.reject(error);
      this.pending.delete(id);
    }
  }

  request(action, payload = {}, timeoutMs = 30000, onProgress = null) {
    this.start();
    const child = this.process;
    if (!child?.stdin?.writable) {
      return Promise.reject(new Error("声音克隆桥接进程未就绪。"));
    }
    const id = String(++this.nextId);
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`声音克隆 ${action} 超时。${this.lastProgress ? `\n${this.lastProgress}` : ""}`));
      }, Math.max(Number(timeoutMs) || 30000, 1000));
      this.pending.set(id, { resolve, reject, timer, onProgress });
      try {
        child.stdin.write(JSON.stringify({ id, action, ...payload }) + "\n", "utf8");
      } catch (error) {
        clearTimeout(timer);
        this.pending.delete(id);
        reject(error);
      }
    });
  }

  stopNow() {
    const child = this.process;
    if (!child) return;
    try {
      child.stdin.write(JSON.stringify({ id: "shutdown", action: "shutdown" }) + "\n", "utf8");
    } catch (_error) {
      // Process teardown is best effort here.
    }
    setTimeout(() => {
      if (child.exitCode === null && !child.killed) child.kill();
    }, 1500).unref?.();
  }
}

const voiceBridge = new VoiceCloneBridge();
let registeredShutdown = false;

function registerBridgeShutdown() {
  if (registeredShutdown) return;
  registeredShutdown = true;
  const shutdown = () => voiceBridge.stopNow();
  process.once("exit", shutdown);
  process.once("SIGINT", () => {
    shutdown();
    process.exit(130);
  });
  process.once("SIGTERM", () => {
    shutdown();
    process.exit(143);
  });
}

function collectBody(req, limitBytes = 25 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", chunk => {
      size += chunk.length;
      if (size > limitBytes) {
        reject(Object.assign(new Error("请求体过大。"), { statusCode: 413 }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}

async function readJsonBody(req) {
  const body = await collectBody(req, 2 * 1024 * 1024);
  if (!body.length) return {};
  return JSON.parse(body.toString("utf8"));
}

function parseMultipart(body, boundary) {
  const boundaryBuffer = Buffer.from(`--${boundary}`);
  const parts = [];
  let cursor = 0;
  while (cursor < body.length) {
    const boundaryIndex = body.indexOf(boundaryBuffer, cursor);
    if (boundaryIndex < 0) break;
    let partStart = boundaryIndex + boundaryBuffer.length;
    if (body[partStart] === 45 && body[partStart + 1] === 45) break;
    if (body[partStart] === 13 && body[partStart + 1] === 10) partStart += 2;
    const nextBoundaryIndex = body.indexOf(boundaryBuffer, partStart);
    if (nextBoundaryIndex < 0) break;
    let partEnd = nextBoundaryIndex;
    if (body[partEnd - 2] === 13 && body[partEnd - 1] === 10) partEnd -= 2;
    const part = body.slice(partStart, partEnd);
    const headerEnd = part.indexOf(Buffer.from("\r\n\r\n"));
    if (headerEnd < 0) {
      cursor = nextBoundaryIndex;
      continue;
    }
    const rawHeaders = part.slice(0, headerEnd).toString("utf8");
    const data = part.slice(headerEnd + 4);
    const disposition = rawHeaders.match(/content-disposition:\s*form-data;([^\r\n]+)/i)?.[1] || "";
    parts.push({
      name: disposition.match(/name="([^"]+)"/i)?.[1] || "",
      filename: disposition.match(/filename="([^"]*)"/i)?.[1] || "",
      contentType: rawHeaders.match(/content-type:\s*([^\r\n]+)/i)?.[1] || "application/octet-stream",
      data,
    });
    cursor = nextBoundaryIndex;
  }
  return parts;
}

function safeName(name, fallback = "sample.wav") {
  return path.basename(String(name || fallback))
    .replace(/[<>:"/\\|?*\x00-\x1F]/g, "_")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 96) || fallback;
}

function loadManifest() {
  return readJsonFile(voiceManifestPath, { samples: [] });
}

function saveManifest(manifest) {
  writeJsonFile(voiceManifestPath, manifest);
}

function findSample(id) {
  if (!id) return null;
  return loadManifest().samples.find(sample => sample.id === id) || null;
}

function localFileUrl(filePath) {
  const relative = path.relative(root, filePath).replace(/\\/g, "/");
  return `/${relative.split("/").map(encodeURIComponent).join("/")}`;
}

function cleanTtsText(value, maxLength) {
  return String(value || "")
    .replace(/\r\n/g, "\n")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim()
    .slice(0, maxLength);
}

function previewTtsText(value) {
  const text = cleanTtsText(value, 5000).replace(/\s+/g, " ").trim();
  if (text.length <= 56) return text;
  for (let index = 18; index < Math.min(text.length, 64); index += 1) {
    if ("。！？?!".includes(text[index])) return text.slice(0, index + 1).trim();
  }
  return text.slice(0, 48).trim();
}

function numberSetting(value, fallback, min = 0, max = 100) {
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return Math.min(max, Math.max(min, number));
}

async function localStatus(config, { start = true, waitReady = false } = {}) {
  registerBridgeShutdown();
  const payload = await voiceBridge.request("status", {
    start,
    waitReady,
    timeoutSeconds: config.modelLoadTimeoutSeconds,
  }, waitReady
    ? (Number(config.modelLoadTimeoutSeconds || 180) * 1000 + 10000)
    : Number(config.statusTimeoutMs || 15000));
  if (payload.runtime) {
    payload.runtime.engine = ENGINE_ID;
    payload.runtime.label = ENGINE_LABEL;
    payload.runtime.model = ENGINE_MODEL;
    payload.runtime.runtime_root = config.runtimeRoot;
    if (config.ffmpegPath && !payload.runtime.ffmpeg_path) payload.runtime.ffmpeg_path = config.ffmpegPath;
  }
  return enginePayload({
    ...payload,
    progressTail: voiceBridge.outputTail.slice(-12),
  });
}

async function localGenerate(config, payload, sample, toneSample, text, preview) {
  registerBridgeShutdown();
  ensureDir(voiceOutputDir);
  const outputName = `shuying-voice-${Date.now()}-${preview ? "preview" : "full"}.wav`;
  const outputPath = path.join(voiceOutputDir, outputName);
  const settings = payload.settings || {};
  const request = {
    engine: ENGINE_ID,
    mode: preview ? "preview" : "generate",
    voice_path: sample.path,
    style_path: toneSample?.path || "",
    text,
    output_path: outputPath,
    preset: settings.preset || payload.preset || "悬疑解说",
    similarity: numberSetting(settings.similarity, 80),
    emotion: numberSetting(settings.emotion, 68),
    pause: numberSetting(settings.pause, 62),
    speed: numberSetting(settings.speed, 58),
    pitch: numberSetting(settings.pitch, 58),
    fit: numberSetting(settings.subtitleFit ?? settings.fit, 72),
    use_fp16: true,
    ffmpeg_path: config.ffmpegPath,
    enable_generation_cache: true,
    timeout_seconds: preview ? config.previewTimeoutSeconds : undefined,
  };
  const bridgePayload = await voiceBridge.request("generate", { request }, config.generateTimeoutMs);
  if (!bridgePayload.ok) {
    throw Object.assign(new Error(bridgePayload.message || "IndexTTS 1.5 生成失败。"), { statusCode: 502 });
  }
  const result = bridgePayload.result || {};
  const finalPath = result.output_path || outputPath;
  if (!fs.existsSync(finalPath) || fs.statSync(finalPath).size < 44) {
    throw Object.assign(new Error("IndexTTS 1.5 返回成功，但输出音频不存在或不完整。"), { statusCode: 502 });
  }
  const stat = fs.statSync(finalPath);
  return enginePayload({
    ok: true,
    audio: {
      name: path.basename(finalPath),
      url: localFileUrl(finalPath),
      path: finalPath,
      size: Number(result.size || stat.size),
      format: "WAV",
      preview,
      createdAt: new Date().toISOString(),
      durationSeconds: result.duration_seconds,
      sampleRate: result.sample_rate,
      chunks: result.chunks,
      cacheHits: result.cache_hits,
      cacheMisses: result.cache_misses,
      elapsedSeconds: result.elapsed_seconds,
      hardwareAcceleration: result.hardware_acceleration,
    },
  });
}

async function status(_req, res, url) {
  const config = loadConfig();
  const waitReady = url.searchParams.get("wait") === "1";
  try {
    sendJson(res, 200, await localStatus(config, { start: true, waitReady }));
  } catch (error) {
    sendJson(res, 200, enginePayload({
      ok: false,
      available: false,
      ready: false,
      starting: false,
      runtime: {
        runtime_root: config.runtimeRoot,
        ffmpeg_path: config.ffmpegPath,
      },
      message: `IndexTTS 1.5 本机后端启动失败：${error.message}`,
      progressTail: voiceBridge.outputTail.slice(-12),
    }));
  }
}

async function uploadSample(req, res, url) {
  const contentType = req.headers["content-type"] || "";
  const boundary = (contentType.match(/boundary=(?:"([^"]+)"|([^;]+))/i) || [])[1]
    || (contentType.match(/boundary=(?:"([^"]+)"|([^;]+))/i) || [])[2];
  if (!boundary) {
    sendJson(res, 400, { ok: false, message: "上传格式不正确，请使用 multipart/form-data。" });
    return;
  }
  const body = await collectBody(req, 26 * 1024 * 1024);
  const parts = parseMultipart(body, boundary);
  const file = parts.find(part => part.name === "file" && part.filename);
  if (!file?.data.length) {
    sendJson(res, 400, { ok: false, message: "没有收到音频文件。" });
    return;
  }
  if (file.data.length > 20 * 1024 * 1024) {
    sendJson(res, 413, { ok: false, message: "音频样本不能超过 20MB。" });
    return;
  }
  if (file.data.length < 1024) {
    sendJson(res, 400, { ok: false, message: "音频样本过短或为空，请上传 5-15 秒干净人声。" });
    return;
  }
  const name = safeName(file.filename);
  const ext = path.extname(name).toLowerCase();
  if (!new Set([".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"]).has(ext)) {
    sendJson(res, 415, { ok: false, message: "仅支持 WAV、MP3、M4A、FLAC、OGG、AAC 音频样本。" });
    return;
  }

  ensureDir(voiceSampleDir);
  const id = `voice-${crypto.randomUUID()}`;
  const samplePath = path.join(voiceSampleDir, `${id}${ext}`);
  fs.writeFileSync(samplePath, file.data);

  const sample = {
    id,
    kind: (url.searchParams.get("kind") || "sample").slice(0, 16),
    name,
    path: samplePath,
    url: localFileUrl(samplePath),
    size: file.data.length,
    contentType: file.contentType,
    createdAt: new Date().toISOString(),
  };
  const manifest = loadManifest();
  manifest.samples = [sample, ...(manifest.samples || [])].slice(0, 40);
  saveManifest(manifest);
  sendJson(res, 200, { ok: true, sample });
}

async function generate(req, res) {
  const config = loadConfig();
  const payload = await readJsonBody(req);
  const sample = findSample(payload.sampleId);
  if (!sample || !fs.existsSync(sample.path)) {
    sendJson(res, 400, { ok: false, message: "请先上传音色参考样本。" });
    return;
  }
  const preview = Boolean(payload.preview);
  const text = preview ? previewTtsText(payload.text) : cleanTtsText(payload.text, 5000);
  if (!text) {
    sendJson(res, 400, { ok: false, message: "请先填写需要配音的解说文案。" });
    return;
  }
  const toneSample = payload.toneSampleId ? findSample(payload.toneSampleId) : null;

  try {
    sendJson(res, 200, await localGenerate(config, payload, sample, toneSample, text, preview));
  } catch (error) {
    sendJson(res, error.statusCode || 502, enginePayload({
      ok: false,
      message: error.message || "生成配音失败。",
      progressTail: voiceBridge.outputTail.slice(-12),
    }));
  }
}

async function stop(_req, res) {
  try {
    sendJson(res, 200, enginePayload(await voiceBridge.request("stop", {}, 15000)));
  } catch (error) {
    sendJson(res, 500, enginePayload({ ok: false, message: error.message || "停止声音克隆后台失败。" }));
  }
}

async function handle(req, res, url) {
  try {
    if (url.pathname === "/api/tts/status" && req.method === "GET") return await status(req, res, url);
    if (url.pathname === "/api/tts/samples" && req.method === "POST") return await uploadSample(req, res, url);
    if (url.pathname === "/api/tts/generate" && req.method === "POST") return await generate(req, res);
    if (url.pathname === "/api/tts/stop" && req.method === "POST") return await stop(req, res);
    sendJson(res, 404, { ok: false, message: "TTS API not found" });
  } catch (error) {
    sendJson(res, error.statusCode || 500, { ok: false, message: error.message || "TTS 服务异常。" });
  }
}

module.exports = {
  handle,
  loadConfig,
};
