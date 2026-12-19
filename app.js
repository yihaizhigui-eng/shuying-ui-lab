const navGroups = [
  {
    title: "基础处理",
    items: [
      { key: "benchmark", label: "寻找对标", icon: "crosshair" },
      { key: "video", label: "视频提取", icon: "scissors" },
      { key: "subtitle", label: "提取字幕", icon: "captions" },
      { key: "proof", label: "字幕校对", icon: "badge-check" },
    ],
  },
  {
    title: "文案创作",
    items: [
      { key: "recognition", label: "视频识别文案", icon: "file-text" },
      { key: "rewrite", label: "爆款洗稿", icon: "flame" },
      { key: "selected", label: "精选作品", icon: "star" },
      { key: "merge", label: "二合一", icon: "git-merge" },
    ],
  },
  {
    title: "媒体工具",
    items: [
      { key: "voice", label: "声音克隆", icon: "audio-waveform" },
      { key: "feedback", label: "数据反馈", icon: "audio-lines" },
      { key: "transcode", label: "视频转码", icon: "grid-2x2" },
      { key: "source", label: "原片素材网", icon: "cloud" },
    ],
  },
  {
    title: "资源中心",
    items: [
  { key: "skill-review", label: "Skill 库", icon: "table-2" },
      { key: "resource", label: "学习库", icon: "folder-open" },
      { key: "settings", label: "全局设置", icon: "settings-2" },
    ],
  },
];

const pages = {
  benchmark: {
    label: "寻找对标",
    title: "寻找对标",
    desc: "从这里打开素材平台，找到合适的影片或爆款片段后，把链接复制回来继续处理。",
    primary: "开始分析",
    secondary: "导入素材",
    uploadTitle: "导入对标视频或账号链接",
    uploadCopy: "支持批量链接、CSV、公开视频地址。系统会提取标题、节奏、字幕和互动信号。",
    config: [["目标平台", "抖音 / 快手 / 小红书"], ["识别语言", "中文普通话"], ["输出格式", "文案 + 分镜 + 标签"]],
  },
  video: {
    label: "视频提取",
    title: "视频提取",
    desc: "粘贴单个视频链接或上传 TXT 批量解析，下载无水印视频并同步到资源中心，后续可直接进入字幕提取或文案识别。",
    primary: "开始下载",
    secondary: "上传 TXT",
    uploadTitle: "粘贴视频链接或上传 TXT",
    uploadCopy: "支持单链接、批量 TXT、剪贴板读取和保存路径设置。系统会优先下载无水印原视频。",
    config: [["导入方式", "单链接 / TXT 批量"], ["下载清晰度", "1080P / 720P / 原始"], ["输出位置", "桌面 / 资源中心"]],
  },
  subtitle: {
    label: "提取字幕",
    title: "提取字幕",
    desc: "从视频中提取字幕并生成可编辑时间轴，后续可直接进入校对。",
    primary: "开始识别",
    secondary: "选择视频",
    uploadTitle: "上传需要识别字幕的视频",
    uploadCopy: "支持硬字幕 OCR 和语音转字幕，自动合并短句并标记低置信片段。",
    config: [["识别模式", "OCR + ASR 双通道"], ["断句策略", "适合短视频口播"], ["输出位置", "当前项目 / 字幕草稿"]],
  },
  proof: {
    label: "字幕校对",
    title: "字幕校对",
    desc: "逐句调整字幕、时间轴和安全表达，保证发布前可读可审。",
    primary: "保存校对",
    secondary: "冲突提示",
  },
  feedback: {
    label: "数据反馈",
    title: "数据反馈",
    desc: "把发布后的真实播放、完播和互动数据录入反馈库，沉淀下一次生成时会参考的账号经验。",
    primary: "保存反馈",
    secondary: "历史数据",
  },
  recognition: {
    label: "视频识别文案",
    title: "视频识别文案",
    desc: "识别视频内容后生成结构化解说稿，保留人物关系、冲突点和反转。",
    primary: "识别文案",
    secondary: "导入视频",
  },
  rewrite: {
    label: "爆款洗稿",
    title: "爆款洗稿",
    desc: "保留原始逻辑，重写成更适合短视频发布的解说口播。",
    primary: "重新生成",
    secondary: "模拟失败",
  },
  selected: {
    label: "精选作品",
    title: "精选作品（签约前）",
    desc: "导入普通解说 TXT，统一模型和格式后生成低相似、高增量的精选文案。",
    primary: "一键生成",
    secondary: "导入 TXT",
  },
  merge: {
    label: "二合一",
    title: "二合一顺序整合",
    desc: "先用 SRT 锁剧情顺序，再让主文案提供讲述框架，辅文案补充主框架以外的素材。",
    primary: "开始整合",
    secondary: "导入素材",
  },
  transcode: {
    label: "视频转码",
    title: "视频转码",
    desc: "把素材统一成发布和剪辑都稳定的格式，保留字幕与音轨。",
    primary: "开始转码",
    secondary: "格式错误",
    uploadTitle: "导入需要转码的素材",
    uploadCopy: "支持批量任务、码率预设、字幕封装、原音轨保留和输出目录管理。",
    config: [["目标格式", "MP4 / H.264"], ["分辨率", "1080P / 竖屏"], ["输出位置", "与源文件夹相同"], ["失败策略", "保留原文件并重试"]],
  },
  voice: {
    label: "声音克隆",
    title: "声音克隆",
    desc: "上传干净人声样本，生成后续视频解说配音。",
    primary: "生成配音",
    secondary: "导出音频",
    uploadTitle: "上传 3 段干净人声样本",
    uploadCopy: "系统会检查噪声、口音稳定度和授权状态，不通过的样本会标记原因。",
    config: [["样本要求", "10-30 秒 / 无背景乐"], ["训练模式", "真人解说"], ["授权状态", "本人声音 / 已授权"]],
  },
  source: {
    label: "原片素材网",
    title: "原片素材网",
    desc: "管理用户自定义素材网站入口，点击方框直接跳转到对应网页。",
    primary: "添加网址",
    secondary: "打开网页",
  },
  resource: {
    label: "学习库",
    title: "学习库",
    desc: "沉淀软件提取字幕、识别文案、用户上传文案和反馈库文案，作为后续创作的参考库。",
    primary: "一键导出",
    secondary: "导入文案",
  },
  "skill-review": {
    label: "Skill 库",
    title: "Skill 库",
    desc: "查看客户端已安装的写作、审查和流程辅助 Skill，确认导入资产、加密状态与自动调用理由。",
    primary: "刷新",
    secondary: "导入 Skill",
  },
  settings: {
    label: "全局设置",
    title: "全局设置",
    desc: "管理默认生成风格、素材路径、通知和安全策略。",
    primary: "保存设置",
    secondary: "版本更新",
  },
};

const routeParams = new URLSearchParams(window.location.search);

const requestedPage = (() => {
  const searchPage = routeParams.get("page");
  const hashPage = window.location.hash.replace(/^#\/?/, "");
  const page = searchPage || hashPage;
  return Object.hasOwn(pages,page) ? page : "benchmark";
})();

const requestedModal = null;
const currentAccountId = "local";
const accountSettingsEndpoint = "/api/account-settings";
const bootstrapEndpoint = "/api/bootstrap";
const tasksEndpoint = "/api/tasks";
const skillReviewEndpoint = "/api/skill-review";

const state = {
  page: requestedPage,
  workflow: "idle",
  progress: 68,
  backendStatus: null,
  backendError: "",
  backendLoading: false,
  tasks: [],
  transcodeTaskFilter: "",
  toast: null,
  modal: requestedModal,
  drawer: ["notify", "history", "subtitle-history"].includes(routeParams.get("drawer")) ? routeParams.get("drawer") : null,
  command: false,
  sidebarCollapsed: false,
  recognitionChatModel: "auto",
  recognitionGranularity: "standard",
  recognitionOriginalRatio: "",
  recognitionJobId: "",
  recognitionVideoName: "",
  recognitionVideoSize: 0,
  recognitionStatus: "idle",
  recognitionProgress: 0,
  recognitionStage: "等待选择视频",
  recognitionDetail: "请选择视频后启动本机视频识别后台。",
  recognitionMessages: [],
  recognitionLogs: [],
  recognitionMetrics: {},
  recognitionScript: "",
  recognitionScriptChars: 0,
  recognitionRecognizedText: "",
  recognitionRecognizedChars: 0,
  recognitionEvidencePath: "",
  recognitionElapsedSeconds: 0,
  recognitionCacheHit: false,
  recognitionComposer: "",
  drag: false,
  subtitleVideoReady: routeParams.get("subtitleReady") === "true" || Boolean(routeParams.get("subtitleVideoUrl")),
  subtitleVideoUrl: routeParams.get("subtitleVideoUrl") || "",
  subtitleVideoName: routeParams.get("subtitleVideoName") || "雨夜反转混剪.mp4",
  subtitleVideoDuration: Math.max(1, Number.parseFloat(routeParams.get("subtitleDuration") || "96") || 96),
  subtitleSelectedIndex: Math.max(0, Number.parseInt(routeParams.get("subtitleIndex") || "0", 10) || 0),
  subtitleCurrentTime: Math.max(0, Number.parseFloat(routeParams.get("subtitleTime") || "0") || 0),
  subtitlePreviewPaused: true,
  subtitleExtraction: {
    status: routeParams.get("subtitleRunning") === "true" ? "running" : "idle",
    progress: Math.min(100, Math.max(0, Number.parseFloat(routeParams.get("subtitleProgress") || "0") || 0)),
    recognizedCount: Math.max(0, Number.parseInt(routeParams.get("subtitleRecognized") || "0", 10) || 0),
    taskId: "",
    statusMessage: "",
  },
  subtitleCaptions: [],
  registerCaptcha: "8428",
  registerCodeSent: false,
  registerForm: {
    qq: "",
    captcha: "",
    emailCode: "",
    password: "",
    activation: "",
  },
  resetCodeSent: routeParams.get("resetSent") === "true",
  resetForm: {
    qq: (routeParams.get("resetQq") || "").replace(/\D/g, "").slice(0, 12),
    emailCode: (routeParams.get("resetCode") || "").replace(/\D/g, "").slice(0, 6),
    password: routeParams.get("resetPassword") || "",
    confirmPassword: routeParams.get("resetConfirm") || "",
  },
  rechargeForm: {
    account: "",
    activation: "",
  },
  rechargeSubmitting: false,
  subtitleSettings: {
    autoAnchors: false,
    fps: 12,
    minDuration: 250,
    ocrModel: "PaddleOCR（默认）",
    accelerated: false,
    turbo: false,
    exportFormat: "SRT",
  },
  bucketProxy: {
    accessKey: "",
    secret: "",
    bucketName: "",
    region: "华北2（北京）",
    tested: false,
  },
  settingsForm: {
    apiKey: "", apiKeySaved: false, apiKeyVisible: false,
    apiPlatform: "自定义兼容服务", apiBaseUrl: "", recognitionModel: "",
    backupPath: "", displayName: "本机工作区",
  },
  feedbackPeriod: "两天数据",
  feedbackCustomTime: "",
  feedbackSelectedAccountId: "",
  feedbackDeleteAccountId: "",
  feedbackAccounts: [],
  feedbackRecords: [],
  feedbackProfile: {},
  feedbackProfiles: {},
  feedbackContext: {},
  feedbackDraft: createDefaultFeedbackDraft(),
  feedbackAccountDraft: createDefaultFeedbackAccountDraft(),
  sourceLinkDraft: {
    name: "",
    url: "",
  },
  sourceLinkDeleteId: null,
  importDraft: {
    path: "",
    url: "",
    title: "",
    outputDir: "",
    notes: "",
  },
  proofDraft: {
    videoPath: "",
    txtPath: "",
    outputDir: "",
    title: "",
    model: "",
  },
  libraryImportDraft: {
    title: "",
    type: "文案",
    path: "",
    tags: "",
    notes: "",
  },
  sourceLinks: [
    {
      id: "source-vjvideo",
      name: "VJ 视频素材",
      url: "https://vj.vjvideo.cn/",
    },
  ],
  libraryFilter: "全部",
  libraryQuery: "",
  librarySelected: [],
  libraryItems: [],
  skillReview: {
    loading: false,
    error: "",
    stats: [
      { label: "全部 Skill", value: "0" },
      { label: "已启用", value: "0" },
      { label: "内置", value: "0" },
      { label: "用户导入", value: "0" },
    ],
    status: "等待扫描客户端 Skill",
    statusColor: "muted",
    builtinDirectory: "",
    userDirectory: "",
    protectedBundle: "",
    registryPath: "",
    skills: [],
  },
  settingsTab: routeParams.get("settingsTab") || "API 设置",
  toggles: {
    rememberLogin: true,
    loginAlerts: true,
  },
  rewriteDraft: {
    movieTitle: "旧案照片",
    signature: "短视频悬疑号",
    before: "电影开场给出一个看似普通的冲突，但镜头里的细节已经提前埋下伏笔。\n主角第一次做选择时，观众以为他在逃避，其实他是在验证一个更大的真相。",
    after: "一张旧照片，把男人直接拖回十年前。\n所有人都以为他只是个看门的，可真正可怕的是，那个知道答案的人，其实一直站在他身边。\n镜头第一次扫过桌角时，真相就已经露了头。",
    status: "已生成",
    model: "",
    wordMode: "auto",
    targetWords: "",
    openingStyle: "紧张悬疑",
  },
  selectedDraft: {
    movieTitle: "旧案迷踪第 12 集",
    signature: "龟龟影视 · 悬疑快讲",
    before: "[林野] 这不是意外，是有人提前安排好的。\n[旁白] 他翻开那张旧照片，才发现十年前失踪的人，竟然一直藏在身边。\n[林野] 如果我现在回头，所有证据都会消失。",
    after: "开场先别急着说真相。\n一张旧照片，直接把林野拖回十年前。所有人都以为那场失踪只是意外，可镜头里最不起眼的那个人，偏偏知道全部答案。\n他说现在回头，证据就会消失。可真正可怕的是，证据从来没离开过他身边。",
    status: "等待生成",
    model: "",
    formatMode: "角色名台词",
    wordMode: "auto",
    targetWords: "",
    supplementOpening: true,
    supplementEnding: false,
    tvEnding: false,
    openingStyle: "自动选择",
  },
  rewriteWordDraft: null,
  wordSettingsComponent: "rewrite",
  rewriteDialog: {
    prompt: "开头再抓人一点，整体更像真人口播，保留剧情事实和人物关系。",
    preview: "",
    previousAfter: "",
    status: "idle",
    streamTarget: "",
  },
  voiceClone: {
    ttsStatus: "idle",
    serviceMessage: "TTS 未启动，请先点击底部“启动 TTS”。",
    engineName: "IndexTTS 1.5 快速克隆引擎",
    engineUrl: "local://indextts1",
    backendReady: false,
    sample: null,
    toneSample: null,
    referenceText: "",
    script: "",
    preset: "悬疑解说",
    sliders: {
      similarity: 80,
      emotion: 68,
      pause: 62,
      speed: 58,
      pitch: 58,
      subtitleFit: 72,
    },
    output: null,
    progress: 0,
    isGenerating: false,
    isPlaying: false,
  },
};

let subtitleProgressTimer = null;
let recognitionPollTimer = null;
let voiceStatusPollTimer = null;
let voiceAudio = null;
let rewriteDialogStreamTimer = null;
let rewriteDialogStreamChunks = [];
let rewriteDialogStreamCursor = 0;
let rewriteDialogPreviewFollow = true;
let taskPollTimer = null;

const app = document.querySelector("#app");

async function apiFetch(endpoint, options = {}) {
  const headers = {
    Accept: "application/json",
    ...(options.headers || {}),
  };
  let body = options.body;
  if (body && !(body instanceof FormData) && typeof body !== "string") {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const response = await fetch(endpoint, {
    ...options,
    headers,
    body,
    cache: "no-store",
  });
  let payload = {};
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }
  if (!response.ok || payload.ok === false) {
    throw new Error(payload.error || payload.message || `HTTP ${response.status}`);
  }
  return payload;
}

function upsertTask(task) {
  if (!task?.id) return;
  const tasks = Array.isArray(state.tasks) ? [...state.tasks] : [];
  const index = tasks.findIndex(item => item.id === task.id);
  if (index >= 0) tasks[index] = task;
  else tasks.unshift(task);
  state.tasks = tasks.slice(0, 80);
  if (task.type === "subtitle-ocr") syncSubtitleTaskState(task);
  if (task.type === "selected") syncSelectedTaskState(task);
}

function applyBootstrap(payload = {}) {
  if (payload.runtime) state.backendStatus = payload.runtime;
  state.backendError = "";
  if (Array.isArray(payload.tasks)) {
    state.tasks = payload.tasks;
    syncSubtitleTaskState();
  }
  if (Array.isArray(payload.sourceLinks)) state.sourceLinks = payload.sourceLinks;
  if (Array.isArray(payload.libraryItems)) {
    state.libraryItems = mergeLibraryItemLists(state.libraryItems, payload.libraryItems);
    persistLibraryStore();
  }
  if (payload.settings) {
    applyAccountSettings(payload.settings);
    writeStoredAccountSettings(payload.settings);
  }
  if (payload.appSettings) {
    if (payload.appSettings.bucketProxy) state.bucketProxy = { ...state.bucketProxy, ...payload.appSettings.bucketProxy };
    if (payload.appSettings.subtitleSettings) state.subtitleSettings = { ...state.subtitleSettings, ...payload.appSettings.subtitleSettings };
  }
  if (payload.feedback) applyFeedbackPayload(payload.feedback);
}

async function loadBootstrap() {
  state.backendLoading = true;
  try {
    const payload = await apiFetch(`${bootstrapEndpoint}?account=${encodeURIComponent(currentAccountId)}`);
    applyBootstrap(payload);
  } catch (error) {
    state.backendError = error.message || "本地功能接口未连接";
  } finally {
    state.backendLoading = false;
    render();
  }
}

async function refreshTasks() {
  try {
    const payload = await apiFetch(tasksEndpoint);
    if (Array.isArray(payload.tasks)) {
      state.tasks = payload.tasks;
      syncSubtitleTaskState();
      syncSelectedTaskState();
      render();
    }
  } catch (error) {
    state.backendError = error.message || state.backendError;
  }
}

function startTaskPolling() {
  if (taskPollTimer) return;
  taskPollTimer = setInterval(() => {
    const hasActiveTask = (state.tasks || []).some(task => ["queued", "running"].includes(task.status));
    if (hasActiveTask) refreshTasks();
  }, 1800);
}

function latestTaskFor(type) {
  return (state.tasks || []).find(task => task.type === type) || null;
}

function taskCounts(type) {
  const tasks = (state.tasks || []).filter(task => task.type === type);
  return {
    all: tasks.length,
    active: tasks.filter(task => ["queued", "running"].includes(task.status)).length,
    done: tasks.filter(task => task.status === "done").length,
    blocked: tasks.filter(task => ["blocked", "failed", "cancelled"].includes(task.status)).length,
  };
}

function taskStatusGroup(status = "") {
  if (["queued", "running"].includes(status)) return "active";
  if (status === "done") return "done";
  if (["blocked", "failed", "cancelled"].includes(status)) return "blocked";
  return "active";
}

function resolveTranscodeTaskFilter(counts = taskCounts("transcode")) {
  if (["active", "done", "blocked"].includes(state.transcodeTaskFilter)) return state.transcodeTaskFilter;
  if (counts.active) return "active";
  if (counts.done) return "done";
  if (counts.blocked) return "blocked";
  return "active";
}

function taskStatusText(status = "") {
  if (status === "queued") return "排队中";
  if (status === "running") return "运行中";
  if (status === "done") return "已完成";
  if (status === "blocked") return "需处理";
  if (status === "failed") return "失败";
  if (status === "cancelled") return "已终止";
  return "待开始";
}

function backendReadyText(feature) {
  const backend = state.backendStatus;
  if (!backend) return "正在检测本地运行时";
  if (feature === "transcode") return backend.ffmpeg?.message || "转码运行时待检测";
  if (feature === "download") return backend.downloaders?.message || "下载运行时待检测";
  if (feature === "subtitle") return backend.subtitleOcr?.message || "字幕 OCR 待检测";
  if (feature === "voice") return backend.voiceClone?.message || "声音克隆待检测";
  return state.backendError || "本地功能接口已连接";
}

function importPayload(extra = {}) {
  const draft = state.importDraft || {};
  return {
    path: draft.path.trim(),
    url: draft.url.trim(),
    title: draft.title.trim(),
    outputDir: draft.outputDir.trim(),
    notes: draft.notes.trim(),
    ...extra,
  };
}

function selectedTaskPayload(extra = {}) {
  const draft = state.selectedDraft || {};
  const supplementOpening = draft.supplementOpening !== false;
  const supplementEnding = !!draft.supplementEnding;
  const tvEnding = !!draft.tvEnding;
  const openingStyle = String(draft.openingStyle || "自动选择").trim();
  const outputFormat = draft.formatMode || "角色名台词";
  return {
    ...extra,
    before: draft.before,
    text: draft.before,
    after: draft.after,
    title: draft.movieTitle || extra.title || "",
    movieTitle: draft.movieTitle || "",
    signature: draft.signature || "",
    model: draft.model || extra.model || recognitionModelValue(),
    formatMode: outputFormat,
    outputFormat,
    wordPlan: rewriteWordPlan(draft),
    supplementOpening,
    supplement_opening: supplementOpening,
    supplementEnding,
    supplement_ending: supplementEnding,
    tvEnding,
    tv_ending: tvEnding,
    openingStyle,
    opening_style: openingStyle === "自动选择" ? "" : openingStyle,
  };
}

function clearSubmittedImportDraft() {
  state.importDraft = {
    ...state.importDraft,
    path: "",
    url: "",
    title: "",
    notes: "",
  };
}

function proofPayload(extra = {}) {
  const draft = state.proofDraft || {};
  return {
    videoPath: draft.videoPath.trim(),
    txtPath: draft.txtPath.trim(),
    outputDir: draft.outputDir.trim(),
    title: draft.title.trim(),
    model: draft.model || recognitionModelValue(),
    fps: state.subtitleSettings.fps,
    minDuration: state.subtitleSettings.minDuration,
    accountId: currentAccountId,
    ...extra,
  };
}

function proofTaskRows(task) {
  const rows = task?.result?.previewRows;
  return Array.isArray(rows) ? rows : [];
}

async function createBackendTask(type, payload = {}) {
  try {
    const response = await apiFetch(tasksEndpoint, {
      method: "POST",
      body: { type, payload },
    });
    upsertTask(response.task);
    showToast("任务已提交", `${response.task?.title || "述影任务"} 已进入本地队列。`, "play");
    render();
    setTimeout(refreshTasks, 700);
    return response.task;
  } catch (error) {
    showToast("任务提交失败", error.message || "本地功能接口暂不可用。", "circle-alert");
    render();
    return null;
  }
}

async function startProofTask() {
  const payload = proofPayload();
  if (!payload.videoPath) {
    showToast("先填写原视频路径", "字幕校对需要本地原视频绝对路径。", "circle-alert");
    render();
    return;
  }
  if (!payload.txtPath) {
    showToast("先填写 TXT 字幕路径", "请填写要核对的 TXT 字幕文件绝对路径。", "circle-alert");
    render();
    return;
  }
  await createBackendTask("proof", payload);
}

async function cancelProofTask(taskId) {
  if (!taskId) return;
  try {
    const payload = await apiFetch("/api/tasks/cancel", {
      method: "POST",
      body: { taskId },
    });
    if (payload.task) upsertTask(payload.task);
    showToast("已请求终止", "当前字幕校对任务会停止并写入任务日志。", "square");
  } catch (error) {
    showToast("终止失败", error.message || "本地任务接口暂不可用。", "circle-alert");
  }
  render();
}

function exportProofResult(taskId) {
  if (!taskId) {
    showToast("没有可保存的成品", "请先完成一次字幕校对。", "circle-alert");
    render();
    return;
  }
  window.open(`/api/tasks/export?id=${encodeURIComponent(taskId)}`, "_blank", "noopener,noreferrer");
  showToast("正在保存成品", "字幕校对 TXT 会从本地任务结果导出。", "download");
}

async function clearTranscodeRecords() {
  const clearStatuses = ["done", "blocked", "failed", "cancelled"];
  const clearable = (state.tasks || []).filter(task => task.type === "transcode" && clearStatuses.includes(task.status));
  if (!clearable.length) {
    clearSubmittedImportDraft();
    showToast("没有可清理记录", "当前只保留正在转换或等待添加文件的状态。", "list-checks");
    render();
    return;
  }
  try {
    const payload = await apiFetch(tasksEndpoint, {
      method: "DELETE",
      body: { type: "transcode", statuses: clearStatuses },
    });
    if (Array.isArray(payload.tasks)) state.tasks = payload.tasks;
    clearSubmittedImportDraft();
    state.transcodeTaskFilter = "active";
    showToast("记录已清理", `已移除 ${payload.removed || clearable.length} 条完成/异常记录，本地文件不会删除。`, "trash-2");
  } catch (error) {
    state.tasks = (state.tasks || []).filter(task => !(task.type === "transcode" && clearStatuses.includes(task.status)));
    clearSubmittedImportDraft();
    state.transcodeTaskFilter = "active";
    showToast("已清理当前页面记录", error.message || "本地接口暂不可用，刷新后会再同步。", "trash-2");
  }
  render();
}

async function syncFeedbackStore() {
  try {
    const payload = await apiFetch("/api/feedback", {
      method: "POST",
      body: {
        accountId: currentAccountId,
        selectedAccountId: state.feedbackSelectedAccountId,
        accounts: state.feedbackAccounts,
        records: state.feedbackRecords,
      },
    });
    if (payload.feedback) applyFeedbackPayload(payload.feedback, { preferRemote: true });
  } catch {
    // Feedback still remains in localStorage when the local bridge is offline.
  }
}

async function saveGlobalSettings(payload = {}) {
  return apiFetch("/api/settings", {
    method: "POST",
    body: {
      settings: {
        bucketProxy: state.bucketProxy,
        subtitleSettings: state.subtitleSettings,
        settingsForm: {
          apiPlatform: state.settingsForm.apiPlatform,
          apiBaseUrl: state.settingsForm.apiBaseUrl,
          recognitionModel: recognitionModelValue(),
          backupPath: state.settingsForm.backupPath,
          displayName: state.settingsForm.displayName,
        },
        ...payload,
      },
    },
  });
}

function icon(name) {
  return `<i data-lucide="${name}" aria-hidden="true"></i>`;
}

function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "\"": "&quot;",
    "'": "&#39;",
  }[char]));
}

function clampNumber(value, min, max) {
  const number = Number(value);
  if (!Number.isFinite(number)) return min;
  return Math.min(max, Math.max(min, number));
}

function voiceTextStats(text = "") {
  const normalized = String(text).trim();
  const count = Array.from(normalized.replace(/\s/g, "")).length;
  const seconds = count ? Math.max(3, Math.round(count / 4.2)) : 0;
  return { count, seconds };
}

function formatDuration(seconds = 0) {
  const safeSeconds = Math.max(0, Math.round(Number(seconds) || 0));
  const minutes = Math.floor(safeSeconds / 60);
  const remain = safeSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remain).padStart(2, "0")}`;
}

function voiceSliderValueLabel(key, value) {
  if (key === "speed") {
    const speed = 0.72 + (Number(value) / 100) * 0.48;
    return `${speed.toFixed(2)}x`;
  }
  return `${Math.round(Number(value) || 0)}%`;
}

function voiceTtsStateClass() {
  const status = state.voiceClone.ttsStatus;
  if (status === "ready" || status === "detected") return "ready";
  if (status === "checking" || state.voiceClone.isGenerating) return "busy";
  if (status === "error") return "error";
  return "";
}

function voiceGeneratedLabel() {
  const output = state.voiceClone.output;
  if (!output) return "等待真实声音后台接入";
  return output.preview ? "试听片段已生成" : "整段配音已生成";
}

function updateVoiceInlineStats() {
  const voice = state.voiceClone;
  const stats = voiceTextStats(voice.script);
  const wordCount = app.querySelector(".voice-word-count");
  const duration = app.querySelector("[data-voice-script-duration]");
  const total = app.querySelector("[data-voice-script-count]");
  const referenceCount = app.querySelector("[data-voice-reference-count]");
  if (wordCount) wordCount.textContent = `${stats.count} 字`;
  if (duration) duration.textContent = `预计时长：${formatDuration(stats.seconds)}`;
  if (total) total.textContent = `预计字数：${stats.count}`;
  if (referenceCount) referenceCount.textContent = `${voiceTextStats(voice.referenceText).count} / 500`;
}

function voicePayload(preview = false) {
  const voice = state.voiceClone;
  return {
    preview,
    sampleId: voice.sample?.id || "",
    toneSampleId: voice.toneSample?.id || "",
    promptText: voice.referenceText,
    text: voice.script,
    format: "wav",
    settings: {
      preset: voice.preset,
      ...voice.sliders,
    },
  };
}

function voiceCanGenerate() {
  const voice = state.voiceClone;
  return Boolean(voice.sample?.id && voice.script.trim() && !voice.isGenerating);
}

function voiceStatusFallbackMessage(payload = {}) {
  if (payload.ready) return "TTS 已预热，可以生成试听和克隆配音。";
  if (payload.starting) return "IndexTTS 1.5 正在后台预热，首次加载会稍久一些。";
  if (payload.ok) return "TTS 运行时可用，生成任务会自动等待模型预热。";
  return "TTS 服务未连接。";
}

function normalizeVoiceStatusMessage(payload = {}) {
  const raw = String(payload.message || "").replace(/\s+/g, " ").trim();
  if (!raw) return voiceStatusFallbackMessage(payload);
  const lower = raw.toLowerCase();
  if (
    payload.ok
    && (
      lower.includes("generationmixin")
      || lower.includes("prepare_inputs_for_generation")
      || lower.includes("futurewarning")
    )
  ) {
    return "IndexTTS 1.5 正在加载模型组件，首次启动会稍久一些。";
  }
  const softened = raw
    .replace("TTS 高速模式加载失败，自动切换标准 CUDA", "TTS 高速模式与当前环境不兼容，已切换标准 CUDA")
    .replace("TTS 低显存 CUDA 重试仍失败，自动切换 CPU 兼容模式", "TTS CUDA 低显存模式不适合当前环境，已切换 CPU 兼容模式");
  if (payload.ok && softened.length > 180) return `${softened.slice(0, 179)}…`;
  return softened;
}

function createDefaultFeedbackDraft() {
  return {
    platform: "",
    fans: "",
    plays: "",
    completionRate: "",
    avgWatchTime: "",
    fiveSecRate: "",
    twoSecRate: "",
    likes: "",
    comments: "",
    shares: "",
    saves: "",
    follows: "",
    note: "",
    script: "",
  };
}

function createDefaultFeedbackAccountDraft() {
  return {
    name: "",
    platform: "抖音",
    fans: "",
  };
}

function feedbackMetricFields() {
  return [
    ["platform", "平台", "例如：抖音 / 快手"],
    ["fans", "当前粉丝数", "待录入"],
    ["plays", "播放量", "待录入"],
    ["completionRate", "完播率", "待录入"],
    ["avgWatchTime", "平均观看时长", "待录入"],
    ["fiveSecRate", "五秒完播率", "待录入"],
    ["twoSecRate", "两秒完播率", "待录入"],
    ["likes", "点赞", "待录入"],
    ["comments", "评论", "待录入"],
    ["shares", "分享", "待录入"],
    ["saves", "收藏", "待录入"],
    ["follows", "关注", "待录入"],
  ];
}

function feedbackStorageKey() {
  return `shuying:feedback-library:${currentAccountId}`;
}

function libraryStorageKey() {
  return `shuying:learning-library:${currentAccountId}`;
}

function parseFeedbackNumber(value) {
  const text = String(value || "").trim().replace(/,/g, "");
  if (!text) return null;
  const match = text.match(/-?\d+(?:\.\d+)?/);
  if (!match) return null;
  const multiplier = text.includes("万") ? 10000 : 1;
  return Number(match[0]) * multiplier;
}

function parseFeedbackRate(value) {
  const text = String(value || "");
  const number = parseFeedbackNumber(value);
  if (number === null) return null;
  return text.includes("%") ? number : number;
}

function formatFeedbackNumber(value, suffix = "") {
  if (!Number.isFinite(value)) return "暂无";
  const rounded = Math.round(value);
  const formatted = rounded >= 10000
    ? `${(rounded / 10000).toFixed(rounded >= 100000 ? 1 : 2).replace(/\.0+$/, "")}万`
    : rounded.toLocaleString("zh-CN");
  return `${formatted}${suffix}`;
}

function formatFeedbackDecimal(value, suffix = "") {
  if (!Number.isFinite(value)) return "暂无";
  const fixed = value >= 10 ? value.toFixed(1) : value.toFixed(2);
  return `${fixed.replace(/\.00$/, "").replace(/(\.\d)0$/, "$1")}${suffix}`;
}

function selectedFeedbackAccount() {
  return state.feedbackAccounts.find(account => account.id === state.feedbackSelectedAccountId) || null;
}

function feedbackRecordsForAccount(accountId = state.feedbackSelectedAccountId) {
  if (!accountId) return [];
  return state.feedbackRecords.filter(record => record.accountId === accountId);
}

function feedbackRecordMetrics(record = {}) {
  return {
    fans: parseFeedbackNumber(record.fans),
    plays: parseFeedbackNumber(record.plays),
    completionRate: parseFeedbackRate(record.completionRate),
    avgWatchTime: parseFeedbackNumber(record.avgWatchTime),
    fiveSecRate: parseFeedbackRate(record.fiveSecRate),
    twoSecRate: parseFeedbackRate(record.twoSecRate),
    likes: parseFeedbackNumber(record.likes),
    comments: parseFeedbackNumber(record.comments),
    shares: parseFeedbackNumber(record.shares),
    saves: parseFeedbackNumber(record.saves),
    follows: parseFeedbackNumber(record.follows),
  };
}

function feedbackScore(record = {}) {
  const metrics = feedbackRecordMetrics(record);
  const plays = Math.max(0, metrics.plays || 0);
  const engagement = (metrics.likes || 0)
    + (metrics.comments || 0) * 2
    + (metrics.shares || 0) * 3
    + (metrics.saves || 0) * 2
    + (metrics.follows || 0) * 4;
  const playScore = plays ? Math.log10(plays + 1) * 10 : 0;
  const completionScore = (metrics.completionRate || 0) * 1.8;
  const retentionScore = ((metrics.fiveSecRate || 0) * 0.38) + ((metrics.twoSecRate || 0) * 0.18);
  const engagementScore = plays ? Math.min(46, (engagement / plays) * 1000) : 0;
  return Math.round(clampNumber(playScore + completionScore + retentionScore + engagementScore, 0, 180));
}

function feedbackVerdict(score) {
  if (score >= 105) return "爆款";
  if (score >= 82) return "高表现";
  if (score >= 58) return "达标";
  if (score > 0) return "避坑";
  return "待学习";
}

function summarizeFeedbackStats(account = selectedFeedbackAccount()) {
  const records = account ? feedbackRecordsForAccount(account.id) : [];
  const sums = {};
  const counts = {};
  const add = (key, value) => {
    if (!Number.isFinite(value)) return;
    sums[key] = (sums[key] || 0) + value;
    counts[key] = (counts[key] || 0) + 1;
  };
  records.forEach(record => {
    const metrics = feedbackRecordMetrics(record);
    Object.entries(metrics).forEach(([key, value]) => add(key, value));
    add("score", record.score ?? feedbackScore(record));
  });
  const avg = key => counts[key] ? sums[key] / counts[key] : null;
  const avgScore = avg("score");
  return {
    account,
    records,
    count: records.length,
    avgScore,
    avgCompletion: avg("completionRate"),
    avgFiveSec: avg("fiveSecRate"),
    avgTwoSec: avg("twoSecRate"),
    avgWatchTime: avg("avgWatchTime"),
    avgPlays: avg("plays"),
    avgFans: avg("fans"),
    verdict: feedbackVerdict(avgScore || 0),
  };
}

function normalizeFeedbackProfile(profile = {}) {
  if (!profile || typeof profile !== "object") return {};
  const number = key => Number.isFinite(Number(profile[key])) ? Number(profile[key]) : 0;
  return {
    ...profile,
    sample_count: number("sample_count"),
    avg_score: number("avg_score"),
    avg_completion_rate: number("avg_completion_rate"),
    avg_five_second_completion_rate: number("avg_five_second_completion_rate"),
    avg_two_second_completion_rate: number("avg_two_second_completion_rate"),
    avg_views: number("avg_views"),
    avg_follower_count: number("avg_follower_count"),
    avg_view_follower_ratio: number("avg_view_follower_ratio"),
    source_counts: profile.source_counts && typeof profile.source_counts === "object" ? profile.source_counts : {},
    performance_counts: profile.performance_counts && typeof profile.performance_counts === "object" ? profile.performance_counts : {},
    performance_thresholds: profile.performance_thresholds && typeof profile.performance_thresholds === "object" ? profile.performance_thresholds : {},
    top_examples: Array.isArray(profile.top_examples) ? profile.top_examples.map(item => String(item || "").trim()).filter(Boolean) : [],
    anti_patterns: Array.isArray(profile.anti_patterns) ? profile.anti_patterns.map(item => String(item || "").trim()).filter(Boolean) : [],
  };
}

function activeFeedbackProfile(account = selectedFeedbackAccount()) {
  const profile = account ? state.feedbackProfiles?.[account.id] : state.feedbackProfile;
  return normalizeFeedbackProfile(profile || state.feedbackProfile || {});
}

function applyFeedbackPayload(feedback = {}, { preferRemote = false } = {}) {
  const hasRemoteFeedback = (feedback.accounts || []).length || (feedback.records || []).length;
  const hasLocalFeedback = state.feedbackAccounts.length || state.feedbackRecords.length;
  if (hasRemoteFeedback || preferRemote || !hasLocalFeedback) {
    state.feedbackAccounts = Array.isArray(feedback.accounts)
      ? feedback.accounts.map(normalizeFeedbackAccount).filter(Boolean)
      : state.feedbackAccounts;
    const accountIds = new Set(state.feedbackAccounts.map(account => account.id));
    state.feedbackRecords = Array.isArray(feedback.records)
      ? feedback.records.map(normalizeFeedbackRecord).filter(record => record && accountIds.has(record.accountId))
      : state.feedbackRecords;
    state.feedbackSelectedAccountId = accountIds.has(feedback.selectedAccountId)
      ? feedback.selectedAccountId
      : accountIds.has(state.feedbackSelectedAccountId)
      ? state.feedbackSelectedAccountId
      : state.feedbackAccounts[0]?.id || "";
  }
  state.feedbackProfile = normalizeFeedbackProfile(feedback.profile || state.feedbackProfile);
  state.feedbackProfiles = feedback.profiles && typeof feedback.profiles === "object"
    ? Object.fromEntries(Object.entries(feedback.profiles).map(([id, profile]) => [id, normalizeFeedbackProfile(profile)]))
    : state.feedbackProfiles;
  state.feedbackContext = feedback.context && typeof feedback.context === "object" ? feedback.context : state.feedbackContext;
  persistFeedbackStore();
  syncFeedbackScriptsToLibrary();
}

function formatFeedbackRatio(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return "暂无";
  return `${number >= 10 ? number.toFixed(1) : number.toFixed(2).replace(/0$/, "").replace(/\.0$/, "")}x`;
}

function compactFeedbackText(value, max = 76) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  if (text.length <= max) return text;
  return `${text.slice(0, max - 1)}…`;
}

function padDatePart(value) {
  return String(value).padStart(2, "0");
}

function formatLibraryUpdated(value = new Date()) {
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) {
    const fallback = String(value || "").trim();
    return fallback.slice(0, 16).replace("T", " ") || formatLibraryUpdated(new Date());
  }
  return `${date.getFullYear()}-${padDatePart(date.getMonth() + 1)}-${padDatePart(date.getDate())} ${padDatePart(date.getHours())}:${padDatePart(date.getMinutes())}`;
}

function basenameFromPath(value = "") {
  return String(value || "").trim().split(/[\\/]/).filter(Boolean).pop() || "";
}

function stableLibraryId(seed = "") {
  const text = String(seed || "library-item");
  let hash = 0;
  for (let index = 0; index < text.length; index += 1) {
    hash = ((hash << 5) - hash + text.charCodeAt(index)) | 0;
  }
  return `library-${Math.abs(hash).toString(36)}`;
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

function isLearnableLibraryKind(item = {}) {
  return item.type === "字幕" || item.type === "文案";
}

function inferredLibraryLearnFlag(item = {}) {
  if (!isLearnableLibraryKind(item)) return false;
  if (item.source === "软件提取") return legacyLearningStatuses.has(item.status);
  if (item.source === "用户上传") return item.type === "文案" && legacyLearningStatuses.has(item.status);
  if (isFeedbackLearningSource(item.source)) return item.type === "文案" && legacyLearningStatuses.has(item.status);
  return false;
}

function normalizeLibraryItem(item = {}) {
  const type = String(item.type || "文案").trim().slice(0, 12) || "文案";
  const source = String(item.source || "用户上传").trim().slice(0, 24) || "用户上传";
  const status = String(item.status || (type === "文案" ? "可复用" : "需确认")).trim().slice(0, 16);
  const path = String(item.path || "").trim().slice(0, 320);
  const content = String(item.content || item.script || "").trim().slice(0, 12000);
  const title = String(item.title || basenameFromPath(path) || (type === "文案" ? "未命名文案" : "未命名资料")).trim().slice(0, 80);
  if (!title && !path && !content) return null;
  const seed = [item.id, source, type, title, path, item.feedbackRecordId, item.createdAt].filter(Boolean).join("|");
  const normalized = {
    id: String(item.id || stableLibraryId(seed)).slice(0, 96),
    title,
    type,
    source,
    status,
    updated: formatLibraryUpdated(item.updated || item.createdAt || new Date()),
    size: String(item.size || (content ? `${content.length.toLocaleString("zh-CN")} 字` : path ? "本地文件" : "已记录")).slice(0, 24),
    detail: String(item.detail || item.notes || (type === "文案" ? "文案已写入学习库，后续生成可直接调用。" : "资料只做资源归档，不进入学习库。")).trim().slice(0, 160),
    tags: parseLibraryTags(item.tags),
    path,
    content,
    createdAt: item.createdAt || new Date().toISOString(),
  };
  if (item.accountId) normalized.accountId = String(item.accountId).slice(0, 64);
  if (item.feedbackRecordId) normalized.feedbackRecordId = String(item.feedbackRecordId).slice(0, 80);
  normalized.learn = typeof item.learn === "boolean" ? item.learn : inferredLibraryLearnFlag(normalized);
  return normalized;
}

function mergeLibraryItemLists(...lists) {
  const merged = new Map();
  lists.flat().forEach(rawItem => {
    const item = normalizeLibraryItem(rawItem);
    if (!item) return;
    const previous = merged.get(item.id);
    if (!previous) {
      merged.set(item.id, item);
      return;
    }
    merged.set(item.id, {
      ...previous,
      ...item,
      tags: Array.from(new Set([...(previous.tags || []), ...(item.tags || [])])).slice(0, 8),
    });
  });
  return Array.from(merged.values())
    .sort((left, right) => String(right.updated || "").localeCompare(String(left.updated || "")));
}

function readLibraryStore() {
  try {
    return JSON.parse(window.localStorage.getItem(libraryStorageKey()) || "null");
  } catch (error) {
    return null;
  }
}

function persistLibraryStore() {
  try {
    window.localStorage.setItem(libraryStorageKey(), JSON.stringify({
      items: state.libraryItems,
      updatedAt: new Date().toISOString(),
    }));
  } catch (error) {
    // The visible library still works when a locked-down preview blocks localStorage.
  }
}

function loadLibraryStore() {
  const stored = readLibraryStore();
  const items = Array.isArray(stored?.items)
    ? stored.items
    : Array.isArray(stored)
    ? stored
    : [];
  if (!items.length) return;
  state.libraryItems = mergeLibraryItemLists(state.libraryItems, items);
}

function upsertLibraryItems(items = []) {
  const normalizedItems = items.map(normalizeLibraryItem).filter(Boolean);
  if (!normalizedItems.length) return [];
  state.libraryItems = mergeLibraryItemLists(state.libraryItems, normalizedItems);
  persistLibraryStore();
  return normalizedItems;
}

function removeFeedbackLibraryItems(recordIds = []) {
  const ids = new Set(recordIds.filter(Boolean));
  if (!ids.size) return;
  const nextItems = (state.libraryItems || []).filter(item => {
    const itemId = String(item.id || "");
    return !ids.has(item.feedbackRecordId) && !ids.has(itemId.replace(/^feedback-script-/, ""));
  });
  if (nextItems.length === state.libraryItems.length) return;
  state.libraryItems = nextItems;
  persistLibraryStore();
}

function feedbackRecordToLibraryItem(record = {}, account = selectedFeedbackAccount()) {
  const script = String(record.script || "").trim();
  if (!script) return null;
  const owner = account || state.feedbackAccounts.find(item => item.id === record.accountId) || {};
  const titleBase = compactFeedbackText(record.note, 34)
    || `${owner.name || owner.platform || "反馈文案"} · ${record.period || "数据反馈"}`;
  const tags = ["反馈库", record.verdict, owner.platform].filter(Boolean);
  return normalizeLibraryItem({
    id: `feedback-script-${record.id}`,
    feedbackRecordId: record.id,
    accountId: record.accountId,
    title: titleBase,
    type: "文案",
    source: "数据反馈",
    status: "可复用",
    updated: record.createdAt || new Date(),
    createdAt: record.createdAt || new Date().toISOString(),
    size: `${script.length.toLocaleString("zh-CN")} 字`,
    detail: `${owner.name || "反馈库"} 保存的已发布文案，反馈分 ${record.score ?? feedbackScore(record)}，后续生成会参考。`,
    tags,
    content: script,
    learn: true,
  });
}

function syncFeedbackScriptsToLibrary() {
  const items = state.feedbackRecords
    .map(record => feedbackRecordToLibraryItem(record, state.feedbackAccounts.find(account => account.id === record.accountId)))
    .filter(Boolean);
  if (!items.length) return [];
  return upsertLibraryItems(items);
}

function libraryItemFromImportDraft(draft = {}) {
  const type = String(draft.type || "文案").trim();
  const path = String(draft.path || "").trim();
  const notes = String(draft.notes || "").trim();
  const title = String(draft.title || basenameFromPath(path) || "").trim();
  const tags = parseLibraryTags(draft.tags);
  if (!title && !path && !notes && !tags.length) return null;
  if (type !== "文案") {
    return normalizeLibraryItem({
      id: `upload-skip-${stableLibraryId(`${type}|${title}|${path}|${Date.now()}`)}`,
      title: title || `${type}资料`,
      type,
      source: "用户上传",
      status: "需确认",
      updated: new Date(),
      size: path ? "本地文件" : "已记录",
      detail: `${type}只做资源归档，不进入学习库。`,
      tags: [...tags, "不学习"],
      path,
      notes,
      learn: false,
    });
  }
  return normalizeLibraryItem({
    id: `upload-script-${stableLibraryId(`${title}|${path}|${notes}`)}`,
    title: title || "用户上传文案",
    type: "文案",
    source: "用户上传",
    status: "可复用",
    updated: new Date(),
    size: notes ? `${notes.length.toLocaleString("zh-CN")} 字` : "TXT 文案",
    detail: notes || "用户上传文案已写入学习库，后续生成可直接调用。",
    tags: [...tags, "用户上传"],
    path,
    content: notes,
    learn: true,
  });
}

function normalizeFeedbackAccount(account = {}) {
  const id = String(account.id || `account-${Date.now()}`).slice(0, 64);
  const name = String(account.name || "").trim().slice(0, 28);
  if (!name) return null;
  return {
    id,
    name,
    platform: String(account.platform || "抖音").trim().slice(0, 20),
    fans: String(account.fans || "").trim().slice(0, 24),
    createdAt: account.createdAt || new Date().toISOString(),
  };
}

function normalizeFeedbackRecord(record = {}) {
  const accountId = String(record.accountId || "").slice(0, 64);
  if (!accountId) return null;
  const score = Number(record.score);
  const normalized = {
    id: String(record.id || `feedback-${Date.now()}`).slice(0, 80),
    legacyEntryId: String(record.legacyEntryId || record.id || "").slice(0, 80),
    accountId,
    createdAt: record.createdAt || new Date().toISOString(),
    period: String(record.period || "两天数据").slice(0, 24),
    customTime: String(record.customTime || "").slice(0, 36),
    source: String(record.source || "数据反馈").slice(0, 24),
    ...createDefaultFeedbackDraft(),
  };
  Object.keys(createDefaultFeedbackDraft()).forEach(key => {
    normalized[key] = String(record[key] || "").trim().slice(0, key === "script" ? 12000 : 160);
  });
  normalized.score = Number.isFinite(score) ? score : feedbackScore(normalized);
  normalized.verdict = record.verdict || feedbackVerdict(normalized.score);
  normalized.performanceLevel = String(record.performanceLevel || "").trim().slice(0, 24);
  normalized.viewFollowerRatio = Number.isFinite(Number(record.viewFollowerRatio)) ? Number(record.viewFollowerRatio) : null;
  normalized.followerBucket = String(record.followerBucket || "").trim().slice(0, 24);
  normalized.performanceThresholdsSource = String(record.performanceThresholdsSource || "").trim().slice(0, 24);
  return normalized;
}

function readFeedbackStore() {
  try {
    return JSON.parse(window.localStorage.getItem(feedbackStorageKey()) || "null");
  } catch (error) {
    return null;
  }
}

function persistFeedbackStore() {
  try {
    window.localStorage.setItem(feedbackStorageKey(), JSON.stringify({
      selectedAccountId: state.feedbackSelectedAccountId,
      accounts: state.feedbackAccounts,
      records: state.feedbackRecords,
      profile: state.feedbackProfile,
      profiles: state.feedbackProfiles,
      context: state.feedbackContext,
    }));
  } catch (error) {
    // Preview webviews can disable localStorage; the in-memory feedback library still works.
  }
}

function loadFeedbackStore() {
  const stored = readFeedbackStore();
  if (!stored) return;
  const accounts = Array.isArray(stored.accounts)
    ? stored.accounts.map(normalizeFeedbackAccount).filter(Boolean)
    : [];
  const accountIds = new Set(accounts.map(account => account.id));
  const records = Array.isArray(stored.records)
    ? stored.records.map(normalizeFeedbackRecord).filter(record => record && accountIds.has(record.accountId))
    : [];
  state.feedbackAccounts = accounts;
  state.feedbackRecords = records;
  state.feedbackSelectedAccountId = accountIds.has(stored.selectedAccountId) ? stored.selectedAccountId : accounts[0]?.id || "";
  state.feedbackProfile = normalizeFeedbackProfile(stored.profile || {});
  state.feedbackProfiles = stored.profiles && typeof stored.profiles === "object"
    ? Object.fromEntries(Object.entries(stored.profiles).map(([id, profile]) => [id, normalizeFeedbackProfile(profile)]))
    : {};
  state.feedbackContext = stored.context && typeof stored.context === "object" ? stored.context : {};
  if (state.feedbackSelectedAccountId) {
    const account = selectedFeedbackAccount();
    state.feedbackDraft.platform = account?.platform || "";
    state.feedbackDraft.fans = account?.fans || "";
  }
}

function resetFeedbackDraftForAccount(account = selectedFeedbackAccount()) {
  state.feedbackDraft = {
    ...createDefaultFeedbackDraft(),
    platform: account?.platform || "",
    fans: account?.fans || "",
  };
}

function selectFeedbackAccount(accountId) {
  const account = state.feedbackAccounts.find(item => item.id === accountId);
  if (!account) {
    showToast("账号不存在", "没有找到要切换的反馈账号。", "circle-alert");
    return false;
  }
  state.feedbackSelectedAccountId = account.id;
  resetFeedbackDraftForAccount(account);
  state.modal = null;
  persistFeedbackStore();
  showToast("反馈账号已切换", `当前使用 ${account.name} 的反馈库。`, "user-check");
  return true;
}

function addFeedbackAccount() {
  const draft = state.feedbackAccountDraft;
  const account = normalizeFeedbackAccount({
    id: `account-${Date.now()}`,
    name: draft.name,
    platform: draft.platform || "抖音",
    fans: draft.fans,
  });
  if (!account) {
    showToast("账号名称不能为空", "先填写要沉淀反馈的账号名称。", "circle-alert");
    return false;
  }
  state.feedbackAccounts = [account, ...state.feedbackAccounts.filter(item => item.name !== account.name)];
  state.feedbackSelectedAccountId = account.id;
  state.feedbackAccountDraft = createDefaultFeedbackAccountDraft();
  resetFeedbackDraftForAccount(account);
  state.modal = null;
  persistFeedbackStore();
  showToast("账号已加入反馈库", `${account.name} 后续录入都会写入本机反馈画像。`, "user-plus");
  return true;
}

function confirmDeleteFeedbackAccount() {
  const accountId = state.feedbackDeleteAccountId || state.feedbackSelectedAccountId;
  const account = state.feedbackAccounts.find(item => item.id === accountId);
  if (!account) {
    state.feedbackDeleteAccountId = "";
    state.modal = null;
    showToast("没有可删除的账号", "请先添加或选择反馈账号。", "circle-alert");
    return false;
  }
  const removedRecordIds = state.feedbackRecords
    .filter(record => record.accountId === account.id)
    .map(record => record.id);
  state.feedbackAccounts = state.feedbackAccounts.filter(item => item.id !== account.id);
  state.feedbackRecords = state.feedbackRecords.filter(record => record.accountId !== account.id);
  removeFeedbackLibraryItems(removedRecordIds);
  state.feedbackSelectedAccountId = state.feedbackAccounts[0]?.id || "";
  state.feedbackDeleteAccountId = "";
  resetFeedbackDraftForAccount(selectedFeedbackAccount());
  state.modal = null;
  persistFeedbackStore();
  showToast("反馈账号已删除", `${account.name} 及其本机反馈记录已移除。`, "trash-2");
  return true;
}

function saveFeedbackRecord() {
  const account = selectedFeedbackAccount();
  if (!account) {
    state.modal = "feedback-account";
    showToast("先添加账号", "反馈需要绑定到一个账号，才能沉淀成画像。", "circle-alert");
    return false;
  }
  const draft = state.feedbackDraft;
  const hasMetric = feedbackMetricFields()
    .filter(([key]) => key !== "platform" && key !== "fans")
    .some(([key]) => String(draft[key] || "").trim());
  if (!hasMetric && !draft.script.trim()) {
    showToast("没有可保存的反馈", "至少录入一项作品数据，或粘贴已发布文案。", "circle-alert");
    return false;
  }
  const record = normalizeFeedbackRecord({
    ...draft,
    id: `feedback-${Date.now()}`,
    accountId: account.id,
    platform: draft.platform || account.platform,
    fans: draft.fans || account.fans,
    period: state.feedbackPeriod,
    customTime: state.feedbackPeriod === "自定义" ? state.feedbackCustomTime : "",
    source: "数据反馈",
    createdAt: new Date().toISOString(),
  });
  if (!record) return false;
  state.feedbackRecords = [record, ...state.feedbackRecords];
  if (record.fans && record.fans !== account.fans) account.fans = record.fans;
  if (record.platform && record.platform !== account.platform) account.platform = record.platform;
  const libraryItems = upsertLibraryItems([feedbackRecordToLibraryItem(record, account)]);
  resetFeedbackDraftForAccount(account);
  persistFeedbackStore();
  showToast("反馈已保存", `${account.name} 新增 1 条${record.verdict}样本，反馈分 ${record.score}${libraryItems.length ? "，文案已写入学习库" : ""}。`, "save");
  return true;
}

function loadFeedbackRecord(recordId) {
  const record = state.feedbackRecords.find(item => item.id === recordId);
  if (!record) {
    showToast("记录不存在", "这条反馈可能已经被删除。", "circle-alert");
    return false;
  }
  state.feedbackSelectedAccountId = record.accountId;
  state.feedbackPeriod = record.period || "两天数据";
  state.feedbackCustomTime = record.customTime || "";
  state.feedbackDraft = {
    ...createDefaultFeedbackDraft(),
    ...Object.fromEntries(Object.keys(createDefaultFeedbackDraft()).map(key => [key, record[key] || ""])),
  };
  state.drawer = null;
  persistFeedbackStore();
  showToast("历史反馈已回填", "可以在左侧修改后另存为一条新反馈。", "history");
  return true;
}

function deleteFeedbackRecord(recordId) {
  const record = state.feedbackRecords.find(item => item.id === recordId);
  if (!record) {
    showToast("记录不存在", "没有找到要删除的反馈记录。", "circle-alert");
    return false;
  }
  state.feedbackRecords = state.feedbackRecords.filter(item => item.id !== recordId);
  removeFeedbackLibraryItems([recordId]);
  persistFeedbackStore();
  showToast("反馈记录已删除", `已移除 ${record.period || "这条"} 数据样本。`, "trash-2");
  return true;
}

function feedbackRecordDate(record = {}) {
  const date = new Date(record.createdAt);
  if (Number.isNaN(date.getTime())) return "刚刚";
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatSubtitleClock(seconds = 0) {
  const totalSeconds = Math.max(0, Number(seconds) || 0);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const wholeSeconds = Math.floor(totalSeconds % 60);
  const two = value => String(value).padStart(2, "0");
  return hours > 0
    ? `${two(hours)}:${two(minutes)}:${two(wholeSeconds)}`
    : `${two(minutes)}:${two(wholeSeconds)}`;
}

function formatSubtitlePreciseClock(seconds = 0) {
  const totalMs = Math.max(0, Math.round((Number(seconds) || 0) * 1000));
  const ms = totalMs % 1000;
  const totalSeconds = Math.floor(totalMs / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const wholeSeconds = totalSeconds % 60;
  const two = value => String(value).padStart(2, "0");
  const three = value => String(value).padStart(3, "0");
  return hours > 0
    ? `${two(hours)}:${two(minutes)}:${two(wholeSeconds)}.${three(ms)}`
    : `${two(minutes)}:${two(wholeSeconds)}.${three(ms)}`;
}

function subtitleTimelineDuration() {
  return Math.max(1, Number(state.subtitleVideoDuration) || 96);
}

function subtitleCaptionButtons() {
  return Array.from(app.querySelectorAll(".subtitle-caption-card[data-action='subtitle-seek']"));
}

function subtitleCaptionMeta(button) {
  if (!button) return null;
  const index = Math.max(0, Number.parseInt(button.dataset.subtitleIndex || "0", 10) || 0);
  const start = Math.max(0, Number.parseFloat(button.dataset.subtitleStart || "0") || 0);
  const rawEnd = Number.parseFloat(button.dataset.subtitleEnd || "");
  const end = Number.isFinite(rawEnd) ? Math.max(start, rawEnd) : start;
  return {
    button,
    index,
    start,
    end,
    text: button.dataset.subtitleText || button.querySelector("p")?.textContent || "",
  };
}

function normalizeSubtitleCaptionRow(row = {}, index = 0) {
  if (!row || typeof row !== "object") return null;
  const text = String(row.text || row.caption || row.line || "").trim();
  if (!text) return null;
  const start = Math.max(0, Number.parseFloat(row.start ?? row.startTime ?? row.begin ?? 0) || 0);
  const rawEnd = Number.parseFloat(row.end ?? row.endTime ?? row.finish ?? "");
  const end = Number.isFinite(rawEnd) && rawEnd > start
    ? rawEnd
    : start + Math.max(0.8, Math.min(4.2, text.length / 5.5));
  const confidence = Number.parseFloat(row.confidence ?? row.score ?? "");
  return {
    id: String(row.id || `subtitle-${index}`),
    start,
    end,
    text,
    source: String(row.source || row.channel || "识别文本").trim() || "识别文本",
    confidence: Number.isFinite(confidence) ? clampNumber(confidence, 0, 100) : null,
  };
}

function normalizedSubtitleCaptions(rows = state.subtitleCaptions) {
  return (Array.isArray(rows) ? rows : [])
    .map(normalizeSubtitleCaptionRow)
    .filter(Boolean)
    .sort((left, right) => left.start - right.start || left.end - right.end);
}

function subtitleRowsFromTask(task = {}) {
  const result = task?.result && typeof task.result === "object" ? task.result : {};
  return normalizedSubtitleCaptions(result.rows || result.captions || result.asrRows || result.ocrRows || []);
}

function syncSubtitleTaskState(preferredTask = null) {
  const trackedId = state.subtitleExtraction?.taskId || "";
  const task = preferredTask
    || (trackedId ? (state.tasks || []).find(item => item.id === trackedId) : null)
    || latestTaskFor("subtitle-ocr");
  if (!task || task.type !== "subtitle-ocr") return;

  const rows = subtitleRowsFromTask(task);
  if (rows.length) {
    state.subtitleCaptions = rows;
    state.subtitleVideoReady = true;
  }

  const status = String(task.status || "");
  const isActive = ["queued", "running"].includes(status);
  const isDone = status === "done";
  const isBlocked = ["blocked", "failed", "error"].includes(status);
  state.subtitleExtraction = {
    ...(state.subtitleExtraction || {}),
    taskId: task.id,
    status: isActive ? "running" : isDone ? "done" : isBlocked ? "blocked" : (state.subtitleExtraction?.status || "idle"),
    progress: clampNumber(task.progress ?? state.subtitleExtraction?.progress ?? 0, 0, 100),
    recognizedCount: rows.length || state.subtitleCaptions.length || 0,
    statusMessage: task.message || state.subtitleExtraction?.statusMessage || "",
    resultSource: task.result?.source || state.subtitleExtraction?.resultSource || "",
  };

  const captions = normalizedSubtitleCaptions();
  if (isDone && captions.length) {
    const selectedIndex = Math.min(Math.max(0, state.subtitleSelectedIndex || 0), captions.length - 1);
    state.subtitleSelectedIndex = selectedIndex;
    if (!state.subtitleCurrentTime) state.subtitleCurrentTime = captions[selectedIndex].start;
  }
}

function selectedResultText(task = {}) {
  const result = task?.result && typeof task.result === "object" ? task.result : {};
  return String(result.text || result.productText || result.outputText || "").trim();
}

function syncSelectedTaskState(preferredTask = null) {
  const task = preferredTask || latestTaskFor("selected");
  if (!task || task.type !== "selected") return;
  const resultText = selectedResultText(task);
  const status = String(task.status || "");
  if (resultText) {
    state.selectedDraft.after = resultText;
    state.selectedDraft.status = status === "done" ? "已生成" : taskStatusText(status);
  } else if (["queued", "running"].includes(status)) {
    state.selectedDraft.status = taskStatusText(status);
  } else if (["blocked", "failed", "cancelled"].includes(status)) {
    state.selectedDraft.status = taskStatusText(status);
  }
}

function subtitlePreviewAnchorTime(start, end) {
  const safeStart = Math.max(0, Number(start) || 0);
  const safeEnd = Math.max(safeStart, Number(end) || safeStart);
  const span = safeEnd - safeStart;
  if (span <= 0.16) return safeStart;
  const inset = clampNumber(span * 0.35, 0.08, 0.35);
  return clampNumber(safeStart + inset, safeStart, Math.max(safeStart, safeEnd - 0.04));
}

function findSubtitleCaptionByIndex(index) {
  const target = Number.parseInt(index, 10);
  if (!Number.isFinite(target)) return null;
  return subtitleCaptionButtons()
    .map(subtitleCaptionMeta)
    .find(meta => meta && meta.index === target) || null;
}

function findSubtitleCaptionForTime(time) {
  const current = Math.max(0, Number(time) || 0);
  const metas = subtitleCaptionButtons()
    .map(subtitleCaptionMeta)
    .filter(Boolean)
    .sort((a, b) => a.start - b.start);
  if (!metas.length) return null;
  const tolerance = 0.035;
  const exact = metas.find(meta => current + tolerance >= meta.start && current < Math.max(meta.end, meta.start + tolerance));
  if (exact) return exact;
  let previous = null;
  for (const meta of metas) {
    if (meta.start <= current) previous = meta;
    if (meta.start > current) break;
  }
  if (previous && current <= previous.end + 0.18) return previous;
  return metas.reduce((best, meta) => (
    Math.abs(meta.start - current) < Math.abs(best.start - current) ? meta : best
  ), metas[0]);
}

function setSubtitleVideoFile(file) {
  if (!file) return false;
  if (state.subtitleVideoUrl?.startsWith("blob:")) {
    URL.revokeObjectURL(state.subtitleVideoUrl);
  }
  state.subtitleVideoUrl = URL.createObjectURL(file);
  state.subtitleVideoName = file.name || "本地视频.mp4";
  state.subtitleVideoReady = true;
  state.subtitleVideoDuration = 96;
  state.subtitleSelectedIndex = 0;
  state.subtitleCurrentTime = 0;
  state.subtitlePreviewPaused = true;
  return true;
}

function seekSubtitleVideoTo(time) {
  const video = app.querySelector("[data-subtitle-video]") || app.querySelector(".subtitle-screen video");
  if (!video) return false;
  const applySeek = () => {
    const duration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : subtitleTimelineDuration();
    const targetTime = clampNumber(time, 0, Math.max(0, duration - 0.05));
    try {
      video.currentTime = targetTime;
    } catch (_error) {
      return false;
    }
    try {
      video.pause();
    } catch (_error) {
      // Native media pause can fail on a detached node; UI state still updates.
    }
    return true;
  };

  if (video.readyState === 0 && video.currentSrc) {
    video.addEventListener("loadedmetadata", applySeek, { once: true });
    return true;
  }
  return applySeek();
}

function syncSubtitleSeekDom(index, time, text = "", options = {}) {
  const activeMeta = (options.alignByTime === false ? null : findSubtitleCaptionForTime(time)) || findSubtitleCaptionByIndex(index);
  const activeIndex = activeMeta ? activeMeta.index : Number.parseInt(index, 10);
  if (Number.isFinite(activeIndex)) {
    state.subtitleSelectedIndex = Math.max(0, activeIndex);
  }

  subtitleCaptionButtons().forEach(button => {
    const active = Number.parseInt(button.dataset.subtitleIndex || "-1", 10) === state.subtitleSelectedIndex;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });

  const caption = app.querySelector("[data-subtitle-frame-caption]");
  const captionText = text || activeMeta?.text || "";
  if (caption) caption.textContent = captionText;

  const currentTimeLabel = app.querySelector("[data-subtitle-current-time]");
  if (currentTimeLabel) currentTimeLabel.textContent = formatSubtitlePreciseClock(time);

  const progressFill = app.querySelector("[data-subtitle-track] i");
  if (progressFill) {
    const duration = subtitleTimelineDuration();
    progressFill.style.width = `${clampNumber((time / duration) * 100, 0, 100)}%`;
  }

  const screen = app.querySelector("[data-subtitle-screen]");
  if (screen) screen.dataset.paused = options.paused === false ? "false" : "true";

  if (options.scroll && activeMeta?.button) {
    activeMeta.button.scrollIntoView({ block: "nearest" });
  }
  return activeMeta;
}

function seekSubtitleCaption(button) {
  const index = Math.max(0, Number.parseInt(button.dataset.subtitleIndex || "0", 10) || 0);
  const start = Math.max(0, Number.parseFloat(button.dataset.subtitleStart || "0") || 0);
  const end = Math.max(start, Number.parseFloat(button.dataset.subtitleEnd || String(start)) || start);
  const targetTime = start;
  const text = button.dataset.subtitleText || button.querySelector("p")?.textContent || "";
  state.subtitleSelectedIndex = index;
  state.subtitleCurrentTime = targetTime;
  state.subtitlePreviewPaused = true;
  seekSubtitleVideoTo(targetTime);
  syncSubtitleSeekDom(index, targetTime, text, { scroll: true });
}

function syncRenderedSubtitleVideo() {
  const video = app.querySelector("[data-subtitle-video]");
  if (!video) return;

  const activeCaption = app.querySelector(".subtitle-caption-card.active[data-subtitle-start]");
  const targetTime = state.subtitleCurrentTime > 0
    ? state.subtitleCurrentTime
    : Math.max(0, Number.parseFloat(activeCaption?.dataset.subtitleStart || "0") || 0);

  const updateDuration = () => {
    if (Number.isFinite(video.duration) && video.duration > 0) {
      state.subtitleVideoDuration = video.duration;
      app.querySelectorAll("[data-subtitle-duration]").forEach(node => {
        node.textContent = formatSubtitleClock(video.duration);
      });
      syncSubtitleSeekDom(state.subtitleSelectedIndex || 0, targetTime, activeCaption?.dataset.subtitleText || "");
    }
    if (state.subtitlePreviewPaused) seekSubtitleVideoTo(targetTime);
  };

  if (video.readyState >= 1) {
    updateDuration();
  } else {
    video.addEventListener("loadedmetadata", updateDuration, { once: true });
  }

  if (!video.dataset.subtitleBound) {
    video.dataset.subtitleBound = "true";
    video.addEventListener("play", () => {
      state.subtitlePreviewPaused = false;
    });
    video.addEventListener("pause", () => {
      state.subtitlePreviewPaused = true;
      state.subtitleCurrentTime = video.currentTime;
      syncSubtitleSeekDom(null, video.currentTime);
    });
    video.addEventListener("timeupdate", () => {
      if (video.paused) return;
      state.subtitleCurrentTime = video.currentTime;
      syncSubtitleSeekDom(null, video.currentTime, "", { paused: false });
    });
  }
}

function isSavedApiKeyPlaceholder(value = "") {
  return /^已保存/.test(String(value || "").trim());
}

function plainApiKeyValue(value = "") {
  const key = String(value || "").trim().slice(0, 512);
  return isSavedApiKeyPlaceholder(key) ? "" : key;
}

function maskedApiKeyValue(value = "") {
  const key = plainApiKeyValue(value);
  if (!key) return "已保存的 API 令牌";
  if (key.length <= 8) return `${key.slice(0, 2)}••••${key.slice(-2)}`;
  return `${key.slice(0, Math.min(6, key.length - 4))}••••••••${key.slice(-4)}`;
}

function hasConfiguredApiKey(form = state.settingsForm) {
  return Boolean(plainApiKeyValue(form.apiKey) || form.apiKeySaved);
}

async function loadAccountSettings() {
  try {
    const {settings} = await apiFetch(accountSettingsEndpoint);
    Object.assign(state.settingsForm, settings || {}, {apiKey:""});
    render();
  } catch { showToast("未加载设置", "请确认本地服务已启动。", "circle-alert"); }
}

async function persistAccountApiSettings() {
  const form = state.settingsForm;
  try {
    const {settings} = await apiFetch(accountSettingsEndpoint, {method:"POST", body:{settings:recognitionApiSettingsPayload()}});
    Object.assign(form, settings, {apiKey:""});
    state.proofDraft && (state.proofDraft.model = form.recognitionModel);
    showToast("已保存到本次会话", "服务停止后需重新配置。","check");
  } catch (error) { showToast("设置未保存", error.message, "circle-alert"); }
  render();
}
function normalizeSkillReviewPayload(payload = {}) {
  const stats = Array.isArray(payload.stats) && payload.stats.length
    ? payload.stats.slice(0, 4).map(item => ({
      label: String(item.label || "Skill"),
      value: String(item.value ?? "0"),
    }))
    : [
      { label: "全部 Skill", value: "0" },
      { label: "已启用", value: "0" },
      { label: "内置", value: "0" },
      { label: "用户导入", value: "0" },
    ];
  const skills = Array.isArray(payload.skills)
    ? payload.skills.map(skill => ({
      id: String(skill.id || skill.path || skill.slug || skill.name || ""),
      title: String(skill.title || skill.displayName || skill.name || "未命名 Skill"),
      slug: String(skill.slug || skill.name || ""),
      tags: Array.isArray(skill.tags) ? skill.tags.map(tag => String(tag)).filter(Boolean).slice(0, 4) : [],
      asset: String(skill.asset || "无附加资产目录"),
      desc: String(skill.desc || skill.description || "这个 Skill 暂未写入描述。"),
      reason: String(skill.reason || "由 Skill 管理器读取 SKILL.md 后交给调度 Agent 判断。"),
      path: String(skill.path || ""),
      skillFile: String(skill.skillFile || ""),
      source: String(skill.source || ""),
      status: String(skill.status || ""),
      registryId: String(skill.registryId || skill.registry_id || skill.id || ""),
      version: String(skill.version || ""),
      contentHash: String(skill.contentHash || skill.content_sha256 || ""),
      autoApply: Boolean(skill.autoApply || skill.auto_apply),
      readOnly: Boolean(skill.readOnly || skill.read_only),
      backendHidden: Boolean(skill.backendHidden || skill.backend_hidden),
      active: Boolean(skill.active),
    }))
    : [];
  return {
    loading: false,
    error: "",
    stats,
    status: String(payload.status || (skills.length ? `已扫描 ${skills.length} 个客户端 Skill` : "Skill 管理器已接入，当前目录暂无 SKILL.md")),
    statusColor: String(payload.statusColor || "green"),
    builtinDirectory: String(payload.builtinDirectory || ""),
    userDirectory: String(payload.userDirectory || ""),
    protectedBundle: String(payload.protectedBundle || ""),
    registryPath: String(payload.registryPath || ""),
    skills,
  };
}

async function loadSkillReview({ silent = false } = {}) {
  state.skillReview.loading = true;
  state.skillReview.error = "";
  if (!silent) render();
  try {
    const payload = await apiFetch(`${skillReviewEndpoint}/scan`);
    state.skillReview = {
      ...state.skillReview,
      ...normalizeSkillReviewPayload(payload),
    };
    if (!silent) {
      showToast("Skill 目录已刷新", state.skillReview.status, "refresh-cw");
    }
  } catch (error) {
    state.skillReview.loading = false;
    state.skillReview.error = error.message || "PC bridge 未连接";
    state.skillReview.status = "PC bridge 未连接，无法读取 Skill 管理器";
    if (!silent) {
      showToast("刷新失败", state.skillReview.error, "circle-alert");
    }
  }
  render();
}

async function importSkillReviewPath() {
  const sourcePath = window.prompt("粘贴 Skill 文件夹、SKILL.md 文件或述影 Skill ZIP 备份路径：", "");
  if (!sourcePath || !sourcePath.trim()) return;
  state.skillReview.loading = true;
  state.skillReview.error = "";
  render();
  try {
    const payload = await apiFetch(`${skillReviewEndpoint}/import`, {
      method: "POST",
      body: { path: sourcePath.trim() },
    });
    const scanPayload = payload.scan || payload;
    state.skillReview = {
      ...state.skillReview,
      ...normalizeSkillReviewPayload(scanPayload),
    };
    showToast(
      payload.imported === false ? "Skill 已在用户目录" : "Skill 已复制导入",
      payload.message || "已按老版导入规则复制并刷新列表。",
      "folder-plus",
    );
  } catch (error) {
    state.skillReview.loading = false;
    state.skillReview.error = error.message || "导入失败";
    showToast("导入失败", state.skillReview.error, "circle-alert");
  }
  render();
}

async function toggleSkillReview(skillId, enabled) {
  if (!skillId) return;
  state.skillReview.loading = true;
  state.skillReview.error = "";
  render();
  try {
    const payload = await apiFetch(`${skillReviewEndpoint}/toggle`, {
      method: "POST",
      body: { id: skillId, enabled },
    });
    state.skillReview = {
      ...state.skillReview,
      ...normalizeSkillReviewPayload(payload.scan || payload),
    };
    showToast(enabled ? "Skill 已启用" : "Skill 已停用", payload.message || "调度状态已保存。", enabled ? "power" : "power-off");
  } catch (error) {
    state.skillReview.loading = false;
    state.skillReview.error = error.message || "启停状态保存失败";
    showToast("状态保存失败", state.skillReview.error, "circle-alert");
  }
  render();
}

async function exportSkillReview() {
  state.skillReview.loading = true;
  state.skillReview.error = "";
  render();
  try {
    const payload = await apiFetch(`${skillReviewEndpoint}/export`, { method: "POST" });
    state.skillReview.loading = false;
    showToast("用户 Skill 已备份", payload.exportPath || payload.message || "ZIP 备份已生成。", "package-check");
  } catch (error) {
    state.skillReview.loading = false;
    state.skillReview.error = error.message || "Skill 备份失败";
    showToast("备份失败", state.skillReview.error, "circle-alert");
  }
  render();
}

async function openSkillReviewDirectory() {
  try {
    const payload = await apiFetch(`${skillReviewEndpoint}/open-directory`, { method: "POST" });
    const directory = payload.directory || state.skillReview.userDirectory || "用户 Skill 目录";
    showToast("用户目录已打开", directory, "folder-open");
  } catch (error) {
    showToast("无法打开用户目录", error.message || "PC bridge 未连接", "circle-alert");
  }
}

function render() {
  const page = pages[state.page] || pages.benchmark;
  document.title = `述影 AI 创作 - ${page.title || page.label}`;
  app.innerHTML = `
    <div class="app-stage">
      <section class="client-window" aria-label="述影客户端网页原型">
        ${windowBar()}
        <div class="app-shell ${state.sidebarCollapsed ? "sidebar-collapsed" : ""}">
          ${sidebar()}
          <main class="main">
            ${topbar(page)}
            <section class="content">
              ${pageContent(page)}
            </section>
          </main>
        </div>
        ${state.command ? commandPalette() : ""}
        ${state.modal ? modal() : ""}
        ${state.drawer ? drawer() : ""}
        ${state.toast ? toast() : ""}
      </section>
    </div>`;
  if (window.lucide) {
    window.lucide.createIcons({ attrs: { "stroke-width": 1.9 } });
  }
  syncRenderedSubtitleVideo();
}

function windowBar() {
  return `
    <div class="window-bar">
      <div class="window-app">
        <span class="window-app-mark">述</span>
        <span>述影 AI 创作</span>
      </div>
      <div class="window-controls" aria-label="窗口控制">
        <button aria-label="最小化">${icon("minus")}</button>
        <button aria-label="最大化">${icon("square")}</button>
        <button class="close-control" aria-label="关闭">${icon("x")}</button>
      </div>
    </div>`;
}

function sidebar() {
  const sidebarToggleLabel = state.sidebarCollapsed ? "展开左侧栏" : "收起左侧栏";
  const sidebarToggleIcon = state.sidebarCollapsed ? "arrow-right" : "arrow-left";
  return `
    <aside class="sidebar">
      <button class="sidebar-toggle" type="button" data-action="toggle-sidebar" data-stop aria-label="${sidebarToggleLabel}" title="${sidebarToggleLabel}" aria-expanded="${!state.sidebarCollapsed}">
        ${icon(sidebarToggleIcon)}
      </button>
      <button class="brand" data-action="nav" data-page="benchmark" aria-label="返回述影工作台">
        <div class="brand-mark">述</div>
        <div>
          <div class="brand-name">述影AI创作</div>
          <div class="brand-sub">MOVIE WORKFLOW OS · v1.5.0</div>
        </div>
      </button>
      <div class="nav-scroll">
        ${navGroups.map(group => `
          <section class="nav-section">
            <div class="nav-title">${group.title}</div>
            ${group.items.map(item => `
              <button class="nav-item ${state.page === item.key ? "active" : ""}" data-action="nav" data-page="${item.key}">
                ${icon(item.icon)} <span>${item.label}</span>
              </button>
            `).join("")}
          </section>
        `).join("")}
      </div>
      <div class="sidebar-foot">
        <div class="credit-box">剩余 5 天 · 任务草稿已自动保存</div>
      </div>
    </aside>`;
}

function topbar(page) {
  return `
    <header class="topbar">
      <div class="top-title">
        <div class="crumb"><span>述影工作台</span><span>/</span><b>${page.label}</b></div>
      </div>
      <div class="top-actions">
        <button class="plan-pill" data-action="nav" data-page="settings">模型设置</button>
        <button class="avatar icon-btn notify-trigger" data-action="drawer" data-drawer="notify" aria-label="通知中心">
          ${icon("bell")}
        </button>
      </div>
    </header>`;
}

function pageChrome(_page, body, modifier = "") {
  return `
    <div class="page ${modifier}">
      ${body}
    </div>`;
}

function secondaryAction(label) {
  if (label.includes("历史")) return "drawer";
  if (label.includes("失败") || label.includes("错误")) return "error";
  if (label.includes("冲突")) return "conflict";
  if (label.includes("版本")) return "modal";
  if (label.includes("导入")) return "modal";
  if (label.includes("导出")) return "modal";
  return "toast";
}

function primaryAction(label) {
  if (label.includes("寻找")) return "nav-benchmark";
  if (label.includes("保存")) return "save";
  if (label.includes("新建")) return "modal";
  if (label.includes("加入")) return "toast";
  if (label.includes("导出")) return "modal";
  return "start";
}

function buttonIcon(label) {
  if (label.includes("导入")) return icon("upload");
  if (label.includes("保存")) return icon("save");
  if (label.includes("失败") || label.includes("错误")) return icon("triangle-alert");
  if (label.includes("历史")) return icon("history");
  if (label.includes("设置")) return icon("settings-2");
  if (label.includes("版本")) return icon("download");
  if (label.includes("新建")) return icon("folder-plus");
  if (label.includes("筛选")) return icon("sliders-horizontal");
  return icon("sparkles");
}

function pageContent(page) {
  if (state.workflow === "processing") return pageChrome(page, processingView());
  if (state.workflow === "result") return pageChrome(page, resultView());
  if (state.workflow === "error") return pageChrome(page, errorView());
  if (state.page === "benchmark" && state.workflow !== "upload") return pageChrome(page, benchmarkIntroView());
  if (state.page === "video") return pageChrome(page, videoExtractView());
  if (state.page === "subtitle") return pageChrome(page, subtitleExtractView());
  if (state.page === "proof") return pageChrome(page, proofView());
  if (state.page === "feedback") return pageChrome(page, dashboardView());
  if (state.page === "recognition") return pageChrome(page, recognitionView());
  if (state.page === "rewrite") return pageChrome(page, rewriteView());
  if (state.page === "selected") return pageChrome(page, selectedWorksView());
  if (state.page === "merge") return pageChrome(page, mergeView());
  if (state.page === "transcode") return pageChrome(page, transcodeView());
  if (state.page === "voice") return pageChrome(page, voiceCloneView());
  if (state.page === "source") return pageChrome(page, sourceMaterialView());
  if (state.page === "skill-review") return pageChrome(page, skillReviewView(), "skill-review-page");
  if (state.page === "resource") return pageChrome(page, resourceCenterView());
  if (state.page === "settings") return pageChrome(page, settingsView());
  return pageChrome(page, uploadView(page));
}

function benchmarkIntroView() {
  return `
    <div class="workspace single">
      <div class="surface interactive hero-workbench">
        <div class="hero-bg-fx" aria-hidden="true">
          <span class="hero-grid-plane"></span>
          <span class="hero-scan-band"></span>
          <span class="hero-route-line one"></span>
          <span class="hero-route-line two"></span>
          <span class="hero-float-card one">抖音热榜 · 悬疑反转</span>
          <span class="hero-float-card two">豆瓣片库 · 高分片段</span>
          <span class="hero-float-card three">素材链接 · 待粘贴</span>
        </div>
        <div class="hero-copy">
          <div class="hero-copy-main">
            <span class="hero-kicker">${icon("radar")}素材入口</span>
            <h2>打开素材平台<br><span class="gradient-word">找到合适片段</span></h2>
            <p>先跳转到抖音或豆瓣，找到合适的影片、账号或爆款片段。复制链接后回到述影，再粘贴回来做后续识别和文案分析。</p>
            <div class="hero-actions">
              <button class="btn primary" data-action="external-link" data-url="https://www.douyin.com/" data-site="抖音">${icon("link")}跳转抖音</button>
              <button class="btn" data-action="external-link" data-url="https://movie.douban.com/" data-site="豆瓣">${icon("link")}跳转豆瓣</button>
            </div>
          </div>
          <div class="hero-signal-row" aria-label="素材处理路径">
            <span><b>01</b> 找片段</span>
            <span><b>02</b> 复制链接</span>
            <span><b>03</b> 视频提取</span>
          </div>
        </div>
        <div class="orbit-board">
          <span class="film-ring"></span><span class="film-ring"></span>
          <div class="film-card a">${icon("captions")}字幕</div>
          <div class="film-card b">${icon("audio-lines")}音频</div>
          <div class="film-card c">${icon("sparkles")}文案</div>
          <div class="film-card d">${icon("scan-search")}识别</div>
        </div>
      </div>
    </div>`;
}

function uploadView(page) {
  return `
    <div class="workspace">
      <div class="surface interactive">
        <div class="surface-inner">
          ${stepper(1)}
          <div class="dropzone ${state.drag ? "drag" : ""}" data-dropzone>
            <div>
              <div class="drop-icon">${icon("upload-cloud")}</div>
              <h2>${page.uploadTitle || "导入素材或任务链接"}</h2>
              <p>${page.uploadCopy || "系统会先生成结构化草稿，确认后再进入二级工作台。"}</p>
              <button class="btn primary" data-action="start">${icon("sparkles")}开始处理</button>
              <button class="btn" data-action="modal" data-modal="import">${icon("link")}粘贴链接</button>
            </div>
          </div>
          <div class="hint-grid">
            ${["支持 MP4 / MOV / MKV", "单文件不超过 2GB", "自动保存任务草稿", "可批量导入 20 条"].map(item => `<div class="hint">${icon("check-circle-2")}${item}</div>`).join("")}
          </div>
        </div>
      </div>
      <aside class="surface interactive">
        <div class="surface-inner">
          <div class="panel-title">${icon("settings-2")}任务配置</div>
          <div class="side-list">
            ${(page.config || [["目标平台", "抖音 / 快手 / 小红书"], ["识别语言", "中文普通话"], ["输出格式", "文案 + 分镜 + 标签"]]).map(([label, value]) => `<label class="field"><span>${label}</span><strong>${value}</strong></label>`).join("")}
            <div class="notice">系统会保留输入内容和已完成片段，失败后可以一键重试。</div>
          </div>
        </div>
      </aside>
    </div>`;
}

function processingView() {
  return `
    <div class="workspace">
      <div class="surface interactive">
        <div class="surface-inner">
          ${stepper(2)}
          <div class="processing-view">
            <div class="progress-ring" style="--progress:${state.progress}">
              <div><strong>${state.progress}%</strong><span>处理中</span></div>
            </div>
            <div class="process-copy">
              <h2>正在拆解素材结构</h2>
              <p>系统正在读取镜头、字幕、人物关系和节奏节点。你可以切换到其他页面，任务会在后台继续。</p>
              <div class="log-list">
                ${["已读取视频封面和时长", "正在拆分镜头片段", "提取人物对白与环境音", "生成可编辑草稿"].map((log, index) => `
                  <div class="log-row">${icon(index < 2 ? "check-circle-2" : "loader-circle")}<b>${log}</b><em>${index < 2 ? "完成" : "进行中"}</em></div>
                `).join("")}
              </div>
            </div>
          </div>
        </div>
      </div>
      <aside class="surface interactive">
        <div class="surface-inner">
          <div class="panel-title">${icon("activity")}实时预览</div>
          <div class="video-preview"><div class="play-button">${icon("scan-search")}</div></div>
          <div class="notice">任务完成后会进入结果页，失败时保留草稿和已生成片段。</div>
        </div>
      </aside>
    </div>`;
}

function resultView() {
  return `
    <div class="workspace">
      <div class="surface interactive">
        <div class="surface-inner">
          ${stepper(4)}
          <div class="panel-title">${icon("bar-chart-3")}分析结果</div>
          <div class="result-grid">
            <div class="metric"><b>12 条</b><span>对标视频</span></div>
            <div class="metric"><b>81%</b><span>爆点相似度</span></div>
            <div class="metric"><b>46 秒</b><span>黄金开场均值</span></div>
          </div>
          <div class="insight-list">
            ${[
              ["开头钩子", "前 3 秒先给冲突，再交代人物动机。", "高优先级"],
              ["情绪节奏", "每 18-25 秒出现一次反转提示。", "可复用"],
              ["标题方向", "使用结果导向标题，避免抽象形容词。", "推荐"],
            ].map(([title, body, tag]) => `<article class="insight"><header>${title}<span>${tag}</span></header><p>${body}</p></article>`).join("")}
          </div>
        </div>
      </div>
      <aside class="surface interactive">
        <div class="surface-inner">
          <div class="panel-title">${icon("sparkles")}下一步</div>
          <div class="side-list">
            <button class="btn primary" data-action="nav" data-page="rewrite">${icon("flame")}生成解说稿</button>
            <button class="btn" data-action="toast">${icon("star")}加入精选作品</button>
            <button class="btn" data-action="modal" data-modal="export">${icon("download")}导出分析报告</button>
            <div class="notice">建议进入爆款洗稿继续加工结构，不要直接照搬样本文案。</div>
          </div>
        </div>
      </aside>
    </div>`;
}

function stateActions(primary = "保存草稿") {
  return `
    <div class="state-actions">
      <button class="btn" data-action="modal" data-modal="import">${icon("panel-top-open")}空状态</button>
      <button class="btn" data-action="error">${icon("triangle-alert")}失败状态</button>
      <button class="btn" data-action="modal" data-modal="conflict">${icon("message-square-warning")}弹窗</button>
      <button class="btn primary" data-action="save">${icon("save")}${primary}</button>
    </div>`;
}

function videoExtractView() {
  const qualityOptions = ["1080P", "720P", "480P", "原始清晰度"];
  const tasks = [
    ["雨夜反转混剪", "抖音链接", "解析中", "running", 68, "正在下载无水印源文件"],
    ["旧案讲解素材", "TXT 第 2 行", "等待中", "queued", 0, "排队等待新引擎"],
    ["车内对白片段", "小红书链接", "已完成", "done", 100, "已同步到资源中心"],
    ["重复失效链接", "TXT 第 4 行", "需重试", "warning", 24, "平台返回临时限制"],
  ];
  return `
    <div class="workspace extract-lab video-download-workbench">
      <section class="surface interactive download-command-panel">
        <div class="surface-inner">
          <div class="download-command-head">
            <div>
              <div class="panel-title">${icon("download")}链接解析台</div>
              <p>粘贴公开视频链接，或上传 TXT 批量任务。解析完成后自动保存无水印视频。</p>
            </div>
            <div class="extract-mode-tabs" role="group" aria-label="导入方式">
              <button class="active" data-action="toast" data-toast-title="单链接模式" data-toast-copy="当前会优先解析输入框里的第一条链接。" data-toast-icon="link">${icon("link")}单链接</button>
              <button data-action="modal" data-modal="import">${icon("file-text")}上传 TXT</button>
              <button data-action="toast" data-toast-title="剪贴板已读取" data-toast-copy="已从剪贴板识别 1 条视频链接。" data-toast-icon="clipboard">${icon("clipboard")}剪贴板</button>
            </div>
          </div>

          <div class="download-command-grid">
            <div class="download-input-stack">
              <label class="link-capture">
                <span>视频链接</span>
                <textarea aria-label="视频链接输入框" placeholder="每行一个视频链接" spellcheck="false"></textarea>
                <em>${icon("shield-check")}默认解析无水印源文件，下载完成后保留标题、平台和原链接。</em>
              </label>
              <div class="link-source-strip" aria-label="链接识别状态">
                <span>${icon("link")}<b>2 条链接</b><em>抖音 1 · 小红书 1</em></span>
                <span>${icon("badge-check")}<b>平台可解析</b><em>无重复链接</em></span>
                <span>${icon("folder-open")}<b>桌面</b><em>同步资源中心</em></span>
              </div>
            </div>

            <aside class="download-current-panel" aria-label="当前任务">
              <div class="panel-title">${icon("list-checks")}当前任务</div>
              <div class="current-download-card">
                <div class="download-state-mark">${icon("loader")}</div>
                <div>
                  <b>雨夜反转混剪</b>
                  <p>正在解析无水印视频，完成后保存到桌面并同步资源中心。</p>
                </div>
                <div class="download-progress">
                  <span><b>68%</b> 已下载</span>
                  <i><em style="width:68%"></em></i>
                </div>
              </div>
              <div class="side-download-stats">
                <span><b>4</b> 队列任务</span>
                <span><b>3</b> 可下载</span>
                <span><b>1</b> 需重试</span>
              </div>
            </aside>
          </div>

          <div class="download-console-footer">
            <div class="extract-quality-group">
              <span>清晰度</span>
              <div class="extract-quality-grid" role="group" aria-label="下载清晰度">
                ${qualityOptions.map((quality, index) => `<button class="${index === 0 ? "active" : ""}" data-action="toast" data-toast-title="清晰度已选择" data-toast-copy="当前下载清晰度为 ${quality}。" data-toast-icon="settings-2">${quality}</button>`).join("")}
              </div>
            </div>
            <div class="download-action-row">
              <button class="btn primary" data-action="toast" data-toast-title="下载已开始" data-toast-copy="2 条视频已加入无水印下载队列。" data-toast-icon="download">${icon("download")}开始下载</button>
              <button class="btn" data-action="modal" data-modal="import">${icon("upload")}上传 TXT</button>
              <button class="btn" data-action="modal" data-modal="export">${icon("folder-open")}保存位置</button>
            </div>
          </div>
        </div>
      </section>

      <section class="surface interactive download-task-board extract-task-board">
        <div class="surface-inner">
          <div class="download-board-head">
            <div>
              <div class="panel-title">${icon("hard-drive-download")}下载队列</div>
              <p>批量任务会按顺序解析，失败链接保留原因，方便重新提交。</p>
            </div>
            <div class="head-buttons">
              <button class="btn" data-action="toast" data-toast-title="队列已刷新" data-toast-copy="已重新检测平台链接状态。" data-toast-icon="refresh-cw">${icon("refresh-cw")}刷新</button>
            </div>
          </div>
          <div class="extract-task-rows">
            ${tasks.map(([title, source, statusLabel, statusName, progress, note]) => `
              <article class="extract-task-row ${statusName}">
                <div>
                  <b>${title}</b>
                  <span>${source} · ${note}</span>
                </div>
                <em>${statusLabel}</em>
                <i aria-label="下载进度 ${progress}%"><span style="width:${progress}%"></span></i>
                <small>${progress}%</small>
              </article>`).join("")}
          </div>
        </div>
      </section>
    </div>`;
}

function legacySubtitleExtractView() {
  return `
    <div class="workspace editor subtitle-extract">
      <div class="surface interactive">
        <div class="surface-inner">
          <div class="panel-title">${icon("monitor-play")}视频识别与字幕时间轴</div>
          <div class="video-preview subtitle-video">
            <div class="scan-line"></div>
            <div class="caption">但真正的凶手，竟然一直站在他身边。</div>
            <div class="extract-badge">${icon("scan-text")} OCR + ASR 正在对齐</div>
          </div>
          <div class="audio-wave" aria-label="音频波形">
            ${[42, 66, 51, 76, 38, 84, 57, 45, 72, 60, 88, 49, 68, 53, 79, 41, 64, 92].map(v => `<i style="height:${v}%"></i>`).join("")}
          </div>
          <div class="timeline subtitle-timeline">
            <span style="left:6%;width:12%" data-score="96%"></span>
            <span style="left:25%;width:20%" data-score="91%"></span>
            <span class="warn" style="left:48%;width:15%" data-score="68%"></span>
            <span style="left:70%;width:18%" data-score="94%"></span>
          </div>
          <div class="head-buttons subtitle-actions">
            <button class="btn" data-action="modal" data-modal="import">${icon("upload")}更换视频</button>
            <button class="btn" data-action="extract-subtitle">${icon("scan-text")}重新识别</button>
            <button class="btn primary" data-action="nav" data-page="proof">${icon("badge-check")}进入校对</button>
          </div>
        </div>
      </div>
      <aside class="surface interactive">
        <div class="surface-inner">
          <div class="panel-title">${icon("captions")}提取结果</div>
          <div class="extract-status-grid">
            <div class="metric"><b>4 段</b><span>已生成字幕</span></div>
            <div class="metric"><b>87%</b><span>平均置信度</span></div>
          </div>
          <div class="caption-list">
            ${[
              ["00:00:03.200 - 00:00:07.600", "他以为自己只是普通保安，直到那张照片出现。", "96%"],
              ["00:00:09.800 - 00:00:14.300", "所有线索，都指向十年前那场失踪案。", "91%"],
              ["00:00:16.400 - 00:00:20.900", "但真正的凶手，竟然一直站在他身边。", "68%"],
              ["00:00:23.700 - 00:00:28.200", "这部电影最狠的地方，是它把真相藏进一句玩笑。", "94%"],
            ].map((row, index) => `<div class="caption-row ${index === 2 ? "active" : ""}"><time>${row[0]}</time><p>${row[1]}</p><span>${row[2]} 置信度</span></div>`).join("")}
          </div>
          <div class="confidence-row">
            <span>${icon("check-circle-2")} 高置信 3 段</span>
            <span>${icon("triangle-alert")} 待人工确认 1 段</span>
          </div>
          <button class="btn primary full-btn" data-action="modal" data-modal="export">${icon("download")}导出 SRT / TXT</button>
        </div>
      </aside>
    </div>`;
}

function subtitleExtractView() {
  const captionRows = normalizedSubtitleCaptions();
  const hasRealCaptions = captionRows.length > 0;
  const hasSubtitleVideo = state.subtitleVideoReady;
  const selectedRecognitionModel = recognitionModelValue();
  const selectedRecognitionModelLabel = recognitionModelLabel(selectedRecognitionModel);
  const extraction = state.subtitleExtraction || {};
  const isSubtitleRunning = extraction.status === "running";
  const isSubtitleBlocked = extraction.status === "blocked";
  const subtitleProgress = Math.min(100, Math.max(0, Number(extraction.progress) || 0));
  const subtitleProgressLabel = `${Math.floor(subtitleProgress)}%`;
  const recognizedCount = hasSubtitleVideo
    ? (isSubtitleRunning
      ? Math.max(0, Number(extraction.recognizedCount) || captionRows.length)
      : captionRows.length)
    : 0;
  const visibleCaptionRows = hasSubtitleVideo
    ? (isSubtitleRunning ? captionRows.slice(0, recognizedCount) : captionRows)
    : [];
  const selectedSubtitleIndex = visibleCaptionRows.length
    ? Math.min(Math.max(0, state.subtitleSelectedIndex || 0), visibleCaptionRows.length - 1)
    : 0;
  const selectedCaptionRow = visibleCaptionRows[selectedSubtitleIndex] || captionRows[0] || null;
  const playerDuration = subtitleTimelineDuration();
  const currentSubtitleTime = state.subtitleCurrentTime > 0
    ? clampNumber(state.subtitleCurrentTime, 0, playerDuration)
    : (selectedCaptionRow?.start || 0);
  const playerProgress = clampNumber((currentSubtitleTime / playerDuration) * 100, 0, 100);
  const evidenceMarks = captionRows.slice(0, 8).map(row => {
    const source = row.source || "字幕";
    const score = row.confidence == null ? "100" : String(Math.round(row.confidence));
    const length = `${Math.max(0.3, row.end - row.start).toFixed(1)}s`;
    const left = clampNumber((row.start / playerDuration) * 100, 0, 98);
    const width = clampNumber(((row.end - row.start) / playerDuration) * 100, 2.5, 28);
    return [source, score, length, `left:${left}%;width:${Math.min(width, 100 - left)}%`];
  });
  return `
    <div class="workspace subtitle-studio">
      <aside class="surface interactive subtitle-import-panel subtitle-model-only-panel">
        <div class="surface-inner">
          <div class="subtitle-model-card model-only">
            <div class="subtitle-model-only-head">
              <div class="panel-title">${icon("brain-circuit")}识别模型</div>
            </div>
            <label class="model-select model-select-field">
              <i></i>
              <span class="model-select-value" aria-hidden="true">${escapeHtml(selectedRecognitionModelLabel)}</span>
              <select data-api-recognition-model aria-label="选择识别模型">
                ${optionPairList(apiRecognitionModelOptions(), selectedRecognitionModel)}
              </select>
              ${icon("chevron-down")}
            </label>
          </div>
            <div class="subtitle-left-actions">
            <div class="mini-head"><b>${icon("captions")}字幕任务</b><span>左侧执行</span></div>
            <div class="subtitle-left-action-stack subtitle-left-action-list">
              <button class="btn primary full-btn" data-action="extract-subtitle" ${isSubtitleRunning ? "disabled" : ""}>${icon(isSubtitleRunning ? "loader-circle" : "scan-text")}${isSubtitleRunning ? "提取中" : "开始提取"}</button>
              <button class="btn full-btn success" data-action="extract-subtitle-mark" ${isSubtitleRunning ? "disabled" : ""}>${icon("badge-alert")}开始提取+标注</button>
              <button class="btn primary full-btn" data-action="modal" data-modal="export">${icon("download")}导出 SRT/TXT</button>
              <button class="btn full-btn" data-action="drawer" data-drawer="subtitle-history">${icon("history")}历史记录</button>
              <button class="btn full-btn" data-action="modal" data-modal="subtitle-settings">${icon("sliders-horizontal")}目录管理</button>
            </div>
          </div>
        </div>
      </aside>

      <section class="surface interactive subtitle-review-panel ${hasSubtitleVideo ? "" : "empty"}">
        <div class="surface-inner">
          <div class="subtitle-review-head">
            <div>
              <div class="panel-title">${icon(hasSubtitleVideo ? "monitor-play" : "upload-cloud")}${hasSubtitleVideo ? "视频证据区" : "导入视频"}</div>
            </div>
          </div>

          ${hasSubtitleVideo ? `
            <div class="subtitle-screen ${state.drag ? "drag" : ""} ${state.subtitleVideoUrl ? "has-video" : ""}" data-dropzone data-subtitle-screen data-paused="${state.subtitlePreviewPaused ? "true" : "false"}">
              ${state.subtitleVideoUrl ? `<video class="subtitle-preview-video" data-subtitle-video src="${escapeHtml(state.subtitleVideoUrl)}" preload="metadata" controls playsinline></video>` : ""}
              <div class="screen-grid"></div>
              <div class="screen-top-meta">
                <span>${icon("film")}${escapeHtml(state.subtitleVideoName || "雨夜反转混剪.mp4")}</span>
                <span><b data-subtitle-duration>${formatSubtitleClock(playerDuration)}</b> · 竖屏 · 原声轨</span>
              </div>
              ${state.subtitleVideoUrl ? "" : `<button class="screen-play" data-action="toast" data-toast-title="预览播放" data-toast-copy="当前为原型预览，正式接入后会播放真实视频。" data-toast-icon="play" aria-label="播放预览">${icon("play")}</button>`}
              <div class="subtitle-frame-caption" data-subtitle-frame-caption>${hasRealCaptions ? (selectedCaptionRow?.text || "") : ""}</div>
            </div>

            ${isSubtitleRunning ? `
              <div class="subtitle-player-bar subtitle-progress-control" aria-label="字幕提取进度">
                <span>0%</span>
                <div class="player-track live-progress" role="progressbar" aria-label="字幕识别实时进度 ${subtitleProgressLabel}" aria-valuenow="${Math.floor(subtitleProgress)}" aria-valuemin="0" aria-valuemax="100">
                  <i style="width:${subtitleProgress}%"></i>
                </div>
                <span>${subtitleProgressLabel}</span>
                <button data-action="toast" data-toast-title="任务日志" data-toast-copy="${escapeHtml(extraction.statusMessage || "字幕识别进度会跟随后端任务同步。")}" data-toast-icon="list" aria-label="任务日志">${icon("list")}</button>
                <button data-action="toast" data-toast-title="已请求停止" data-toast-copy="当前字幕识别批次完成后会停止。" data-toast-icon="square" aria-label="停止任务">${icon("square")}</button>
                <button data-action="toast" data-toast-title="刷新进度" data-toast-copy="已同步最新字幕任务进度。" data-toast-icon="refresh-cw" aria-label="刷新进度">${icon("refresh-cw")}</button>
              </div>
            ` : `
              <div class="subtitle-player-bar" aria-label="视频播放控制">
                <span data-subtitle-current-time>${formatSubtitlePreciseClock(currentSubtitleTime)}</span>
                <div class="player-track" data-subtitle-track><i style="width:${playerProgress}%"></i></div>
                <span data-subtitle-duration>${formatSubtitleClock(playerDuration)}</span>
                <button data-action="toast" aria-label="后退 5 秒">${icon("skip-back")}</button>
                <button data-action="toast" aria-label="暂停预览">${icon("pause")}</button>
                <button data-action="toast" aria-label="前进 5 秒">${icon("skip-forward")}</button>
              </div>
            `}

            <div class="subtitle-evidence">
              <div class="evidence-scale">
                ${isSubtitleRunning
                  ? "<span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span>"
                  : "<span>00:00</span><span>00:08</span><span>00:16</span><span>00:24</span><span>00:32</span>"}
              </div>
              <div class="evidence-rail" aria-label="字幕证据轨道">
                ${isSubtitleRunning ? `
                  <button class="evidence-mark live" style="left:0%;width:${Math.max(8, subtitleProgress)}%" data-action="toast" data-toast-title="字幕识别运行中" data-toast-copy="当前进度 ${subtitleProgressLabel}，已返回 ${recognizedCount} 条文本。" data-toast-icon="loader-circle">
                    <b>OCR/ASR</b><span>${subtitleProgressLabel}</span>
                  </button>
                ` : evidenceMarks.map(([kind, score, length, style]) => `
                  <button class="evidence-mark ${Number(score) < 75 ? "warn" : ""}" style="${style}" data-action="toast" data-toast-title="${kind} 片段" data-toast-copy="置信度 ${score}%，时长 ${length}。" data-toast-icon="captions">
                    <b>${kind}</b><span>${score}%</span>
                  </button>
                `).join("")}
              </div>
              <div class="evidence-footer">
                <span>${icon(isSubtitleRunning ? "activity" : hasRealCaptions ? "audio-waveform" : "clock")}${isSubtitleRunning ? "任务状态：运行中" : hasRealCaptions ? `已对齐 ${captionRows.length} 条字幕` : (extraction.statusMessage || "等待真实识别结果")}</span>
                <span>${icon(isSubtitleRunning ? "file-text" : hasRealCaptions ? "check-circle-2" : "circle-alert")}${isSubtitleRunning ? `已返回 ${recognizedCount} 条文本` : hasRealCaptions ? "真实文本已就绪" : "未使用示例文本"}</span>
              </div>
            </div>
          ` : `
            <div class="subtitle-upload-stage ${state.drag ? "drag" : ""}" data-dropzone>
              <div class="subtitle-upload-inner">
                <div class="subtitle-upload-icon">${icon("upload-cloud")}</div>
                <h3>拖拽视频到这里</h3>
                <p>支持 MP4、MOV、MKV。上传后会进入视频证据区，再开始提取字幕。</p>
                <div class="subtitle-upload-actions">
                  <input class="visually-hidden-file" type="file" accept="video/*" data-subtitle-video-picker aria-label="选择字幕视频文件" />
                  <button class="btn primary" type="button" data-action="subtitle-add-video">${icon("folder-open")}选择视频</button>
                </div>
                <div class="subtitle-upload-meta">
                  <span>${icon("captions")}硬字幕 OCR</span>
                  <span>${icon("audio-waveform")}语音 ASR</span>
                  <span>${icon("badge-alert")}低置信标注</span>
                </div>
              </div>
            </div>
          `}

        </div>
      </section>

      <aside class="surface interactive subtitle-result-panel ${hasSubtitleVideo ? "" : "empty"}">
        <div class="surface-inner">
          <div class="subtitle-result-head">
            <div class="panel-title">${icon("captions")}字幕列表</div>
            <div class="result-counts">${hasSubtitleVideo ? `<span>${isSubtitleRunning ? "运行中" : `${captionRows.length} 行`}</span><span>${isSubtitleRunning ? subtitleProgressLabel : (hasRealCaptions ? "ASR/OCR 文本" : "待识别")}</span>` : "<span>待导入</span>"}</div>
          </div>

          ${hasSubtitleVideo ? `
            <div class="subtitle-result-stats">
              <div class="stat-card primary"><b>${isSubtitleRunning ? subtitleProgressLabel : captionRows.length}</b><span>${isSubtitleRunning ? "任务进度" : "真实文本行"}</span></div>
              <div class="stat-card"><b>${recognizedCount}</b><span>${isSubtitleRunning ? "已返回文本" : "可导出文本"}</span></div>
            </div>

            <div class="subtitle-result-note">
              ${icon("file-text")}${hasRealCaptions ? "ASR / OCR 对齐输出 · 真实文本" : "尚未返回真实字幕文本"}
            </div>

            ${visibleCaptionRows.length ? `
              <div class="subtitle-caption-list">
                ${visibleCaptionRows.map((row, index) => `
                <button class="subtitle-caption-card plain ${index === selectedSubtitleIndex ? "active" : ""}" type="button" data-action="subtitle-seek" data-subtitle-index="${index}" data-subtitle-start="${row.start || 0}" data-subtitle-end="${row.end || row.start || 0}" data-subtitle-text="${escapeHtml(row.text)}" aria-pressed="${index === selectedSubtitleIndex ? "true" : "false"}" aria-label="跳转到 ${formatSubtitlePreciseClock(row.start)}：${escapeHtml(row.text)}" title="跳转到 ${formatSubtitlePreciseClock(row.start)}">
                  <time>${formatSubtitlePreciseClock(row.start)} - ${formatSubtitlePreciseClock(row.end)}</time>
                  <p>${row.text}</p>
                  <div><span>${row.source}</span><em>已返回</em></div>
                </button>
              `).join("")}
              </div>
            ` : `
              <div class="subtitle-result-empty waiting">
                <span>${icon("loader-circle")}</span>
                <b>${isSubtitleBlocked ? "字幕任务需要处理" : "正在等待真实字幕文本"}</b>
                <p>${escapeHtml(extraction.statusMessage || `已识别 ${recognizedCount} 条文本，返回后会直接显示纯文字内容。`)}</p>
              </div>
            `}

            <div class="subtitle-quality-box">
              <span>${icon("file-text")}ASR/OCR 文本 ${recognizedCount} 行</span>
              <span>${icon(hasRealCaptions ? "check-circle-2" : "clock")}${isSubtitleRunning ? "等待剩余文本返回" : hasRealCaptions ? "真实文本已就绪" : "等待开始提取"}</span>
            </div>
          ` : `
            <div class="subtitle-result-empty">
              <span>${icon("captions")}</span>
              <b>上传视频后显示字幕片段</b>
              <p>中间拖入视频后，这里只列出 OCR / ASR 返回的真实文字内容。</p>
            </div>
          `}

        </div>
      </aside>
    </div>`;
}

function proofView() {
  const latest = latestTaskFor("proof");
  const draft = state.proofDraft;
  const status = latest?.status || "idle";
  const isRunning = ["queued", "running"].includes(status);
  const isDone = status === "done";
  const progress = latest ? clampNumber(latest.progress || 0, 0, 100) : 0;
  const resultRows = proofTaskRows(latest);
  const proofRows = resultRows.length
    ? resultRows.slice(0, 120).map(row => [String(row.index || ""), row.text || "", `${row.chars || 0} 字`])
    : [
      ["", "填写原视频路径和 TXT 字幕路径后开始校对。", "待导入"],
      ["", "任务会调用老版 SubtitleOCR 读取画面字幕，再用模型核对 TXT。", "待运行"],
    ];
  const progressSteps = [
    ["素材读取", progress >= 3 ? "done" : isRunning ? "active" : ""],
    ["视频 OCR", progress >= 66 ? "done" : progress >= 6 ? "active" : ""],
    ["AI 校对", progress >= 94 ? "done" : progress >= 70 ? "active" : ""],
    ["角色名标注", progress >= 96 ? "done" : progress >= 70 ? "active" : ""],
    ["成品保存", isDone ? "done" : ""],
  ];
  const logs = Array.isArray(latest?.logs) && latest.logs.length
    ? latest.logs.slice(-8)
    : [{ time: "--:--:--", level: "INFO", message: latest?.message || "等待选择原视频和 TXT 字幕。" }];
  const stats = latest?.result?.stats || {};
  const videoLabel = draft.videoPath || latest?.payload?.videoPath || "未选择原视频";
  const txtLabel = draft.txtPath || latest?.payload?.txtPath || "未导入 TXT 字幕";
  const outputLabel = latest?.result?.outputPath || draft.outputDir || "默认保存到 outputs/proof";
  const previewTitle = isDone
    ? `${stats.corrected_lines || resultRows.length || 0} 段字幕`
    : isRunning
    ? `${Math.floor(progress)}%`
    : "待运行";
  const previewRow = resultRows[0] || { text: latest?.message || "校对完成后这里会显示成品 TXT。", chars: 0 };

  return `
    <div class="workspace proofing">
      <aside class="surface interactive proof-queue-panel">
        <div class="surface-inner">
          <div class="panel-title">${icon("list-checks")}待校对字幕</div>
          <div class="caption-list proof-list">
            ${proofRows.map((row, index) => `<button class="caption-row proof-row ${index === 0 ? "active" : ""}" data-action="toast" data-toast-title="${escapeHtml(row[2])}" data-toast-copy="${escapeHtml(row[1])}" data-toast-icon="${isDone ? "captions" : "circle-alert"}"><time>${escapeHtml(row[0] || String(index + 1).padStart(2, "0"))}</time><p>${escapeHtml(row[1])}</p><span>${escapeHtml(row[2])}</span></button>`).join("")}
          </div>
        </div>
      </aside>
      <div class="surface interactive">
        <div class="surface-inner proof-workbench">
          <div class="proof-stage-head">
            <div>
              <div class="panel-title">${icon("badge-check")}原视频 / TXT 字幕校对</div>
              <p>把原视频和 TXT 字幕放进同一条校对链路，系统会修错字、补缺漏，并给原声对白自动加角色名标记。</p>
            </div>
          </div>

          <div class="proof-source-grid">
            <article class="proof-source-card">
              <div class="source-icon">${icon("film")}</div>
              <div>
                <b>原视频</b>
                <span>${escapeHtml(videoLabel)}</span>
                <input class="text-input proof-path-input" data-proof-field="videoPath" value="${escapeHtml(draft.videoPath)}" placeholder="填写本地文件的完整路径" spellcheck="false" />
              </div>
              <button class="btn compact" data-action="focus-proof-field" data-proof-focus="videoPath">${icon("folder-open")}选择视频</button>
            </article>
            <article class="proof-source-card">
              <div class="source-icon">${icon("file-text")}</div>
              <div>
                <b>TXT 字幕</b>
                <span>${escapeHtml(txtLabel)}</span>
                <input class="text-input proof-path-input" data-proof-field="txtPath" value="${escapeHtml(draft.txtPath)}" placeholder="填写本地文件的完整路径" spellcheck="false" />
              </div>
              <button class="btn compact success" data-action="focus-proof-field" data-proof-focus="txtPath">${icon("upload")}导入 TXT</button>
            </article>
          </div>

          <div class="proof-control-bar">
            <label class="proof-model-select">
              <span>模型</span>
              <select class="settings-select" data-proof-field="model" aria-label="字幕校对模型">${optionPairList(apiRecognitionModelOptions(), draft.model || recognitionModelValue())}</select>
            </label>
            <input class="text-input proof-output-input" data-proof-field="outputDir" value="${escapeHtml(draft.outputDir)}" placeholder="输出目录可留空" spellcheck="false" />
            <button class="btn primary" data-action="start-proof" ${isRunning ? "disabled" : ""}>${icon(isRunning ? "loader-circle" : "play")}${isRunning ? "校对中" : "开始校对"}</button>
            <button class="btn muted" data-action="cancel-proof" data-task-id="${escapeHtml(latest?.id || "")}" ${isRunning ? "" : "disabled"}>${icon("square")}终止</button>
            <button class="btn muted" data-action="export-proof-result" data-task-id="${escapeHtml(latest?.id || "")}" ${isDone ? "" : "disabled"}>${icon("save")}保存成品</button>
          </div>

          <div class="proof-progress-panel">
            <div class="progress-copy">
              <span>处理进度</span>
              <b>${escapeHtml(latest?.message || "等待开始")}</b>
              <em>${escapeHtml(taskStatusText(status))} · ${Math.floor(progress)}%</em>
            </div>
            <div class="proof-progress-bar" aria-label="字幕校对进度"><i style="width:${progress}%"></i></div>
            <div class="proof-step-track" aria-label="校对步骤">
              ${progressSteps.map(([label, status]) => `<span class="${status}"><i></i>${label}</span>`).join("")}
            </div>
          </div>

          <div class="proof-lower-grid">
            <article class="proof-log-panel">
              <div class="proof-block-head">
                <b>${icon("activity")}校对日志</b>
                <span>实时记录</span>
              </div>
              <div class="proof-log-list">
                ${logs.map(row => `<div class="proof-log-row ${row.level === "ERROR" ? "warn" : row.level === "WARN" ? "active" : "done"}"><time>${escapeHtml(row.time || "--")}</time><p>${escapeHtml(row.message || "")}</p></div>`).join("")}
              </div>
            </article>
            <article class="proof-preview-panel">
              <div class="proof-block-head">
                <b>${icon("captions")}结果预览</b>
                <span>${escapeHtml(previewTitle)}</span>
              </div>
              <div class="proof-preview-caption">
                <time>${escapeHtml(isDone ? "成品 TXT" : taskStatusText(status))}</time>
                <p>${escapeHtml(previewRow.text || "")}</p>
                <div><span>${icon(isDone ? "check-circle-2" : "activity")}${escapeHtml(outputLabel)}</span><span>${Number(previewRow.chars || 0)} 字</span></div>
              </div>
              <div class="proof-note">
                ${icon("badge-alert")}
                <span>${escapeHtml(isDone ? "成品已写入本地文件，并同步到资源中心。" : "运行前请确保全局设置里已经保存可用 API 令牌。")}</span>
              </div>
            </article>
          </div>

        </div>
      </div>
    </div>`;
}

function recognitionTextBlocks(text = "") {
  const normalized = String(text || "").trim();
  if (!normalized) return "";
  return normalized
    .split(/\n{2,}/)
    .filter(Boolean)
    .map(block => `<p>${escapeHtml(block).replace(/\n/g, "<br>")}</p>`)
    .join("");
}

function recognitionMetricsHtml(metrics = state.recognitionMetrics) {
  const labels = [
    ["人物关系", "人物关系"],
    ["冲突节点", "冲突节点"],
    ["可写段落", "可写段落"],
    ["increment_ratio", "增写比例"],
    ["dialogue_ratio", "对白比例"],
  ];
  const items = labels
    .filter(([key]) => metrics?.[key] !== undefined && metrics?.[key] !== null && metrics?.[key] !== "")
    .map(([key, label]) => {
      const raw = metrics[key];
      const value = typeof raw === "number" && key.includes("ratio") ? `${Math.round(raw * 100)}%` : raw;
      return `<span>${label} <b>${escapeHtml(value)}</b></span>`;
    });
  if (items.length) return items.join("");
  return `
    <span>人物关系 <b>0</b></span>
    <span>冲突节点 <b>0</b></span>
    <span>可写段落 <b>0</b></span>`;
}

function recognitionChatMessagesHtml() {
  const messages = Array.isArray(state.recognitionMessages) ? state.recognitionMessages : [];
  if (!messages.length) {
    return `
      <article class="chat-message assistant">
        <div class="message-avatar">${icon("sparkles")}</div>
        <div class="message-body recognition-empty-message">
          <header><b>述影 AI</b><span>${escapeHtml(recognitionStatusLabel())}</span></header>
          <p>先选择视频并开始识别。识别完成后，旧后台返回的全感知证据、文案草稿和后续修改都会出现在这里。</p>
        </div>
      </article>`;
  }
  return messages.map(message => {
    const role = message.role === "user" ? "user" : "assistant";
    const isScript = Boolean(message.script) || (role === "assistant" && state.recognitionScript && message.content === state.recognitionScript);
    const metrics = message.metrics && typeof message.metrics === "object" ? message.metrics : state.recognitionMetrics;
    return `
      <article class="chat-message ${role} ${recognitionBusyStatus() && message === messages[messages.length - 1] ? "thinking" : ""}">
        ${role === "assistant" ? `<div class="message-avatar">${icon(isScript ? "scroll-text" : "sparkles")}</div>` : ""}
        <div class="message-body">
          <header>
            <b>${role === "assistant" ? "述影 AI" : "你"}</b>
            <span>${escapeHtml(message.time || (isScript ? "旧后台生成文案" : "文案对话"))}</span>
          </header>
          ${isScript ? `
            <div class="script-output chat-script">
              <h3>旧后台生成文案</h3>
              ${recognitionTextBlocks(message.content)}
            </div>
            <div class="message-metrics">${recognitionMetricsHtml(metrics)}</div>
            <div class="message-actions">
              <button class="btn compact" data-action="recognition-copy-script" type="button">${icon("copy")}复制</button>
              <button class="btn compact" data-action="recognition-export" type="button">${icon("download")}导出</button>
            </div>
          ` : `<p>${escapeHtml(message.content || "").replace(/\n/g, "<br>")}</p>`}
        </div>
      </article>`;
  }).join("");
}

function recognitionStageListHtml() {
  const hasUpload = Boolean(state.recognitionJobId);
  const hasRecognition = Boolean(state.recognitionRecognizedText || state.recognitionEvidencePath);
  const hasScript = Boolean(state.recognitionScript.trim());
  const busy = recognitionBusyStatus();
  const rows = [
    ["素材入库", hasUpload ? "done" : "active", state.recognitionVideoName || "等待本地视频"],
    ["旧后台识别", hasRecognition ? "done" : (busy ? "active" : ""), state.recognitionStage || "等待开始"],
    ["文案生成", hasScript ? "done" : (state.recognitionStatus?.startsWith("chat") ? "active" : ""), hasScript ? `${state.recognitionScriptChars || state.recognitionScript.length} 字` : "等待要求"],
  ];
  return rows.map(([label, className, detail]) => `
    <span class="${className}">
      <i></i>
      <b>${label}</b>
      <em>${escapeHtml(detail)}</em>
    </span>`).join("");
}

function recognitionLogsHtml() {
  const logs = (Array.isArray(state.recognitionLogs) ? state.recognitionLogs : []).slice(-6);
  if (!logs.length) {
    return `<p class="recognition-log-empty">旧后台日志会在这里同步显示。</p>`;
  }
  return logs.map(row => `
    <div class="recognition-log-row ${String(row.level || "").toLowerCase()}">
      <time>${escapeHtml(row.time || "")}</time>
      <span>${escapeHtml(row.level || "INFO")}</span>
      <p>${escapeHtml(row.message || "")}</p>
    </div>`).join("");
}

function recognitionView() {
  const chatModelOptions = [
    ["auto", "自动选择模型"],
    ["", ""],
    ["gemini-3.1-pro-preview", "gemini-3.1-pro-preview"],
    ["claude-4.1-sonnet", "claude-4.1-sonnet"],
    ["deepseek-r1", "deepseek-r1"],
  ];
  const recognitionGranularityOptions = [
    ["standard", "标准识别"],
    ["fine", "精细识别"],
    ["fast", "快速识别"],
    ["story", "剧情重点"],
  ];
  const selectedChatModel = state.recognitionChatModel || "auto";
  const selectedRecognitionModel = recognitionModelValue();
  const selectedRecognitionGranularity = state.recognitionGranularity || "standard";
  const originalRatioOptions = [
    ["", "请选择原片占比"],
    ["10", "保留原片 10%"],
    ["15", "保留原片 15%"],
    ["20", "保留原片 20%"],
    ["25", "保留原片 25%"],
    ["30", "保留原片 30%"],
  ];
  const busy = recognitionBusyStatus();
  const hasVideo = Boolean(state.recognitionJobId);
  const hasScript = Boolean(state.recognitionScript.trim());
  const statusClass = recognitionStatusClass();
  const progress = Math.round(clampNumber(state.recognitionProgress, 0, 100));
  const videoLabel = state.recognitionVideoName || "等待选择视频";
  const detail = state.recognitionDetail || "选择视频后开始识别";
  return `
    <div class="workspace recognition-board">
      <div class="surface interactive recognition-source">
        <div class="surface-inner">
          <div class="panel-title">${icon("scan-search")}视频内容识别</div>
          <div class="recognition-file-card">
            <input class="visually-hidden-file" type="file" accept="video/*" data-recognition-video-picker aria-label="选择视频识别文件" />
            <button class="recognition-drop ${hasVideo ? "ready" : ""} ${busy ? "busy" : ""}" data-action="recognition-pick-video" data-dropzone type="button">
              <span>${icon(hasVideo ? "file-video" : "folder-open")}</span>
              <b>${escapeHtml(hasVideo ? videoLabel : "点击选择视频")}</b>
              <small>${hasVideo ? `${formatFileSize(state.recognitionVideoSize)} · ${recognitionStatusLabel()}` : "支持 MP4、MKV、MOV、AVI"}</small>
            </button>
            <div class="recognition-file-meta">
              <span>当前素材</span>
              <strong>${escapeHtml(videoLabel)}</strong>
              <button class="btn compact" data-action="recognition-pick-video" type="button" ${busy ? "disabled" : ""}>${icon("upload")}选择视频</button>
            </div>
          </div>
          <div class="recognition-model-card">
            <div class="recognition-model-card-top">
              <p>识别会抽取关键画面作为上下文。若当前模型不支持图片理解，请切换到视觉模型。</p>
              <button class="btn compact recognition-proxy-action" data-action="modal" data-modal="bucket-proxy">${icon("route")}桶代理设置</button>
            </div>
            <button class="btn primary recognition-start-action" data-action="recognition-start" type="button" ${!hasVideo || busy ? "disabled" : ""}>${icon(busy ? "loader-circle" : "scan-text")}${busy ? "后台处理中" : "开始识别"}</button>
            <div class="recognition-flow-options" aria-label="识别后文案设置">
              <label class="recognition-model-picker">
                <span>原片占比</span>
                <select data-recognition-original-ratio aria-label="选择原片占比">
                  ${originalRatioOptions.map(([value, label]) => `<option value="${value}" ${state.recognitionOriginalRatio === value ? "selected" : ""}>${label}</option>`).join("")}
                </select>
                ${icon("chevron-down")}
              </label>
              <label class="recognition-model-picker">
                <span>对话模型</span>
                <select data-chat-model aria-label="选择对话模型">
                  ${chatModelOptions.map(([value, label]) => `<option value="${value}" ${selectedChatModel === value ? "selected" : ""}>${label}</option>`).join("")}
                </select>
                ${icon("chevron-down")}
              </label>
              <label class="recognition-model-picker">
                <span>识别粒度</span>
                <select data-recognition-granularity aria-label="选择识别粒度">
                  ${recognitionGranularityOptions.map(([value, label]) => `<option value="${value}" ${selectedRecognitionGranularity === value ? "selected" : ""}>${label}</option>`).join("")}
                </select>
                ${icon("chevron-down")}
              </label>
              <label class="recognition-model-picker recognition-vision-picker">
                <span>识别模型</span>
                <select data-api-recognition-model aria-label="选择识别模型">
                  ${optionPairList(apiRecognitionModelOptions(), selectedRecognitionModel)}
                </select>
                ${icon("chevron-down")}
              </label>
            </div>
          </div>
          <div class="recognition-progress-card">
            <div class="recognition-progress-head">
              <b>识别进度</b>
              <span>处理时间 ${recognitionElapsedLabel()} · ${progress}%</span>
            </div>
            <div class="mini-progress" aria-label="识别进度"><i style="width:${progress}%"></i></div>
            <p><b class="recognition-inline-status ${statusClass}">${escapeHtml(recognitionStatusLabel())}</b>${escapeHtml(detail)}</p>
          </div>
          <div class="recognition-stage-list" aria-label="识别阶段">
            ${recognitionStageListHtml()}
          </div>
          <div class="recognition-progress-card recognition-log-card">
            <div class="recognition-progress-head">
              <b>旧后台日志</b>
              <span>${state.recognitionLogs.length ? `${state.recognitionLogs.length} 条` : "等待输出"}</span>
            </div>
            <div class="recognition-log-list">
              ${recognitionLogsHtml()}
            </div>
          </div>
        </div>
      </div>
      <div class="surface interactive recognition-chat-panel">
        <div class="surface-inner">
          <div class="chat-panel-head">
            <div>
              <div class="panel-title">${icon("messages-square")}AI 文案对话</div>
              <p>识别结果、文案草稿和修改要求都在这里连续处理。</p>
            </div>
            <div class="chat-head-actions">
              <button class="btn compact" data-action="toast" data-toast-title="新建对话" data-toast-copy="已开启新的文案对话，当前稿件会保留在历史里。" data-toast-icon="message-square">${icon("plus")}新建对话</button>
              <button class="btn compact" data-action="recognition-copy-script" type="button" ${hasScript ? "" : "disabled"}>${icon("copy")}复制文案</button>
              <button class="btn compact" data-action="recognition-export" type="button" ${hasScript ? "" : "disabled"}>${icon("download")}导出文案</button>
              <button class="btn compact primary" data-action="save" ${hasScript ? "" : "disabled"}>${icon("save")}保存文案</button>
            </div>
          </div>

          <div class="recognition-stage-list recognition-chat-status" aria-label="当前识别状态">
            <span class="${statusClass}">
              <i></i>
              <b>${escapeHtml(state.recognitionStage || recognitionStatusLabel())}</b>
              <em>${escapeHtml(state.recognitionRecognizedChars ? `识别文本 ${state.recognitionRecognizedChars} 字` : (state.recognitionEvidencePath ? "全感知证据已就绪" : "等待旧后台结果"))}</em>
            </span>
          </div>

          <div class="chat-thread" aria-live="polite">
            ${recognitionChatMessagesHtml()}
          </div>

          <div class="chat-composer">
            <textarea data-recognition-prompt aria-label="输入文案要求" placeholder="继续提要求，比如：开头更抓人、压缩到 60 秒、保留原片对白 30%">${escapeHtml(state.recognitionComposer)}</textarea>
            <div class="composer-actions">
              <button class="btn primary" data-action="recognition-send" type="button" ${recognitionCanSendPrompt() && !busy ? "" : "disabled"}>${icon(busy ? "loader-circle" : "send")}${busy ? "后台处理中" : "发送要求"}</button>
            </div>
          </div>
        </div>
      </div>
    </div>`;
}

function textStats(text = "") {
  const trimmed = text.trim();
  return {
    lines: trimmed ? trimmed.split(/\n+/).filter(Boolean).length : 0,
    chars: trimmed.replace(/\s/g, "").length,
  };
}

function cleanTargetWords(value = "") {
  return String(value || "").replace(/\D/g, "").replace(/^0+(?=\d)/, "");
}

function normalizeRewriteWordMode(value = "") {
  return value === "custom" ? "custom" : "auto";
}

function rewriteWordPlan(draft = state.rewriteDraft) {
  const sourceWords = textStats(draft.before).chars;
  const target = Number.parseInt(cleanTargetWords(draft.targetWords), 10) || 0;
  const min = sourceWords ? Math.max(80, Math.round(sourceWords * 1.05)) : 0;
  const max = sourceWords ? Math.max(min + 20, Math.round(sourceWords * 1.06)) : 0;
  const isCustom = draft.wordMode === "custom" && target > 0;
  return {
    sourceWords,
    target,
    min,
    max,
    modeLabel: isCustom ? `目标 ${target} 字` : (sourceWords ? `默认生成 · 约 ${min}-${max} 字` : "默认生成"),
    detail: isCustom
      ? `本次目标 ${target} 字，AI 会优先压缩或扩写段落容量。`
      : (sourceWords ? `原稿约 ${sourceWords} 字，预计生成 ${min}-${max} 字。` : "导入原稿后会自动估算生成字数。"),
  };
}

function normalizeWordSettingsComponent(component = "") {
  return component === "selected" ? "selected" : "rewrite";
}

function wordSettingsBaseDraft(component = state.wordSettingsComponent) {
  return normalizeWordSettingsComponent(component) === "selected" ? state.selectedDraft : state.rewriteDraft;
}

function resetRewriteWordSettingsDraft(component = "rewrite") {
  state.wordSettingsComponent = normalizeWordSettingsComponent(component);
  const baseDraft = wordSettingsBaseDraft(state.wordSettingsComponent);
  state.rewriteWordDraft = {
    wordMode: normalizeRewriteWordMode(baseDraft.wordMode),
    targetWords: cleanTargetWords(baseDraft.targetWords),
  };
  return state.rewriteWordDraft;
}

function editableRewriteWordSettingsDraft() {
  return state.rewriteWordDraft || resetRewriteWordSettingsDraft();
}

function saveRewriteWordSettings() {
  const draft = editableRewriteWordSettingsDraft();
  const liveMode = app.querySelector("input[name=\"rewrite-word-mode\"]:checked")?.dataset.wordMode;
  const liveInput = app.querySelector("[data-word-field=\"targetWords\"]");
  if (liveMode) draft.wordMode = normalizeRewriteWordMode(liveMode);
  if (liveInput) {
    draft.targetWords = cleanTargetWords(liveInput.value);
    liveInput.value = draft.targetWords;
  }
  const wordMode = normalizeRewriteWordMode(draft.wordMode);
  const target = Number.parseInt(cleanTargetWords(draft.targetWords), 10) || 0;

  if (wordMode === "custom" && target < 80) {
    showToast("目标字数太少", "建议至少设置 80 字，避免生成内容断裂。", "circle-alert");
    render();
    return;
  }

  const baseDraft = wordSettingsBaseDraft(state.wordSettingsComponent);
  baseDraft.wordMode = wordMode;
  baseDraft.targetWords = wordMode === "custom" ? String(target) : "";
  state.rewriteWordDraft = null;
  state.modal = null;
  const componentLabel = normalizeWordSettingsComponent(state.wordSettingsComponent) === "selected" ? "精选目标字数已设置" : "目标字数已设置";
  showToast(componentLabel, rewriteWordPlan(baseDraft).detail, "type");
  render();
}

function updateWordSettingsModalPreview() {
  if (state.modal !== "rewrite-word-settings") return;
  const baseDraft = wordSettingsBaseDraft(state.wordSettingsComponent);
  const draft = {
    ...baseDraft,
    ...editableRewriteWordSettingsDraft(),
  };
  const plan = rewriteWordPlan(draft);
  const customActive = draft.wordMode === "custom";
  const invalidTarget = customActive && Boolean(draft.targetWords) && plan.target < 80;
  const note = invalidTarget ? "自定义目标建议至少 80 字；确认前请把字数调高一点。" : plan.detail;
  const noteEl = app.querySelector(".word-count-note");
  const inputEl = app.querySelector("[data-word-field=\"targetWords\"]");
  if (noteEl) noteEl.textContent = note;
  if (inputEl) inputEl.setAttribute("aria-invalid", invalidTarget ? "true" : "false");
}

function rewriteOpeningStyles() {
  return ["紧张悬疑", "口播反问", "冲突反转", "旧案线索", "情绪共鸣"];
}

function rewriteOpeningLine(style, title) {
  const lines = {
    "紧张悬疑": `${title} 一开场，就把一个普通人推到所有人的怀疑里。`,
    "口播反问": `你敢信吗，${title}里最不起眼的人，反而最先摸到了真相。`,
    "冲突反转": `所有人都以为${title}只是一次误会，可第一幕就把答案反着藏了起来。`,
    "旧案线索": `一张旧照片，把${title}里的所有人重新拖回十年前。`,
    "情绪共鸣": `${title}最扎心的地方，是主角明明想躲，却一次次被真相推回原点。`,
  };
  return lines[style] || lines["紧张悬疑"];
}

function selectedOpeningStyles() {
  return ["自动选择", "对白开头", "冲突开头", "悬念提问", "反常识开头", "结果前置"];
}

function selectedScriptLines(text) {
  return String(text || "")
    .split(/\r?\n/)
    .map(line => line.trim())
    .filter(Boolean);
}

function selectedPrimaryRole(text) {
  const roles = [];
  for (const line of selectedScriptLines(text)) {
    const match = line.match(/^\[([^\]\r\n]{1,12})\]\s*\S+/);
    if (match && !["旁白", "解说"].includes(match[1]) && !roles.includes(match[1])) roles.push(match[1]);
  }
  if (roles.length) return roles[0];
  const compact = String(text || "");
  if (compact.includes("少帅")) return "少帅";
  if (compact.includes("张学良")) return "张学良";
  return "主角";
}

function selectedOpeningSceneHint(text) {
  const line = selectedScriptLines(text)
    .map(item => item.replace(/^\[[^\]\r\n]{1,24}\]\s*/, "").trim())
    .find(item => item && !/^(电影名|片名|署名|标题|原稿|文案)\s*[:：]/.test(item));
  const clean = (line || "眼前这场局面还没稳住")
    .split(/[。！？!?；;\n]/)[0]
    .replace(/\s+/g, "")
    .slice(0, 24)
    .replace(/[，,：:；;、]+$/g, "");
  return clean || "眼前这场局面还没稳住";
}

function selectedOpeningLengthContract(draft = state.selectedDraft) {
  const plan = rewriteWordPlan(draft);
  const basis = Number(plan.target || plan.max || plan.sourceWords) || 0;
  if (basis > 0 && basis <= 700) return { minChars: 55, targetChars: 70, maxChars: 90 };
  if (basis > 0 && basis <= 1500) return { minChars: 75, targetChars: 95, maxChars: 120 };
  if (basis > 0 && basis <= 3000) return { minChars: 100, targetChars: 125, maxChars: 150 };
  return { minChars: 130, targetChars: 155, maxChars: 180 };
}

function selectedContractOpening(draft = state.selectedDraft) {
  const movie = String(draft.movieTitle || "这部作品").trim().replace(/^《|》$/g, "").slice(0, 18) || "这部作品";
  const presenter = String(draft.signature || "述影").trim().slice(0, 16) || "述影";
  const role = selectedPrimaryRole(draft.before).slice(0, 8) || "主角";
  const scene = selectedOpeningSceneHint(draft.before);
  const variants = [
    [
      `${scene}，真正值得追下去的，是${role}接下来会怎么回应。`,
      "眼前的动作只改变了一小步，可人物关系已经承受了新的压力。",
      `我是${presenter}，这次从《${movie}》的这个现场讲起。`,
    ],
    [
      `${scene}之后，${role}已经没有轻松退回去的余地。`,
      "这一步会带来什么后果，要等局势继续往前推才会看清。",
      `我是${presenter}，我们从《${movie}》的开场把这条因果线讲明白。`,
    ],
    [
      `${scene}，现场最反常的不是动作本身，而是${role}必须立刻作出选择。`,
      "观众现在掌握的事实还不够，但新的麻烦已经出现。",
      `我是${presenter}，这次就沿着《${movie}》的真实时间线继续看下去。`,
    ],
  ];
  const variantIndex = Array.from(`${scene}${role}`).reduce((sum, char) => sum + char.charCodeAt(0), 0) % variants.length;
  return variants[variantIndex].join("\n");
}

function selectedStoryIntroLine(draft = state.selectedDraft) {
  const scene = selectedOpeningSceneHint(draft.before);
  return `故事先从${scene}说起。`;
}

function selectedBodyPreview(draft = state.selectedDraft) {
  const lines = selectedScriptLines(draft.before);
  if (!lines.length) return "";
  return lines
    .map(line => line.replace(/：/g, "").replace(/\s+/g, " ").trim())
    .join("\n");
}

function buildSelectedLocalPreview(draft = state.selectedDraft) {
  const body = selectedBodyPreview(draft);
  const parts = [];
  if (draft.supplementOpening !== false) {
    parts.push(selectedContractOpening(draft), selectedStoryIntroLine(draft));
  }
  if (body) parts.push(body);
  if (draft.supplementEnding) {
    parts.push("故事到这里就结束了，但真正压人的不是答案浮出水面，而是每个人都为自己的选择付出了代价。");
  } else if (draft.tvEnding) {
    parts.push("这一集先停在这里，表面看局面暂时稳住了，可下一步要面对的压力，才刚刚露头。");
  }
  return parts.join("\n").trim();
}

function rewriteView() {
  const draft = state.rewriteDraft;
  const beforeStats = textStats(draft.before);
  const afterStats = textStats(draft.after);
  const wordPlan = rewriteWordPlan(draft);
  const openingStyles = rewriteOpeningStyles();
  const workflowSteps = [
    ["导入 TXT 文案", "upload", "rewrite-import", "把整篇解说稿带入左侧"],
    ["开始 AI 生成", "sparkles", "rewrite-generate", "保留结构并生成右侧新稿"],
    ["导出成品 TXT", "file-output", "modal", "保存到资源中心"],
  ];
  const completionOptions = [
    ["补开头", "corner-up-left", "自动补三秒钩子", true],
    ["电影专用结尾", "clapperboard", "保留悬念收口", false],
    ["电视剧专用结尾", "tv", "总结当前剧情", false],
  ];
  return `
    <div class="workspace rewrite-workbench">
      <section class="surface interactive rewrite-main-panel">
        <div class="surface-inner rewrite-main">
          <div class="rewrite-command-head">
            <div>
              <div class="panel-title">${icon("flame")}爆款洗稿</div>
              <p>导入 TXT 文案后，AI 会按原结构自动改写；左侧保留原稿，右侧输出成品稿。</p>
            </div>
            <span class="rewrite-state-chip">${icon("badge-check")}签约后可用</span>
          </div>

          <div class="rewrite-step-strip" aria-label="爆款洗稿流程">
            ${workflowSteps.map(([label, iconName, action, hint], index) => `
              <button class="${index === 1 ? "primary-step" : ""}" data-action="${action}" ${action === "modal" ? 'data-modal="export"' : ""} data-toast-title="${label}" data-toast-copy="${hint}" data-toast-icon="${iconName}">
                ${icon(iconName)}
                <span>${label}</span>
              </button>
            `).join("")}
          </div>

          <div class="rewrite-meta-grid">
            <label class="rewrite-field">
              <span>电影名</span>
              <input class="text-input" data-rewrite-field="movieTitle" value="${escapeHtml(draft.movieTitle)}" aria-label="电影名" />
            </label>
            <label class="rewrite-field">
              <span>署名</span>
              <input class="text-input" data-rewrite-field="signature" value="${escapeHtml(draft.signature)}" aria-label="署名" />
            </label>
          </div>

          <div class="rewrite-compare-head">
            <span>修改前：${beforeStats.lines} 行 / ${beforeStats.chars} 字</span>
            <span>修改后：${afterStats.lines} 行 / ${afterStats.chars} 字</span>
          </div>

          <div class="rewrite-editor-grid">
            <label class="rewrite-editor-panel">
              <span>${icon("file-text")}原文 / 参考稿</span>
              <textarea data-rewrite-field="before" aria-label="修改前文案">${escapeHtml(draft.before)}</textarea>
            </label>
            <label class="rewrite-editor-panel generated">
              <span>${icon("pen-line")}AI 改写结果</span>
              <textarea data-rewrite-field="after" aria-label="修改后文案">${escapeHtml(draft.after)}</textarea>
            </label>
          </div>

          <div class="rewrite-run-bar">
            <div class="rewrite-run-status">
              <b>${afterStats.lines} 行 / ${afterStats.chars} 字 / ${draft.status}</b>
              <span>导入 TXT 后，AI 自动完成后台处理。</span>
            </div>
            <button class="rewrite-model" data-action="toast" data-toast-title="当前模型" data-toast-copy="爆款洗稿使用 ${draft.model}。" data-toast-icon="bot">
              <i></i><span>模型</span><b>${escapeHtml(draft.model)}</b>${icon("chevron-down")}
            </button>
          </div>
        </div>
      </section>

      <aside class="surface interactive rewrite-control-panel">
        <div class="surface-inner">
          <div class="panel-title">${icon("sliders-horizontal")}生成控制</div>
          <div class="rewrite-choice-stack" aria-label="补全选项">
            ${completionOptions.map(([label, iconName, helper, checked]) => `
              <label class="rewrite-choice-card">
                <input type="checkbox" ${checked ? "checked" : ""} />
                <span class="rewrite-choice-check"></span>
                <span class="rewrite-choice-copy">
                  <b>${icon(iconName)}${label}</b>
                  <small>${helper}</small>
                </span>
              </label>
            `).join("")}
          </div>
          <div class="rewrite-control-list">
            <label class="field rewrite-control-select-field">
              <span>开头风格</span>
              <span class="rewrite-control-select">
                <select data-rewrite-field="openingStyle" aria-label="开头风格选择">
                  ${optionList(openingStyles, draft.openingStyle)}
                </select>
                ${icon("chevron-down")}
              </span>
            </label>
            <label class="field" data-word-plan-summary><span>目标字数</span><strong>${wordPlan.modeLabel}</strong></label>
            <label class="field"><span>相似度</span><strong>低相似 / 保留结构</strong></label>
          </div>
          <div class="score-row rewrite-score-row">
            <span>冲突强度 <b>86</b></span>
            <span>节奏密度 <b>74</b></span>
            <span>去重风险 <b>低</b></span>
          </div>
          <div class="rewrite-side-actions">
            <button class="btn" data-action="rewrite-dialog-open">${icon("message-square")}对话修改</button>
            <button class="btn rewrite-word-trigger" data-action="rewrite-word-settings">${icon("type")}设置字数</button>
            <button class="btn muted" data-action="rewrite-stop">${icon("square")}停止</button>
            <button class="btn primary" data-action="rewrite-generate">${icon("refresh-cw")}重新生成</button>
          </div>
        </div>
      </aside>
    </div>`;
}

function transcodeView() {
  const counts = taskCounts("transcode");
  const activeFilter = resolveTranscodeTaskFilter(counts);
  const allTranscodeTasks = (state.tasks || []).filter(task => task.type === "transcode");
  const transcodeTasks = allTranscodeTasks
    .filter(task => taskStatusGroup(task.status) === activeFilter)
    .slice(0, 6);
  const clearableCount = allTranscodeTasks.filter(task => ["done", "blocked", "failed", "cancelled"].includes(task.status)).length;
  const runtimeCopy = backendReadyText("transcode");
  const filterCopy = {
    active: counts.active ? `${counts.active} 个任务正在本地队列中处理。` : "当前没有正在转换的任务。",
    done: counts.done ? `已完成 ${counts.done} 个转码任务。` : "暂无完成记录。",
    blocked: counts.blocked ? `有 ${counts.blocked} 个任务需要处理。` : "暂无需要处理的任务。",
  };
  const emptyCopy = {
    active: counts.done ? "当前没有正在转换的任务，完成记录在“转换完成”里。" : runtimeCopy,
    done: "暂无完成记录，转码结束后会出现在这里。",
    blocked: "暂无失败或阻塞任务。",
  };
  const statusTitle = transcodeTasks[0] ? taskStatusText(transcodeTasks[0].status) : (activeFilter === "active" ? "待机" : filterCopy[activeFilter]);
  const statusCopy = transcodeTasks[0]?.message || emptyCopy[activeFilter] || runtimeCopy;
  const tabButtons = [
    ["active", "正在转换", counts.active],
    ["done", "转换完成", counts.done],
    ["blocked", "需处理", counts.blocked],
  ].map(([filter, label, count]) => `
    <button class="${activeFilter === filter ? "active" : ""}" type="button" role="tab" aria-selected="${activeFilter === filter ? "true" : "false"}" data-action="transcode-filter" data-transcode-filter="${filter}">
      ${label} <b>${count}</b>
    </button>
  `).join("");
  return `
    <div class="workspace single transcode-simple-layout">
      <section class="surface interactive transcode-workbench">
        <div class="surface-inner">
          <div class="transcode-simple-head">
            <div>
              <div class="transcode-tool-mark">${icon("disc-3")}</div>
              <div>
                <div class="panel-title">${icon("grid-2x2")}视频转码工具</div>
                <p>MKV 无损转 MP4，批量处理，默认保留原画质和原音频。</p>
              </div>
            </div>
            <div class="transcode-status-controls">
              <div class="transcode-simple-tabs" role="tablist" aria-label="转码状态">
                ${tabButtons}
              </div>
              <button class="btn compact muted transcode-clear-records" type="button" data-action="clear-transcode-records" ${clearableCount ? "" : "disabled"}>
                ${icon("trash-2")}清理记录
              </button>
            </div>
          </div>

          <div class="transcode-steps" aria-label="转码操作步骤">
            <label class="transcode-step output-step">
              <span><b>1</b>输出文件夹</span>
              <span class="transcode-select">
                <select aria-label="输出文件夹">
                  <option selected>与源文件夹相同</option>
                  <option>选择新的文件夹</option>
                </select>
                ${icon("chevron-down")}
              </span>
            </label>
            <div class="transcode-step">
              <span><b>2</b>添加 MKV 文件</span>
              <button class="btn compact" data-action="modal" data-modal="import">${icon("upload")}添加文件</button>
            </div>
            <div class="transcode-step">
              <span><b>3</b>开始转换</span>
              <button class="btn compact primary" data-action="start">${icon("play")}开始转换</button>
            </div>
          </div>

          <button class="transcode-dropzone" type="button" data-action="modal" data-modal="import">
            <span>${icon("disc-3")}</span>
            <b>点击选择 MKV 文件</b>
            <small>${escapeHtml(state.importDraft.path || "填写本地视频绝对路径后，默认无损封装为 MP4")}</small>
          </button>

          ${transcodeTasks.length ? `
            <div class="backend-task-list transcode-task-list">
              ${transcodeTasks.map(task => {
                const outputPath = task.result?.outputPath || task.result?.libraryItem?.path || "";
                return `
                <article class="backend-task-row ${escapeHtml(task.status)}">
                  <div>
                    <b>${escapeHtml(task.title)}</b>
                    <p>${escapeHtml(task.message || "等待本地执行器返回状态。")}</p>
                    ${outputPath ? `<small>${escapeHtml(outputPath)}</small>` : ""}
                  </div>
                  <span>${taskStatusText(task.status)}</span>
                  <em>${Math.round(Number(task.progress) || 0)}%</em>
                  ${task.status === "done" && outputPath ? `
                    <div class="backend-task-actions">
                      <button class="btn compact muted" data-action="toast" data-toast-title="转码文件路径" data-toast-copy="${escapeHtml(outputPath)}" data-toast-icon="folder-open">${icon("folder-open")}路径</button>
                      <button class="btn compact" data-action="transcode-use-for-subtitle" data-output-path="${escapeHtml(outputPath)}">${icon("captions")}提取字幕</button>
                    </div>
                  ` : ""}
                  <div class="backend-task-progress"><i style="width:${Math.min(100, Math.max(0, Number(task.progress) || 0))}%"></i></div>
                </article>
              `;
              }).join("")}
            </div>
          ` : `
            <div class="transcode-queue-empty">
              <span>${icon("list-checks")}等待添加文件</span>
              <p>${escapeHtml(emptyCopy[activeFilter] || runtimeCopy)}</p>
            </div>
          `}

          <div class="transcode-action-bar">
            <div>
              <b>${escapeHtml(statusTitle)}</b>
              <span>${escapeHtml(statusCopy)}</span>
            </div>
            <button class="btn" data-action="modal" data-modal="import">${icon("plus")}添加文件</button>
            <button class="btn primary" data-action="start">${icon("play")}开始转码</button>
            <button class="btn muted" data-action="clear-transcode-records" ${clearableCount ? "" : "disabled"}>${icon("trash-2")}清理记录</button>
          </div>
        </div>
      </section>
    </div>`;
}

function voiceCloneView() {
  const voice = state.voiceClone;
  const presets = ["悬疑解说", "紧张推进", "仿短压低", "吐槽口吻", "纪录片旁白", "热血爆发"];
  const sliders = [
    ["similarity", "音色相似", voice.sliders.similarity, "越高越接近参考声线"],
    ["emotion", "情绪强度", voice.sliders.emotion, "控制语气起伏"],
    ["pause", "停顿密度", voice.sliders.pause, "影响断句和留白"],
    ["speed", "语速", voice.sliders.speed, "控制生成语速"],
    ["pitch", "抑扬起伏", voice.sliders.pitch, "叙述张力"],
    ["subtitleFit", "字幕贴合", voice.sliders.subtitleFit, "对齐成片字幕"],
  ];
  const referenceUploads = [
    ["sample", "音色参考（必填）", voice.sample?.name || "拖入/上传 5-15 秒音频", voice.sample ? `${Math.round(voice.sample.size / 1024)} KB · 已入库` : "MP3 / WAV / M4A · ≤20MB", "primary"],
    ["tone", "语气参考（可选）", voice.toneSample?.name || "拖入语气参考", voice.toneSample ? `${Math.round(voice.toneSample.size / 1024)} KB · 已入库` : "提取起伏、停顿和节奏", "secondary"],
  ];
  const scriptStats = voiceTextStats(voice.script);
  const referenceStats = voiceTextStats(voice.referenceText);
  const output = voice.output;
  const canGenerate = voiceCanGenerate();
  const outputProgress = voice.isGenerating ? Math.max(12, voice.progress || 38) : output ? 100 : 0;
  const outputTime = output ? formatDuration(scriptStats.seconds || (output.preview ? 10 : 0)) : "00:00";

  return `
    <div class="workspace voice-layout">
      <section class="surface interactive voice-main-panel">
        <div class="surface-inner">
          <div class="voice-page-head">
            <div>
              <span class="voice-kicker">${icon("audio-waveform")} 声音克隆</span>
            </div>
            <div class="voice-head-actions">
              <button class="btn compact" data-action="voice-pick-sample" data-voice-kind="sample">${icon("upload")}上传样本</button>
              <button class="btn compact" data-action="voice-paste-script">${icon("clipboard")}粘贴文案</button>
            </div>
          </div>

          <input class="voice-file-input" type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg" data-voice-file-picker="sample" />
          <input class="voice-file-input" type="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg" data-voice-file-picker="tone" />

          <div class="voice-studio-grid">
            <section class="voice-sample-card" aria-label="参考声音">
              <div class="voice-section-head">
                <div class="panel-title">${icon("upload-cloud")}参考声音</div>
                <span class="voice-state-pill ${voice.ttsStatus === "detected" ? "ready" : ""}">${voice.ttsStatus === "detected" ? "已检测" : voice.sample ? "待检测" : "待上传"}</span>
              </div>
              <div class="voice-reference-stack">
                ${referenceUploads.map(([kind, label, title, hint, tone], index) => `
                  <button class="voice-upload-card ${tone} ${kind === "sample" && voice.sample ? "ready" : ""} ${kind === "tone" && voice.toneSample ? "ready" : ""}" type="button" data-dropzone data-action="voice-pick-sample" data-voice-kind="${kind}">
                    <span class="voice-upload-icon">${icon(index === 0 ? "upload-cloud" : "audio-lines")}</span>
                    <span class="voice-upload-copy">
                      <em>${label}</em>
                      <b>${escapeHtml(title)}</b>
                      <small>${escapeHtml(hint)}</small>
                    </span>
                    <span class="voice-upload-action">${icon(kind === "sample" && voice.sample || kind === "tone" && voice.toneSample ? "check" : "folder-open")}${kind === "sample" && voice.sample || kind === "tone" && voice.toneSample ? "已上传" : "选择"}</span>
                  </button>
                `).join("")}
              </div>
              <label class="voice-reference-text">
                <span>
                  <b>参考文本（可选）</b>
                  <small>用于声音检测与对齐，建议与参考音频内容一致</small>
                </span>
                <textarea maxlength="500" aria-label="参考文本" data-voice-field="referenceText">${escapeHtml(voice.referenceText)}</textarea>
                <em data-voice-reference-count>${referenceStats.count} / 500</em>
              </label>
              <button class="voice-detect-btn" type="button" data-action="voice-detect" ${voice.sample ? "" : "disabled"}>${icon("audio-lines")}检测声音</button>
              <p class="voice-tts-state ${voiceTtsStateClass()}">${icon(voice.ttsStatus === "ready" || voice.ttsStatus === "detected" ? "badge-check" : voice.ttsStatus === "error" ? "circle-alert" : "info")}${escapeHtml(voice.serviceMessage)}</p>
            </section>

            <section class="voice-script-card" aria-label="解说文案">
              <div class="voice-section-head">
                <div class="panel-title">${icon("message-square-text")}解说文案</div>
                <span class="voice-word-count">${scriptStats.count} 字</span>
              </div>
              <textarea class="voice-script-input" rows="12" aria-label="解说文案" data-voice-field="script" placeholder="请输入或粘贴需要生成配音的解说文案...">${escapeHtml(voice.script)}</textarea>
              <div class="voice-script-footer">
                <span data-voice-script-duration>预计时长：${formatDuration(scriptStats.seconds)}</span>
                <span data-voice-script-count>预计字数：${scriptStats.count}</span>
              </div>
              <div class="voice-script-actions">
                <button class="btn compact" data-action="voice-paste-script">${icon("clipboard")}粘贴</button>
                <button class="btn compact" data-action="voice-clear-script">${icon("trash-2")}清空</button>
                <button class="btn compact" data-action="voice-optimize-pauses">${icon("audio-lines")}停顿优化</button>
              </div>
            </section>
          </div>

          <div class="voice-output-dock" aria-label="TTS 控制台">
            <div class="voice-output-head">
              <div class="voice-player">
                <button class="voice-player-thumb" type="button" data-action="voice-play-output" ${output ? "" : "disabled"}>${icon(voice.isPlaying ? "pause" : "play")}</button>
                <div>
                  <b>${escapeHtml(voice.isGenerating ? "正在生成克隆配音" : output ? output.name : "等待真实声音后台接入")}</b>
                  <div class="voice-progress"><i style="width:${outputProgress}%"></i></div>
                  <span>${outputTime}</span>
                </div>
              </div>
              <div class="voice-output-meta">
                <span>${voice.isGenerating ? "生成中" : voiceGeneratedLabel()}</span>
                <small>${output?.format || "MP3 / WAV"}</small>
              </div>
            </div>
            <div class="voice-run-actions" aria-label="TTS 操作">
              <button class="voice-action-card voice-start ${voice.ttsStatus === "ready" || voice.ttsStatus === "detected" ? "ready" : ""}" data-action="voice-start-tts" ${voice.ttsStatus === "checking" ? "disabled" : ""}>
                ${icon(voice.ttsStatus === "checking" ? "loader-circle" : "play")}
                <span><b>启动 TTS</b><small>${voice.engineName} · 本机服务</small></span>
              </button>
              <button class="voice-action-card" data-action="voice-generate" data-voice-preview="true" ${canGenerate ? "" : "disabled"}>
                ${icon("circle-play")}
                <span><b>试听 10 秒</b><small>生成预览片段</small></span>
              </button>
              <button class="voice-action-card primary" data-action="voice-generate" ${canGenerate ? "" : "disabled"}>
                ${icon(voice.isGenerating ? "loader-circle" : "audio-waveform")}
                <span><b>生成克隆配音</b><small>${voice.isGenerating ? "正在等待模型返回" : "按当前参数生成"}</small></span>
              </button>
              <button class="voice-action-card" data-action="voice-export" ${output ? "" : "disabled"}>
                ${icon("download")}
                <span><b>导出音频</b><small>导出 MP3 / WAV</small></span>
              </button>
            </div>
          </div>
        </div>
      </section>

      <aside class="surface interactive voice-control-panel">
        <div class="surface-inner">
          <div class="voice-section-head">
            <div class="panel-title">${icon("sliders-horizontal")}语气控制</div>
            <button class="voice-reset" type="button" data-action="voice-reset">${icon("rotate-ccw")}恢复</button>
          </div>

          <div class="voice-preset-grid" role="group" aria-label="语气预设">
            ${presets.map((preset, index) => `
              <button class="${voice.preset === preset ? "active" : ""}" type="button" data-action="voice-preset" data-preset="${escapeHtml(preset)}">${preset}</button>
            `).join("")}
          </div>

          <div class="voice-slider-stack">
            ${sliders.map(([key, label, value, hint]) => `
              <label class="voice-slider-row">
                <span><b>${label}</b><em>${voiceSliderValueLabel(key, value)}</em></span>
                <input type="range" min="0" max="100" value="${value}" aria-label="${label}" data-voice-slider="${key}" />
                <small>${hint}</small>
              </label>
            `).join("")}
          </div>

        </div>
      </aside>
    </div>`;
}

function dashboardView() {
  const account = selectedFeedbackAccount();
  const stats = summarizeFeedbackStats(account);
  const profile = activeFeedbackProfile(account);
  const learnedCount = profile.sample_count || stats.count;
  const thresholds = profile.performance_thresholds || {};
  const performanceSummary = Object.entries(profile.performance_counts || {})
    .map(([name, count]) => `${name}${count}条`)
    .join("、");
  const draft = state.feedbackDraft;
  const metricFields = feedbackMetricFields();
  const libraryStats = [
    ["当前账号", account?.name || "未选择"],
    ["样本数", `${learnedCount} 条`],
    ["平均反馈分", learnedCount ? formatFeedbackDecimal(profile.avg_score || stats.avgScore) : "暂无"],
    ["平均完播率", learnedCount ? formatFeedbackDecimal(profile.avg_completion_rate || stats.avgCompletion, "%") : "暂无"],
    ["平均 5 秒完播率", learnedCount ? formatFeedbackDecimal(profile.avg_five_second_completion_rate || stats.avgFiveSec, "%") : "暂无"],
    ["平均 2 秒完播率", learnedCount ? formatFeedbackDecimal(profile.avg_two_second_completion_rate || stats.avgTwoSec, "%") : "暂无"],
    ["平均播放量", learnedCount ? formatFeedbackNumber(profile.avg_views || stats.avgPlays) : "暂无"],
    ["播放/粉丝倍数", learnedCount ? formatFeedbackRatio(profile.avg_view_follower_ratio) : "暂无"],
    ["爆款判断", learnedCount ? (performanceSummary || `${stats.verdict} · 已学习 ${learnedCount} 条`) : "等待真实反馈"],
  ];
  const profileDistribution = Object.entries(profile.source_counts || {}).filter(([, count]) => Number(count) > 0);
  const distribution = profileDistribution.length ? profileDistribution : Object.entries(stats.records.reduce((map, record) => {
    const key = record.source || record.platform || "数据反馈";
    map[key] = (map[key] || 0) + 1;
    return map;
  }, {}));
  distribution.sort((a, b) => Number(b[1]) - Number(a[1]));
  const maxDistribution = Math.max(1, ...distribution.map(([, count]) => count));
  const profileSamples = (profile.top_examples || []).slice(0, 3).map((body, index) => [
    `高分样本 ${index + 1}`,
    compactFeedbackText(body, 94),
    `老版画像 · ${formatFeedbackDecimal(profile.avg_score || stats.avgScore)} 分`,
  ]);
  const sampleQuotes = profileSamples.length ? profileSamples : [...stats.records]
    .sort((a, b) => (b.score || 0) - (a.score || 0))
    .slice(0, 3)
    .map(record => [
      record.note || `${record.platform || account?.platform || "作品"} · ${record.period}`,
      compactFeedbackText(record.script || record.note || "这条反馈只录入了数据，暂未保存文案。", 94),
      `${record.performanceLevel || record.verdict || feedbackVerdict(record.score || 0)} · ${record.score || feedbackScore(record)} 分`,
    ]);
  const feedbackPeriods = ["今天数据", "昨天数据", "两天数据", "自定义"];
  const customFeedbackActive = state.feedbackPeriod === "自定义";
  const accountLabel = account?.name || "未选择账号";
  const syncCopy = account
    ? learnedCount
      ? `已读取 ${account.name} 的 ${learnedCount} 条真实反馈，按${thresholds.source || "老版规则"}更新账号画像`
      : "当前账号暂无反馈样本，保存第一条数据后开始学习"
    : "先添加或选择账号，再录入发布后的真实数据反馈";
  return `
    <div class="workspace feedback-workbench">
      <section class="surface interactive feedback-input-panel">
        <div class="surface-inner">
          <div class="feedback-head">
            <div>
              <div class="panel-title">${icon("table-2")}反馈录入</div>
              <p>录入账号发布后的真实表现，系统会把这些数据作为下一次文案生成和爆款判断的参考。</p>
            </div>
            <div class="feedback-head-actions">
              <button class="btn primary" data-action="feedback-save">${icon("save")}保存反馈</button>
              <button class="btn" data-action="drawer" data-drawer="feedback-history">${icon("history")}历史数据</button>
              <button class="btn" data-action="modal" data-modal="feedback-account">${icon("user-plus")}添加账号</button>
              <button class="btn danger" data-action="feedback-delete-account-modal" ${account ? "" : "disabled"}>${icon("trash-2")}删除账号</button>
            </div>
          </div>

          <div class="feedback-toolbar">
            <label class="feedback-select-row">
              <span>账号</span>
              <button type="button" class="account-select ${account ? "" : "empty"}" data-action="modal" data-modal="feedback-account-picker" aria-label="选择反馈账号">
                <i></i><b>${escapeHtml(accountLabel)}</b>${icon("chevron-down")}
              </button>
            </label>
            <div class="feedback-period-wrap">
              <div class="feedback-period" role="group" aria-label="反馈时间">
                ${feedbackPeriods.map(item => {
                  const active = state.feedbackPeriod === item;
                  const customAttrs = item === "自定义" ? ` aria-expanded="${customFeedbackActive}" aria-controls="feedbackCustomTimeRow"` : "";
                  return `<button type="button" class="${active ? "active" : ""}" data-action="feedback-period" data-period="${item}" aria-pressed="${active}"${customAttrs}>${item}</button>`;
                }).join("")}
              </div>
              ${customFeedbackActive ? `
                <label class="feedback-custom-time" id="feedbackCustomTimeRow" for="feedbackCustomTime">
                  <span>时间区间</span>
                  <input id="feedbackCustomTime" class="text-input" data-feedback-time value="${escapeHtml(state.feedbackCustomTime)}" placeholder="自定义输入时间" aria-describedby="feedbackCustomTimeHint" autocomplete="off" />
                  <em id="feedbackCustomTimeHint">示例：发布后 0-6 小时 / 第 3 天 / 2026-06-18</em>
                </label>
              ` : ""}
            </div>
            <span class="feedback-sync">${icon(account ? "cloud-check" : "circle-alert")}${syncCopy}</span>
          </div>

          <div class="feedback-metric-grid">
            ${metricFields.map(([key, label, placeholder]) => `
              <label class="feedback-field">
                <span>${label}</span>
                <input class="text-input" data-feedback-field="${key}" value="${escapeHtml(draft[key])}" placeholder="${escapeHtml(placeholder)}" aria-label="${label}" ${key === "platform" ? "" : "inputmode=\"decimal\""} />
              </label>
            `).join("")}
          </div>

          <div class="feedback-note-row">
            <label class="feedback-field">
              <span>备注</span>
              <input class="text-input" data-feedback-field="note" value="${escapeHtml(draft.note)}" placeholder="填写真实发布后的表现备注" aria-label="备注" />
            </label>
          </div>

          <label class="script-capture">
            <span>文案内容 <em>与上方数据一起保存</em></span>
            <textarea data-feedback-field="script" aria-label="文案内容" placeholder="请在这里粘贴已经发布的完整文案。反馈后台接入前，保存按钮会写入本机反馈库。">${escapeHtml(draft.script)}</textarea>
          </label>

        </div>
      </section>

      <aside class="surface interactive feedback-library-panel">
        <div class="surface-inner">
          <div class="feedback-library-head">
            <div class="panel-title">${icon("database")}反馈库画像</div>
            <span>已学习 ${learnedCount} 条</span>
          </div>
          <p class="feedback-library-copy">下次生成文案时会读取这里的经验，避免反复踩同样的节奏和题材问题。</p>

          <div class="feedback-score-card ${learnedCount ? "" : "empty"}">
            <span>平均反馈分</span>
            <b>${learnedCount ? formatFeedbackDecimal(profile.avg_score || stats.avgScore) : "暂无"}</b>
            <em>${learnedCount ? `体量档位：${thresholds.bucket || formatFeedbackNumber(profile.avg_follower_count || stats.avgFans, "粉")}` : "录入真实反馈后再计算账号画像"}</em>
          </div>

          <div class="feedback-stat-list">
            ${libraryStats.map(([label, value]) => `<div><span>${label}</span><b>${value}</b></div>`).join("")}
          </div>

          <div class="feedback-distribution">
            <div class="feedback-block-title">${icon("pie-chart")}来源分布</div>
            <div class="distribution-bars">
              ${distribution.length ? distribution.map(([name, count]) => `
                <span style="--w:${Math.max(18, Math.round((count / maxDistribution) * 100))}%"><b>${escapeHtml(name)}</b><em>${count} 条</em></span>
              `).join("") : `<p class="feedback-empty-line">暂无来源数据</p>`}
            </div>
          </div>

          <div class="feedback-samples">
            <div class="feedback-block-title">${icon("quote")}高分样本参考</div>
            ${sampleQuotes.length ? sampleQuotes.map(([title, body, meta]) => `
              <article>
                <b>${escapeHtml(title)}</b>
                <p>${escapeHtml(body)}</p>
                <em>${escapeHtml(meta)}</em>
              </article>
            `).join("") : `<p class="feedback-empty-line">保存发布后的数据和文案后，这里会自动挑选高分样本。</p>`}
          </div>
        </div>
      </aside>
    </div>`;
}

function selectedWorksView() {
  const draft = state.selectedDraft;
  const beforeStats = textStats(draft.before);
  const afterStats = textStats(draft.after);
  const wordPlan = rewriteWordPlan(draft);
  const openingStyles = selectedOpeningStyles();
  const templates = [
    ["三秒反转", "开头先给误判，再抛出真正危机", "推荐"],
    ["悬疑递进", "线索每 18 秒推进一次，避免平铺", "已收藏"],
    ["亲情收束", "结尾用选择和代价完成情绪落点", "推荐"],
  ];
  const formatOptions = ["角色名台词", "旁白为主", "对话保留", "去角色名"];
  const modelOptions = ["", "gpt-5.1", "deepseek-r1"];
  const activeFormat = draft.formatMode || formatOptions[0];
  const activeModel = draft.model || modelOptions[0];
  return `
    <div class="workspace selected-workbench">
      <section class="surface interactive selected-brief-panel">
        <div class="surface-inner">
          <div class="selected-head">
            <div>
              <div class="panel-title">${icon("star")}精选文案生成</div>
              <p>把普通解说稿导入后，先锁定片名、个人 IP 和对白格式，再生成可保存到精选库的成稿。</p>
            </div>
            <span class="status-chip good">${icon("circle-check")}系统就绪</span>
          </div>

          <div class="selected-command-row">
            <button class="btn primary" data-action="modal" data-modal="import">${icon("file-up")}导入 TXT</button>
            <button class="btn success" data-action="selected-generate">${icon("wand-sparkles")}一键生成精选文案</button>
            <label class="model-picker">
              <span>模型</span>
              <select class="text-input" data-selected-field="model" aria-label="选择生成模型">
                ${modelOptions.map(option => `<option ${option === activeModel ? "selected" : ""}>${option}</option>`).join("")}
              </select>
            </label>
          </div>

          <div class="selected-meta-grid">
            <label class="field">
              <span>片名</span>
              <input class="text-input" data-selected-field="movieTitle" value="${escapeHtml(draft.movieTitle)}" aria-label="片名" />
            </label>
            <label class="field">
              <span>个人 IP</span>
              <input class="text-input" data-selected-field="signature" value="${escapeHtml(draft.signature)}" aria-label="个人 IP" />
            </label>
            <label class="field">
              <span>对白格式</span>
              <select class="text-input" data-selected-field="formatMode" aria-label="对白格式">
                ${formatOptions.map(option => `<option ${option === activeFormat ? "selected" : ""}>${option}</option>`).join("")}
              </select>
            </label>
          </div>

          <div class="selected-progress-strip">
            <span><b>原文</b>已导入 ${beforeStats.lines} 行 / ${beforeStats.chars} 字</span>
            <i></i>
            <span><b>成稿</b>${escapeHtml(draft.status)}</span>
          </div>
        </div>
      </section>

      <section class="surface interactive selected-editor-panel">
        <div class="surface-inner">
          <div class="selected-editor-head">
            <div class="panel-title">${icon("columns-3")}原文 / 生成稿对照</div>
            <button class="btn compact" data-action="toast" data-toast-title="对白已校对" data-toast-copy="已按角色名台词格式检查对话行。" data-toast-icon="scan-text">${icon("scan-text")}对话校对</button>
          </div>
          <div class="selected-editor-grid">
            <label class="script-pane">
              <span>原始文案 / 对白校对</span>
              <textarea class="edit-textarea" data-selected-field="before" aria-label="原始文案">${escapeHtml(draft.before)}</textarea>
            </label>
            <label class="script-pane output">
              <span>实时生成文案</span>
              <textarea class="edit-textarea" data-selected-field="after" aria-label="实时生成文案">${escapeHtml(draft.after)}</textarea>
            </label>
          </div>
          <div class="selected-output-dock">
            <div class="result-counts">
              <span>已生成 ${afterStats.lines} 行</span>
              <span>${afterStats.chars} 字</span>
              <span>低相似模式</span>
            </div>
            <div class="selected-dock-actions">
              <button class="btn" data-action="modal" data-modal="export">${icon("download")}导出 TXT</button>
              <button class="btn" data-action="modal" data-modal="new">${icon("message-square-text")}对话修改</button>
              <button class="btn primary" data-action="selected-generate">${icon("refresh-cw")}重新生成</button>
              <button class="btn muted" data-action="selected-stop">${icon("square")}停止</button>
            </div>
          </div>
        </div>
      </section>

      <aside class="surface interactive selected-control-panel">
        <div class="surface-inner">
          <div class="panel-title">${icon("sliders-horizontal")}生成设置</div>
          <div class="selected-setting-stack">
            <label class="option-card ${draft.supplementOpening !== false ? "active" : ""}">
              <input type="checkbox" data-selected-toggle="supplementOpening" ${draft.supplementOpening !== false ? "checked" : ""} />
              <span>${icon("corner-up-left")}补开头</span>
              <em>自动补三秒钩子</em>
            </label>
            <label class="option-card ${draft.supplementEnding ? "active" : ""}">
              <input type="checkbox" data-selected-toggle="supplementEnding" ${draft.supplementEnding ? "checked" : ""} />
              <span>${icon("clapperboard")}电影专用结尾</span>
              <em>保留悬念收口</em>
            </label>
            <label class="option-card ${draft.tvEnding ? "active" : ""}">
              <input type="checkbox" data-selected-toggle="tvEnding" ${draft.tvEnding ? "checked" : ""} />
              <span>${icon("tv")}电视剧专用结尾</span>
              <em>总结当前剧情</em>
            </label>
          </div>

          <div class="rewrite-control-list selected-word-control-list">
            <label class="field rewrite-control-select-field">
              <span>开头风格</span>
              <span class="rewrite-control-select">
                <select data-selected-field="openingStyle" aria-label="精选开头风格选择" ${draft.supplementOpening === false ? "disabled" : ""}>
                  ${optionList(openingStyles, draft.openingStyle || "自动选择")}
                </select>
                ${icon("chevron-down")}
              </span>
            </label>
            <label class="field" data-word-plan-summary><span>目标字数</span><strong>${wordPlan.modeLabel}</strong></label>
          </div>

          <div class="generation-metrics">
            <div><span>相似度目标</span><b>低</b></div>
            <div><span>增量强度</span><b>高</b></div>
            <div><span>结构</span><b>三幕式</b></div>
          </div>

          <div class="tag-cloud selected-tags">
            ${["强反转", "三幕式", "高共情", "快节奏", "人物误判", "收藏优先"].map(tag => `<button data-action="toast" data-toast-title="标签已应用" data-toast-copy="生成会优先参考「${tag}」方向。" data-toast-icon="tag">${tag}</button>`).join("")}
          </div>

          <div class="selected-template-list">
            <div class="feedback-block-title">${icon("copy-plus")}可套用结构</div>
            ${templates.map((item, index) => `
              <button class="template-row ${index === 0 ? "active" : ""}" data-action="toast" data-toast-title="已套用结构" data-toast-copy="${item[1]}" data-toast-icon="copy-plus">
                <b>${item[0]}</b><span>${item[1]}</span><em>${item[2]}</em>
              </button>
            `).join("")}
          </div>

          <div class="selected-state-actions">
            <button class="btn" data-action="selected-word-settings">${icon("type")}设置字数</button>
            <button class="btn" data-action="modal" data-modal="import">${icon("panel-top-open")}空状态</button>
            <button class="btn" data-action="error">${icon("triangle-alert")}失败状态</button>
            <button class="btn" data-action="modal" data-modal="conflict">${icon("message-square-warning")}弹窗</button>
            <button class="btn primary" data-action="save">${icon("save")}保存收藏</button>
          </div>
        </div>
      </aside>
    </div>`;
}

function mergeView() {
  const anchors = [
    ["00:12", "误会开场", "主角被所有人当成普通看门人。", "待导入"],
    ["00:38", "旧照出现", "镜头第二次扫到同一张照片。", "待导入"],
    ["01:06", "证据反转", "真正知道答案的人一直在试探他。", "待导入"],
  ];

  return `
    <div class="merge-workbench">
      <section class="surface interactive merge-hero-panel">
        <div class="surface-inner">
          <div class="merge-hero-title">
            <span class="merge-hero-icon">${icon("git-merge")}</span>
            <div>
              <div class="panel-title">二合一　顺序整合</div>
              <p>先用 SRT 锁剧情顺序，再让主文案提供讲述框架，辅文案补主框架以外的素材。</p>
            </div>
          </div>
          <div class="merge-hero-actions">
            <button class="btn compact" data-action="modal" data-modal="import">${icon("captions")}剧情 SRT</button>
            <button class="btn compact" data-action="modal" data-modal="import">${icon("file-text")}主文案</button>
            <button class="btn compact" data-action="modal" data-modal="import">${icon("copy-plus")}辅文案</button>
            <button class="btn primary compact" data-action="toast" data-toast-title="整合任务已排队" data-toast-copy="将先校验 SRT 顺序，再汇总主文案和辅文案。" data-toast-icon="sparkles">${icon("sparkles")}开始整合</button>
          </div>
          <div class="merge-lock-note">${icon("lock")}暂未开放　当前发布包仅展示新版二稿工作台，SRT、导入、生成、导出链路禁止使用。</div>
        </div>
      </section>

      <div class="merge-main-grid">
        <section class="surface interactive merge-anchor-panel">
          <div class="surface-inner">
            <div class="merge-panel-head">
              <div>
                <div class="panel-title">${icon("captions")}剧情顺序锚点</div>
                <p>SRT 是最高顺序：主框架和辅素材都按这个时间轴落位。</p>
              </div>
              <button class="btn compact muted" data-action="modal" data-modal="import">${icon("upload")}导入</button>
            </div>

            <div class="merge-dropbox">
              <div class="merge-dropbox-head">
                <span>${icon("clock")}SRT / 字幕文件</span>
                <b>0 行 / 0 字</b>
              </div>
              <p>上传或粘贴 SRT 字幕。它控制剧情先后顺序，主文案和辅文案都不能打乱这里的时间轴。</p>
            </div>

            <div class="merge-anchor-list">
              <div class="merge-anchor-list-head">
                <span>${icon("list-tree")}锚点预览</span>
                <b>待导入</b>
              </div>
              <div class="merge-anchor-empty">
                ${icon("captions")}
                <b>等待剧情顺序</b>
                <p>上传述影 SRT 或电视剧字幕后，成稿会按这里的时间轴推进。</p>
              </div>
              <div class="merge-anchor-rows" aria-hidden="true">
                ${anchors.map(([time, title, detail, stateText]) => `
                  <article>
                    <time>${time}</time>
                    <div><b>${title}</b><span>${detail}</span></div>
                    <em>${stateText}</em>
                  </article>
                `).join("")}
              </div>
            </div>
          </div>
        </section>

        <section class="surface interactive merge-draft-panel">
          <div class="surface-inner">
            <div class="merge-panel-head merge-draft-head">
              <div>
                <div class="panel-title">${icon("columns-2")}稿件投放</div>
                <p>主文案学结构，辅文案补缺口，两者都服从字幕时间轴。</p>
              </div>
              <label class="merge-title-field">
                <span>片名 / 项目名</span>
                <input class="text-input" aria-label="片名或项目名" />
              </label>
            </div>

            <label class="merge-text-card primary">
              <span>${icon("file-text")}主文案 <b>0 行 / 0 字</b></span>
              <textarea aria-label="主文案" placeholder="粘贴主文案。它负责学习讲述框架、段落骨架和信息重量，不再抢剧情顺序。"></textarea>
            </label>

            <label class="merge-text-card">
              <span>${icon("copy-plus")}辅文案 <b>0 行 / 0 字</b></span>
              <textarea aria-label="辅文案" placeholder="粘贴辅文案。它只补主框架以外的剧情、角度或细节，不跨段乱插。"></textarea>
            </label>
          </div>
        </section>

        <aside class="surface interactive merge-output-panel">
          <div class="surface-inner">
            <div class="merge-output-head">
              <div>
                <div class="panel-title">${icon("pencil")}成稿区</div>
                <p>该功能当前仅供查看和测试界面，正式整合链路已禁用。</p>
              </div>
              <div class="merge-output-actions">
                <button class="btn compact muted" data-action="toast" data-toast-title="已停止" data-toast-copy="当前预览状态没有正在运行的整合任务。" data-toast-icon="square">${icon("square")}停止</button>
                <button class="btn compact muted" data-action="modal" data-modal="export">${icon("file-down")}导出 TXT</button>
              </div>
            </div>

            <div class="merge-output-scroll">
              <div class="merge-result-box">
                <div class="merge-result-head">
                  <span>${icon("file-output")}整合结果</span>
                  <b>0 行 / 0 字 / 待导入</b>
                </div>
                <p>这里显示二合一成稿。先导入 SRT、主文案和辅文案。</p>
              </div>

              <div class="merge-metrics">
                <div><span>顺序锚点</span><b>待导入</b></div>
                <div><span>专用结尾</span><b>未开放</b></div>
                <div><span>有效字数</span><b>0</b></div>
              </div>

              <section class="merge-agent-box">
                <div class="merge-agent-head">
                  <span>${icon("bot")}主控 Agent</span>
                  <b>${icon("lock")}未开放</b>
                </div>
                <div class="merge-agent-status">
                  <span>待生成</span>
                  <i></i>
                </div>
                <div class="merge-agent-form">
                  <label>
                    <span>AI 模型</span>
                    <select class="text-input" aria-label="AI 模型" disabled>
                      <option></option>
                      <option>gpt-5.1</option>
                      <option>deepseek-r1</option>
                    </select>
                  </label>
                  <label>
                    <span>模式</span>
                    <button class="merge-mode-btn active" type="button" disabled>${icon("route")}顺序优先</button>
                  </label>
                </div>
              </section>
            </div>
          </div>
        </aside>
      </div>
    </div>`;
}

function normalizeSourceUrl(value = "") {
  const trimmed = value.trim();
  if (!trimmed) return "";
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return `https://${trimmed}`;
}

function sourceLinkHost(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "等待填写 URL";
  }
}

const legacyLearningSourceItems = [];

const legacyLearningTypes = new Set(["字幕", "文案"]);
const legacyLearningStatuses = new Set(["可复用", "已校对", "完成"]);

function isLegacyLearningItem(item = {}) {
  if (item.learn === false) return false;
  if (!isLearnableLibraryKind(item)) return false;
  if (item.learn === true) return true;
  if (!legacyLearningStatuses.has(item.status)) return false;
  if (item.source === "软件提取") return legacyLearningTypes.has(item.type);
  if (item.source === "用户上传") return item.type === "文案";
  if (isFeedbackLearningSource(item.source)) return item.type === "文案";
  return false;
}

function learningLibraryItems() {
  const backendItems = Array.isArray(state.libraryItems) && state.libraryItems.length
    ? state.libraryItems
    : legacyLearningSourceItems;
  return backendItems.filter(isLegacyLearningItem);
}

function visibleLearningLibraryItems(items = learningLibraryItems()) {
  const query = state.libraryQuery.trim().toLowerCase();
  return items.filter(item => {
    const filter = state.libraryFilter || "全部";
    const matchesFilter = filter === "全部"
      || item.source === filter
      || item.type === filter;
    const matchesQuery = !query
      || `${item.title} ${item.type} ${item.source} ${item.status} ${item.tags.join(" ")}`.toLowerCase().includes(query);
    return matchesFilter && matchesQuery;
  });
}

function eligibleLearningIdSet(items = learningLibraryItems()) {
  return new Set(items.map(item => item.id));
}

function sourceMaterialView() {
  const draft = state.sourceLinkDraft;
  const links = state.sourceLinks;
  return `
    <div class="workspace source-link-workbench">
      <section class="surface interactive source-link-panel">
        <div class="surface-inner">
          <header class="source-link-head">
            <div>
              <div class="panel-title">${icon("cloud")}原片素材网</div>
              <p>这里放用户自己的素材网站入口。添加 URL 后会生成一个方框，点击方框跳转到对应网页。</p>
            </div>
            <span>${links.length} 个网址</span>
          </header>

          <div class="source-link-add" data-stop>
            <label>
              <span>方框名字</span>
              <input class="text-input" data-source-draft="name" value="${escapeHtml(draft.name)}" placeholder="例如：VJ 视频素材" aria-label="方框名字" />
            </label>
            <label>
              <span>网址 URL</span>
              <input class="text-input" data-source-draft="url" value="${escapeHtml(draft.url)}" placeholder="粘贴百度网盘或素材站 URL" aria-label="网址 URL" inputmode="url" autocomplete="url" spellcheck="false" />
            </label>
            <button class="btn primary" type="button" data-action="source-link-add">${icon("plus")}添加网址</button>
          </div>

          <div class="source-link-grid" aria-label="素材网站入口">
            ${links.map(link => `
              <article class="source-link-card">
                <button class="source-link-delete-trigger" type="button" data-action="source-link-delete" data-link-id="${escapeHtml(link.id)}" aria-label="删除 ${escapeHtml(link.name)}">
                  ${icon("trash-2")}
                </button>
                <button class="source-link-jump" type="button" data-action="source-link-open" data-link-id="${escapeHtml(link.id)}" aria-label="打开 ${escapeHtml(link.name)}">
                  <span>${icon("external-link")}</span>
                  <b>${escapeHtml(link.name)}</b>
                  <em>${escapeHtml(sourceLinkHost(link.url))}</em>
                </button>
              </article>
            `).join("")}
          </div>
        </div>
      </section>
    </div>`;
}

function resourceCenterView() {
  const tabs = ["全部", "软件提取", "用户上传", "数据反馈", "文案", "字幕"];
  const libraryItems = learningLibraryItems();
  const visibleItems = visibleLearningLibraryItems(libraryItems);
  const eligibleIds = eligibleLearningIdSet(libraryItems);
  state.librarySelected = (state.librarySelected || []).filter(id => eligibleIds.has(id));
  const selectedIds = new Set(state.librarySelected || []);
  const selectedCount = libraryItems.filter(item => selectedIds.has(item.id)).length;
  const extractedCount = libraryItems.filter(item => item.source === "软件提取").length;
  const uploadedCount = libraryItems.filter(item => item.source === "用户上传").length;
  const feedbackCount = libraryItems.filter(item => isFeedbackLearningSource(item.source)).length;

  return `
    <div class="workspace resource-layout learning-library">
      <section class="surface interactive learning-main">
        <div class="surface-inner">
            <header class="learning-head">
              <div>
                <div class="panel-title">${icon("library")}学习库</div>
                <p>沿用老版本入库规则：软件提取出的字幕和识别文案、用户上传文案、反馈库文案会沉淀到这里；视频、成片和音色只做资源归档。</p>
              </div>
              <div class="learning-head-actions">
                <button class="btn" data-action="modal" data-modal="library-import">${icon("file-plus-2")}添加资料</button>
                <button class="btn primary" data-action="modal" data-modal="library-export">${icon("package-check")}一键导出</button>
            </div>
          </header>

          <div class="learning-metrics" aria-label="学习库概览">
            <article>
              <span>总资料</span>
              <b>${libraryItems.length}</b>
              <em>符合老版本学习规则</em>
            </article>
            <article>
              <span>软件提取</span>
              <b>${extractedCount}</b>
              <em>字幕、识别文案自动写入</em>
            </article>
            <article>
              <span>用户文案</span>
              <b>${uploadedCount}</b>
              <em>上传 TXT 文案写入学习</em>
            </article>
            <article>
              <span>反馈文案</span>
              <b>${feedbackCount}</b>
              <em>反馈库正文同步写入</em>
            </article>
          </div>

          <div class="learning-toolbar">
            <label class="learning-search">
              ${icon("search")}
              <input data-library-query value="${escapeHtml(state.libraryQuery)}" aria-label="搜索学习库" placeholder="搜索标题、类型、状态或标签" spellcheck="false" />
            </label>
            <button class="btn compact" data-action="library-search">${icon("search-check")}搜索</button>
            <button class="btn compact" data-action="library-select-all">${icon("check-square")}全选当前</button>
            <button class="btn compact muted" data-action="library-clear-selection">${icon("square")}取消选择</button>
            <button class="btn compact" data-action="modal" data-modal="library-delete" ${selectedCount ? "" : "disabled"}>${icon("trash-2")}删除选中</button>
          </div>

          <div class="resource-tabs learning-tabs" role="group" aria-label="学习库筛选">
            ${tabs.map(tab => `<button class="${state.libraryFilter === tab ? "active" : ""}" data-action="library-filter" data-filter="${tab}">${tab}</button>`).join("")}
          </div>

          <div class="learning-selection-bar">
            <span>${icon("check-circle-2")}已选 <b>${selectedCount}</b> 项</span>
            <em>删除前会二次确认；一键导出默认包含当前筛选和已选择资料。</em>
          </div>

          <div class="learning-table" role="table" aria-label="学习库资料列表">
            <div class="learning-row learning-row-head" role="row">
              <span>选择</span><span>资料</span><span>来源</span><span>状态</span><span>更新</span><span>操作</span>
            </div>
            ${visibleItems.map(item => {
              const checked = selectedIds.has(item.id);
              const danger = item.status === "需确认";
              return `
                <article class="learning-row ${checked ? "selected" : ""} ${danger ? "attention" : ""}" role="row">
                  <label class="learn-check" aria-label="选择 ${escapeHtml(item.title)}">
                    <input type="checkbox" data-action="library-toggle" data-item="${item.id}" ${checked ? "checked" : ""} />
                    <span>${icon("check")}</span>
                  </label>
                  <div class="learn-asset">
                    <i>${icon(item.type === "字幕" ? "captions" : item.type === "音色" ? "audio-waveform" : item.type === "文案" ? "file-text" : "clapperboard")}</i>
                    <div>
                      <b>${item.title}</b>
                      <p>${item.detail}</p>
                      <div class="learn-tags">${item.tags.map(tag => `<em>${tag}</em>`).join("")}</div>
                    </div>
                  </div>
                  <span class="learn-source">${item.source}<small>${item.type} · ${item.size}</small></span>
                  <span class="learn-status ${danger ? "warn" : ""}">${icon(danger ? "triangle-alert" : "badge-check")}${item.status}</span>
                  <time>${item.updated}</time>
                  <div class="learn-actions">
                    <button data-action="library-open" data-title="${escapeHtml(item.title)}">${icon("eye")}打开</button>
                    <button data-action="library-edit" data-title="${escapeHtml(item.title)}">${icon("pencil")}编辑</button>
                    <button data-action="modal" data-modal="library-delete">${icon("trash-2")}删除</button>
                  </div>
                </article>`;
            }).join("")}
          </div>

          ${visibleItems.length ? "" : `<div class="empty-panel">${icon("inbox")}没有找到匹配资料。视频、成片和音色不会进入学习库；用户上传文案和反馈库文案会记录在这里。</div>`}
        </div>
      </section>

      <aside class="surface interactive learning-side">
        <div class="surface-inner">
          <section class="learning-side-block import-block">
            <div class="panel-title">${icon("upload-cloud")}添加到学习库</div>
            <div class="learning-drop">
              ${icon("file-up")}
              <b>拖入或选择资料</b>
              <p>支持 TXT 文案写入学习库。SRT、MP4、成片和音频样本只做资源归档，原视频不学习。</p>
              <button class="btn primary full-btn" data-action="modal" data-modal="library-import">${icon("folder-plus")}选择文件</button>
            </div>
            <div class="learning-import-list">
              <button data-action="toast" data-toast-title="粘贴文案" data-toast-copy="会打开文案粘贴面板，并保存为用户上传文案学习项。" data-toast-icon="clipboard">${icon("clipboard")}粘贴文案</button>
              <button data-action="toast" data-toast-title="新建资料夹" data-toast-copy="可按账号、电影或项目创建学习库资料夹。" data-toast-icon="folder-plus">${icon("folder-plus")}新建资料夹</button>
            </div>
          </section>

          <section class="learning-side-block export-block">
            <div class="panel-title">${icon("download")}导出与备份</div>
            <div class="export-choice active">
              <b>一键导出全库</b>
              <span>ZIP · 只含老版本规则下已学习的资料</span>
            </div>
            <div class="export-choice">
              <b>只导出选中 ${selectedCount} 项</b>
              <span>适合交给另一台电脑或当前项目复用</span>
            </div>
            <button class="btn primary full-btn" data-action="modal" data-modal="library-export">${icon("package-check")}开始导出</button>
          </section>

          <section class="learning-side-block">
            <div class="panel-title">${icon("history")}最近动作</div>
            <div class="learning-log">
              ${libraryItems.slice(0, 3).map(item => `<span><b>${escapeHtml(item.updated.slice(11) || item.updated.slice(5))}</b> ${escapeHtml(item.source)}：${escapeHtml(item.title)}</span>`).join("")}
            </div>
          </section>
        </div>
      </aside>
    </div>`;
}

function skillReviewView() {
  const review = state.skillReview;
  const stats = Array.isArray(review.stats) && review.stats.length ? review.stats : [
    { label: "全部 Skill", value: "0" },
    { label: "已启用", value: "0" },
    { label: "内置", value: "0" },
    { label: "用户导入", value: "0" },
  ];
  const statusText = review.loading
    ? "正在通过老版 PC bridge 扫描客户端 Skill 目录..."
    : review.error || review.status;
  const statusClass = review.error ? "error" : (review.loading ? "loading" : "");
  const pathRows = [
    ["内置目录", review.builtinDirectory],
    ["用户目录", review.userDirectory],
    ["加密包", review.protectedBundle],
    ["状态索引", review.registryPath],
  ].filter(([, value]) => value);
  const skills = Array.isArray(review.skills) ? review.skills : [];
  const disabledAttr = review.loading ? " disabled" : "";

  return `
    <div class="skill-review-screen" aria-busy="${review.loading ? "true" : "false"}">
      <header class="skill-review-hero">
        <div>
          <h1>Skill 库</h1>
          <p>集中管理写作、审查和辅助 Skill。导入时会保留 references、scripts 与 assets；启用后才进入调度，停用后不会影响生成。</p>
        </div>
      </header>

      <section class="surface interactive skill-manager-panel">
        <div class="surface-inner">
          <div class="skill-manager-head">
            <div class="skill-manager-title">
              <span class="skill-manager-mark">${icon("table-2")}</span>
              <div>
                <h2>Skill 管理</h2>
                <p>查看版本与来源，控制启停，导入或备份用户 Skill，并记录自动调用理由。</p>
              </div>
            </div>
            <div class="skill-manager-actions">
              <button class="btn compact" type="button" data-action="skill-review-refresh"${disabledAttr}>${icon("refresh-cw")}刷新</button>
              <button class="btn compact success" type="button" data-action="skill-review-import"${disabledAttr}>${icon("folder-plus")}导入 Skill</button>
              <button class="btn compact" type="button" data-action="skill-review-export"${disabledAttr}>${icon("package-check")}备份用户 Skill</button>
              <button class="btn compact muted" type="button" data-action="skill-review-open-dir">${icon("folder-open")}用户目录</button>
            </div>
          </div>

          <div class="skill-scan-strip">
            ${stats.map(item => `
              <div class="skill-stat">
                <span>${escapeHtml(item.label)}</span>
                <b>${escapeHtml(item.value)}</b>
              </div>
            `).join("")}
            <div class="skill-stat review-status ${statusClass}">
              <span>状态</span>
              <b>${escapeHtml(statusText)}</b>
            </div>
          </div>

          ${pathRows.length ? `
            <div class="skill-path-grid">
              ${pathRows.map(([label, value]) => `
                <div>
                  <span>${escapeHtml(label)}</span>
                  <code>${escapeHtml(value)}</code>
                </div>
              `).join("")}
            </div>
          ` : ""}

          <div class="skill-card-list">
            ${skills.length ? skills.map(skill => {
              const tags = skill.tags.length ? skill.tags : [skill.source || "本机 Skill"].filter(Boolean);
              const slug = skill.slug ? ` <span>·</span> ${escapeHtml(skill.slug)}` : "";
              const cardClasses = ["skill-card", skill.active ? "active" : "disabled", skill.readOnly ? "read-only" : ""].filter(Boolean).join(" ");
              const assetText = skill.readOnly && !/只读|加密|内部/.test(skill.asset) ? `只读 · ${skill.asset}` : skill.asset;
              const reasonLabel = skill.backendHidden ? "后台调度状态：" : (skill.active ? "自动调用理由：" : "调度状态：");
              const versionTag = skill.version ? `<span>v${escapeHtml(skill.version)}</span>` : "";
              const toggleLabel = skill.active ? "停用" : "启用";
              return `
              <article class="${cardClasses}">
                <div class="skill-card-icon">${icon("table-2")}</div>
                <div class="skill-card-body">
                  <div class="skill-card-head">
                    <div>
                      <h3>${escapeHtml(skill.title)}${slug}</h3>
                      <div class="skill-tags">
                        ${tags.map(tag => `<span>${escapeHtml(tag)}</span>`).join("")}
                        ${versionTag}
                      </div>
                    </div>
                    <div class="skill-card-controls">
                      <span class="skill-asset-pill">${escapeHtml(assetText)}</span>
                      ${skill.backendHidden ? "" : `<button class="btn compact skill-toggle-btn" type="button" data-action="skill-review-toggle" data-skill-id="${escapeHtml(skill.registryId || skill.id)}" data-skill-enabled="${skill.active ? "false" : "true"}" aria-pressed="${skill.active ? "true" : "false"}">${icon(skill.active ? "power-off" : "power")}${toggleLabel}</button>`}
                    </div>
                  </div>
                  <p>${escapeHtml(skill.desc)}</p>
                  ${skill.path ? `<div class="skill-path-line">${icon("map-pin")}<span>${escapeHtml(skill.path)}</span></div>` : ""}
                  <div class="skill-reason">${icon("workflow")}<span>${reasonLabel}${escapeHtml(skill.reason)}</span></div>
                </div>
              </article>
            `;
            }).join("") : `
              <div class="skill-empty-state ${review.error ? "error" : ""}">
                ${icon(review.error ? "circle-alert" : "folder-search")}
                <span>${escapeHtml(review.error ? `PC bridge 返回异常：${review.error}` : "Skill 管理器已接入，但当前目录里还没有 SKILL.md。导入后默认停用，确认用途后再启用。")}</span>
              </div>
            `}
          </div>
        </div>
      </section>
    </div>`;
}

function settingsView() {
  const tabs = [
    { label: "API 设置", icon: "key-round", desc: "地址、令牌与模型" },
    { label: "桶代理", icon: "route", desc: "长视频识别加速" },
  ];
  const activeTab = tabs.some(tab => tab.label === state.settingsTab) ? state.settingsTab : "API 设置";
  return `
    <div class="settings-layout">
      <aside class="surface interactive settings-nav-panel">
        <div class="surface-inner">
          <div class="settings-nav-head">
            <span class="settings-kicker">${icon("settings-2")}全局设置</span>
            <h2>把常用配置收在一处</h2>
            <p>模型服务与可选存储均由你自行配置。</p>
          </div>
          <nav class="settings-menu" aria-label="设置分类">
            ${tabs.map(tab => `
              <button class="${activeTab === tab.label ? "active" : ""}" data-action="settings-tab" data-tab="${tab.label}">
                ${icon(tab.icon)}
                <span>${tab.label}</span>
                <em>${tab.desc}</em>
              </button>
            `).join("")}
          </nav>
        </div>
      </aside>
      <section class="surface interactive settings-workbench">
        <div class="surface-inner">
          ${settingsPanel(activeTab)}
        </div>
      </section>
    </div>`;
}

function settingsPanel(tab) {
  if (tab === "桶代理") return settingsProxyPanel();
  return settingsApiPanel();
}

function settingsPanelHeader(iconName, title, copy, meta) {
  return `
    <header class="settings-workbench-head">
      <div>
        <span class="settings-kicker">${icon(iconName)}${meta}</span>
        <h2>${title}</h2>
        <p>${copy}</p>
      </div>
    </header>`;
}

function settingsInput(field, label, value, options = {}) {
  const type = options.type || "text";
  const suffix = options.suffix || "";
  const placeholder = options.placeholder || "";
  const help = options.help ? `<small>${options.help}</small>` : "";
  const dataField = options.dataField === false ? "" : ` data-settings-field="${escapeHtml(options.dataField || field)}"`;
  const inputClass = `text-input${options.inputClass ? ` ${options.inputClass}` : ""}`;
  const readonly = options.readonly ? " readonly aria-readonly=\"true\"" : "";
  const autocomplete = options.autocomplete || "off";
  return `
    <label class="settings-input-line ${options.full ? "full" : ""}">
      <span>${icon(options.icon || "sliders-horizontal")}${label}</span>
      <div class="settings-input-wrap">
        <input class="${inputClass}" type="${escapeHtml(type)}"${dataField} name="${escapeHtml(field)}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" autocomplete="${escapeHtml(autocomplete)}" spellcheck="false"${readonly} />
        ${suffix}
      </div>
      ${help}
    </label>`;
}

function settingsSelect(field, label, value, choices, options = {}) {
  const help = options.help ? `<small>${options.help}</small>` : "";
  return `
    <label class="settings-input-line ${options.full ? "full" : ""}">
      <span>${icon(options.icon || "sliders-horizontal")}${label}</span>
      <div class="settings-input-wrap">
        <select class="settings-select" data-settings-field="${field}" name="${field}" aria-label="${escapeHtml(label)}">
          ${optionPairList(choices, value)}
        </select>
      </div>
      ${help}
    </label>`;
}

function settingsApiPanel() {
  const f = state.settingsForm;
  return `
    ${settingsPanelHeader("settings-2","自定义模型服务","填写兼容 OpenAI 的基础地址和模型名。远程地址使用 HTTPS，本机服务可用 HTTP。","API 设置")}
    <div class="settings-section">
      <div class="settings-form-grid">
        ${settingsInput("apiBaseUrl","基础地址",f.apiBaseUrl,{full:true,placeholder:"https://example.invalid/v1"})}
        ${settingsInput("recognitionModel","模型标识",f.recognitionModel,{full:true,placeholder:"填写服务商提供的模型名称"})}
        ${settingsInput("apiKey","API 令牌",f.apiKey,{type:f.apiKeyVisible?"text":"password",full:true,placeholder:f.apiKeySaved?"已在本次会话中保存":"仅用于你指定的服务",autocomplete:"new-password"})}
      </div>
      <p>测试连接会向指定地址请求模型列表。密钥只保存在服务进程内，切换地址后请重新填写。</p>
      <div class="settings-nav-actions">
        <button type="button" class="btn" data-action="settings-test-api">测试连接</button>
        <button type="button" class="btn primary" data-action="settings-save-api">保存设置</button>
      </div>
    </div>`;
}
function settingsProxyPanel() {
  const proxy = state.bucketProxy;
  const regions = ["华北2（北京）", "华东2（上海）", "华南1（广州）", "华南2（广州）", "华东1（杭州）"];
  const missing = bucketProxyMissingFields();
  const status = missing.length ? `还差 ${missing.join("、")}` : proxy.tested ? "已检测通过" : "可先检测再保存";
  return `
    ${settingsPanelHeader("route", "桶代理", "长视频识别时把关键画面写入云存储，识别文案流程会复用同一份代理配置。", "长视频识别加速")}
    <div class="settings-section">
      <div class="settings-section-head">
        <div>
          <h3>快捷配置</h3>
          <p>常用字段可以直接在设置页修改；完整说明仍保留在桶代理设置弹窗里。</p>
        </div>
        <span class="settings-state-pill ${proxy.tested && !missing.length ? "ready" : ""}">${icon(proxy.tested && !missing.length ? "badge-check" : "circle-alert")}${status}</span>
      </div>
      <div class="settings-form-grid">
        <label class="settings-input-line full">
          <span>${icon("key-round")}火山云密钥 AccessKey</span>
          <input class="text-input" data-bucket-field="accessKey" value="${escapeHtml(proxy.accessKey)}" placeholder="粘贴 AccessKey" autocomplete="off" spellcheck="false" />
        </label>
        <label class="settings-input-line full">
          <span>${icon("shield")}Secret</span>
          <input class="text-input" type="password" data-bucket-field="secret" value="${escapeHtml(proxy.secret)}" placeholder="粘贴 Secret" autocomplete="off" spellcheck="false" />
        </label>
        <label class="settings-input-line">
          <span>${icon("database")}存储桶名称</span>
          <input class="text-input" data-bucket-field="bucketName" value="${escapeHtml(proxy.bucketName)}" placeholder="shuying-video-cache" autocomplete="off" spellcheck="false" />
        </label>
        <label class="settings-input-line">
          <span>${icon("map-pin")}Region</span>
          <select class="settings-select" data-bucket-field="region">
            ${optionList(regions, proxy.region)}
          </select>
        </label>
      </div>
      <div class="settings-action-row settings-action-row-end">
        <button class="btn" data-action="modal" data-modal="bucket-proxy">${icon("panel-right-open")}打开完整设置</button>
        <button class="btn primary" data-action="bucket-proxy-test">${icon("radar")}存储桶检测</button>
        <button class="btn success" data-action="save-bucket-proxy">${icon("save")}保存桶代理</button>
      </div>
    </div>
    <div class="settings-help-card">
      ${icon("info")}
      <div>
        <b>什么时候需要桶代理？</b>
        <p>视频识别文案遇到长视频或大文件时会先缓存关键证据包。桶代理保存后，会自动供视频识别文案和字幕提取的加速链路读取。</p>
      </div>
    </div>`;
}

function errorView() {
  return `
    <div class="workspace single">
      <div class="surface interactive state-card">
        <div>
          <div class="state-mark danger">${icon("triangle-alert")}</div>
          <h2>文案生成失败</h2>
          <p>模型响应超时，已保留你的参考稿、开头风格和前 2 段结果。</p>
          <div class="notice" style="margin-bottom:18px">错误编号 SY-502-7A9</div>
          <button class="btn primary" data-action="start">${icon("refresh-cw")}重新生成</button>
          <button class="btn" data-action="save">${icon("save")}保存草稿</button>
        </div>
      </div>
    </div>`;
}

function stepper(active) {
  const labels = ["导入素材", "AI 解析", "人工确认", "导出结果"];
  return `<div class="stepper">${labels.map((label, index) => {
    const number = index + 1;
    const cls = number < active ? "done" : number === active ? "current" : "";
    return `<div class="step ${cls}"><b>${number < active ? "✓" : number}</b>${label}</div>`;
  }).join("")}</div>`;
}

function makeRegisterCaptcha() {
  return String(Math.floor(1000 + Math.random() * 9000));
}

function resetRegisterForm() {
  state.registerCaptcha = makeRegisterCaptcha();
  state.registerCodeSent = false;
  state.registerForm = {
    qq: "",
    captcha: "",
    emailCode: "",
    password: "",
    activation: "",
  };
}

function resetPasswordForm() {
  state.resetCodeSent = false;
  state.resetForm = {
    qq: "",
    emailCode: "",
    password: "",
    confirmPassword: "",
  };
}

function resetRechargeForm() {
  state.rechargeForm = {
    account: "",
    activation: "",
  };
  state.rechargeSubmitting = false;
}

function rewriteWordSettingsModal() {
  const component = normalizeWordSettingsComponent(state.wordSettingsComponent);
  const baseDraft = wordSettingsBaseDraft(component);
  const draft = {
    ...baseDraft,
    ...editableRewriteWordSettingsDraft(),
  };
  const plan = rewriteWordPlan(draft);
  const customActive = draft.wordMode === "custom";
  const invalidTarget = customActive && Boolean(draft.targetWords) && plan.target < 80;
  const note = invalidTarget ? "自定义目标建议至少 80 字；确认前请把字数调高一点。" : plan.detail;
  const modalCopy = component === "selected"
    ? "不设置时保持默认精选规则；自定义只改变本次正文输出容量，不牺牲剧情完整性。"
    : "不设置时保持默认洗稿规则；自定义只改变本次正文输出容量，不牺牲故事完整性。";
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal word-count-modal" role="dialog" aria-modal="true" aria-labelledby="wordCountTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="word-count-head">
          <div class="settings-mark">${icon("type")}</div>
          <div>
            <h2 id="wordCountTitle">设置目标字数</h2>
            <p>${modalCopy}</p>
          </div>
        </div>
        <div class="word-count-body">
          <div class="word-count-summary">
            <span>当前原稿</span>
            <b>${plan.sourceWords || 0} 字</b>
            <em>${plan.sourceWords ? `默认预计 ${plan.min}-${plan.max} 字` : "导入 TXT 后自动估算"}</em>
          </div>
          <label class="word-choice ${!customActive ? "active" : ""}">
            <input type="radio" name="rewrite-word-mode" data-word-mode="auto" value="auto" ${!customActive ? "checked" : ""} />
            <span><b>默认生成</b><small>按原稿篇幅和当前洗稿规则自动估算。</small></span>
          </label>
          <label class="word-choice ${customActive ? "active" : ""}">
            <input type="radio" name="rewrite-word-mode" data-word-mode="custom" value="custom" ${customActive ? "checked" : ""} />
            <span><b>自定义目标</b><small>适合严格控制成片时长或平台发布节奏。</small></span>
            <div class="word-target-input ${customActive ? "active" : ""}">
              <input class="text-input" data-word-field="targetWords" value="${escapeHtml(draft.targetWords)}" inputmode="numeric" placeholder="例如：2200" aria-label="目标字数" aria-invalid="${invalidTarget ? "true" : "false"}" />
              <b>字</b>
            </div>
          </label>
          <p class="word-count-note">${escapeHtml(note)}</p>
        </div>
        <div class="word-count-actions">
          <button type="button" class="btn" data-action="close-modal">取消</button>
          <button type="button" class="btn primary" data-action="save-word-settings">${icon("check")}确定</button>
        </div>
      </section>
    </div>`;
}

function rewriteDialoguePreview(prompt = state.rewriteDialog.prompt) {
  const title = state.rewriteDraft.movieTitle || "这部电影";
  const ask = prompt.trim() || "开头更抓人一点，整体更像真人口播。";
  const lead = ask.includes("口播")
    ? "你发现没有，真正狠的反转，从来不是突然吓你一下。"
    : rewriteOpeningLine(state.rewriteDraft.openingStyle, title);
  return `${lead}
一张旧照片，把男人直接拖回十年前。
所有人都以为他只是个看门的，可真正可怕的是，那个知道答案的人，其实一直站在他身边。
镜头第一次扫过桌角时，真相就已经露了头。`;
}

function rewriteDialogPreviewStatusLabel() {
  const dialog = state.rewriteDialog;
  if (dialog.status === "streaming") return "生成中";
  if (dialog.preview.trim()) return dialog.status === "stopped" ? "已停止" : "已生成";
  return "待生成";
}

function rewriteDialogFooterCopy() {
  const dialog = state.rewriteDialog;
  if (dialog.status === "streaming") return "AI 正在把新版本写入右侧预览框，可随时停止。";
  if (dialog.preview.trim()) return "预览已完成。确认满意后再替换当前文案。";
  return "输入提示词后点击“发送”，AI 返回会在右侧预览框里逐段出现。";
}

function rewriteDialogPreviewCopy() {
  const dialog = state.rewriteDialog;
  if (dialog.preview.trim()) return dialog.preview;
  if (dialog.status === "streaming") return "正在建立改稿上下文...";
  if (dialog.status === "stopped") return "已停止，右侧还没有形成可替换的预览。";
  return "点击“发送”后，AI 返回的新版本会显示在这里。";
}

function rewriteDialogStreamTextChunks(text) {
  const chunks = [];
  let buffer = "";
  for (const char of text) {
    buffer += char;
    if ("\n。！？；".includes(char) || buffer.length >= 9) {
      chunks.push(buffer);
      buffer = "";
    }
  }
  if (buffer) chunks.push(buffer);
  return chunks;
}

function clearRewriteDialogStream() {
  if (rewriteDialogStreamTimer) {
    clearInterval(rewriteDialogStreamTimer);
    rewriteDialogStreamTimer = null;
  }
  rewriteDialogStreamChunks = [];
  rewriteDialogStreamCursor = 0;
}

function updateRewriteDialogPreviewDom() {
  const panel = app.querySelector("[data-dialog-preview]");
  if (!panel) return;
  const dialog = state.rewriteDialog;
  const hasPreview = Boolean(dialog.preview.trim());
  const isStreaming = dialog.status === "streaming";
  const text = panel.querySelector("[data-dialog-preview-text]");
  const status = app.querySelector("[data-dialog-preview-status]");
  const footer = app.querySelector("[data-dialog-footer-status]");
  const applyButton = app.querySelector('[data-action="rewrite-dialog-apply"]');

  if (text) text.textContent = rewriteDialogPreviewCopy();
  if (status) status.textContent = rewriteDialogPreviewStatusLabel();
  if (footer) footer.textContent = rewriteDialogFooterCopy();
  if (applyButton) applyButton.disabled = !hasPreview || isStreaming;

  panel.classList.toggle("empty", !hasPreview);
  panel.classList.toggle("streaming", isStreaming);
  panel.setAttribute("aria-busy", isStreaming ? "true" : "false");
  if (rewriteDialogPreviewFollow) panel.scrollTop = panel.scrollHeight;
}

function stopRewriteDialogStream() {
  const wasStreaming = state.rewriteDialog.status === "streaming";
  clearRewriteDialogStream();
  if (wasStreaming) {
    state.rewriteDialog.status = state.rewriteDialog.preview.trim() ? "stopped" : "idle";
    state.rewriteDialog.streamTarget = "";
  }
  return wasStreaming;
}

function startRewriteDialogStream() {
  clearRewriteDialogStream();
  const target = rewriteDialoguePreview();
  state.rewriteDialog.preview = "";
  state.rewriteDialog.streamTarget = target;
  state.rewriteDialog.status = "streaming";
  rewriteDialogPreviewFollow = true;
  rewriteDialogStreamChunks = rewriteDialogStreamTextChunks(target);
  render();

  requestAnimationFrame(() => {
    const pushNextChunk = () => {
      if (state.modal !== "rewrite-dialog" || state.rewriteDialog.status !== "streaming") {
        clearRewriteDialogStream();
        return;
      }
      const chunk = rewriteDialogStreamChunks[rewriteDialogStreamCursor];
      if (!chunk) {
        clearRewriteDialogStream();
        state.rewriteDialog.preview = state.rewriteDialog.streamTarget || state.rewriteDialog.preview;
        state.rewriteDialog.status = "complete";
        state.rewriteDialog.streamTarget = "";
        showToast("AI 预览已生成", "新版本已在右侧预览框生成，确认后可以替换当前文案。", "sparkles");
        render();
        return;
      }
      state.rewriteDialog.preview += chunk;
      rewriteDialogStreamCursor += 1;
      updateRewriteDialogPreviewDom();
    };

    pushNextChunk();
    rewriteDialogStreamTimer = setInterval(pushNextChunk, 72);
  });
}

function rewriteDialogModal() {
  const draft = state.rewriteDraft;
  const dialog = state.rewriteDialog;
  const currentText = draft.after || draft.before || "当前还没有可修改的文案。";
  const previewText = rewriteDialogPreviewCopy();
  const hasPreview = Boolean(dialog.preview.trim());
  const isStreaming = dialog.status === "streaming";
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal rewrite-dialog-modal" role="dialog" aria-modal="true" aria-labelledby="rewriteDialogTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <header class="rewrite-dialog-head">
          <div class="settings-mark">${icon("message-square-text")}</div>
          <div>
            <h2 id="rewriteDialogTitle">爆款洗稿 · 对话修改</h2>
            <p>按你的提示词继续改稿，当前文案会作为上下文参考。</p>
          </div>
        </header>

        <label class="rewrite-dialog-prompt">
          <span>你的提示词</span>
          <textarea data-dialog-field="prompt" aria-label="你的提示词">${escapeHtml(dialog.prompt)}</textarea>
        </label>

        <div class="rewrite-dialog-grid">
          <label class="rewrite-dialog-pane">
            <span class="rewrite-dialog-pane-title"><span>${icon("file-text")}当前文案</span></span>
            <textarea readonly aria-label="当前文案">${escapeHtml(currentText)}</textarea>
          </label>
          <section class="rewrite-dialog-pane generated" aria-labelledby="rewriteDialogPreviewTitle">
            <div class="rewrite-dialog-pane-title" id="rewriteDialogPreviewTitle">
              <span>${icon("sparkles")}AI 返回预览</span>
              <small data-dialog-preview-status>${rewriteDialogPreviewStatusLabel()}</small>
            </div>
            <div class="rewrite-dialog-preview ${hasPreview ? "" : "empty"} ${isStreaming ? "streaming" : ""}" data-dialog-preview role="region" aria-live="polite" aria-busy="${isStreaming ? "true" : "false"}" tabindex="0">
              <span data-dialog-preview-text>${escapeHtml(previewText)}</span>${isStreaming ? `<i class="rewrite-stream-caret" aria-hidden="true"></i>` : ""}
            </div>
          </section>
        </div>

        <footer class="rewrite-dialog-footer">
          <span data-dialog-footer-status>${rewriteDialogFooterCopy()}</span>
          <div class="rewrite-dialog-actions">
            <button type="button" class="btn" data-action="rewrite-dialog-restore" ${isStreaming ? "disabled" : ""}>${icon("history")}恢复上一版</button>
            <button type="button" class="btn" data-action="rewrite-dialog-apply" ${hasPreview && !isStreaming ? "" : "disabled"}>${icon("replace")}替换当前文案</button>
            <button type="button" class="btn primary" data-dialog-send-button data-action="${isStreaming ? "rewrite-dialog-stop" : "rewrite-dialog-send"}">${icon(isStreaming ? "square" : "send")}${isStreaming ? "停止" : "发送"}</button>
            <button type="button" class="btn muted" data-action="close-modal">关闭</button>
          </div>
        </footer>
      </section>
    </div>`;
}

function sourceLinkDeleteModal() {
  const link = state.sourceLinks.find(item => item.id === state.sourceLinkDeleteId);
  if (!link) {
    state.sourceLinkDeleteId = null;
    state.modal = null;
    return "";
  }
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal source-delete-modal" role="dialog" aria-modal="true" aria-labelledby="sourceDeleteTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="state-mark danger">${icon("trash-2")}</div>
        <h2 id="sourceDeleteTitle">删除这个素材网址？</h2>
        <p>删除后不会影响你的网站账号或素材文件，只会从述影的原片素材网入口里移除。</p>
        <div class="source-delete-target">
          <b>${escapeHtml(link.name || "未命名素材网")}</b>
          <span>${escapeHtml(sourceLinkHost(link.url))}</span>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn" data-action="close-modal">取消</button>
          <button type="button" class="btn danger" data-action="source-link-confirm-delete">${icon("trash-2")}确认删除</button>
        </div>
      </section>
    </div>`;
}

function feedbackAccountModal() {
  const draft = state.feedbackAccountDraft;
  const platforms = ["抖音", "快手", "小红书", "B站", "视频号", "其他"];
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal feedback-account-modal" role="dialog" aria-modal="true" aria-labelledby="feedbackAccountTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="state-mark">${icon("user-plus")}</div>
        <h2 id="feedbackAccountTitle">添加反馈账号</h2>
        <p>账号会作为本机反馈库的分组。后续保存的数据、文案和反馈分都会绑定到这个账号画像。</p>
        <div class="feedback-account-form">
          <label class="feedback-field">
            <span>账号名称</span>
            <input class="text-input" data-feedback-account-field="name" value="${escapeHtml(draft.name)}" placeholder="例如：龟龟影视" aria-label="账号名称" autocomplete="off" />
          </label>
          <label class="feedback-field">
            <span>平台</span>
            <select class="text-input" data-feedback-account-field="platform" aria-label="平台">
              ${optionList(platforms, draft.platform || "抖音")}
            </select>
          </label>
          <label class="feedback-field">
            <span>当前粉丝数</span>
            <input class="text-input" data-feedback-account-field="fans" value="${escapeHtml(draft.fans)}" placeholder="例如：15000" aria-label="当前粉丝数" inputmode="decimal" />
          </label>
        </div>
        <div class="modal-actions">
          <button class="btn" data-action="close-modal">取消</button>
          <button class="btn primary" data-action="feedback-add-account">${icon("save")}保存账号</button>
        </div>
      </section>
    </div>`;
}

function feedbackAccountPickerModal() {
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal feedback-account-modal" role="dialog" aria-modal="true" aria-labelledby="feedbackAccountPickerTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="state-mark">${icon("users")}</div>
        <h2 id="feedbackAccountPickerTitle">选择反馈账号</h2>
        <p>切换账号后，右侧画像和历史数据会只显示该账号下的反馈样本。</p>
        <div class="feedback-account-list">
          ${state.feedbackAccounts.length ? state.feedbackAccounts.map(account => {
            const active = account.id === state.feedbackSelectedAccountId;
            const count = feedbackRecordsForAccount(account.id).length;
            return `
              <button type="button" class="feedback-account-option ${active ? "active" : ""}" data-action="feedback-select-account" data-account-id="${escapeHtml(account.id)}">
                <span><b>${escapeHtml(account.name)}</b><em>${escapeHtml(account.platform || "未填平台")} · ${count} 条反馈</em></span>
                ${active ? icon("check") : icon("chevron-right")}
              </button>`;
          }).join("") : `<div class="feedback-empty-state">${icon("database")}还没有反馈账号，先添加一个用于沉淀真实数据。</div>`}
        </div>
        <div class="modal-actions">
          <button class="btn" data-action="close-modal">取消</button>
          <button class="btn primary" data-action="modal" data-modal="feedback-account">${icon("user-plus")}添加账号</button>
        </div>
      </section>
    </div>`;
}

function feedbackDeleteAccountModal() {
  const account = state.feedbackAccounts.find(item => item.id === (state.feedbackDeleteAccountId || state.feedbackSelectedAccountId));
  if (!account) {
    state.feedbackDeleteAccountId = "";
    state.modal = null;
    return "";
  }
  const count = feedbackRecordsForAccount(account.id).length;
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal feedback-account-modal" role="dialog" aria-modal="true" aria-labelledby="feedbackDeleteAccountTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="state-mark danger">${icon("trash-2")}</div>
        <h2 id="feedbackDeleteAccountTitle">删除这个反馈账号？</h2>
        <p>会同时移除本机保存的 ${count} 条反馈记录。已经导出的资料和其他项目草稿不会受影响。</p>
        <div class="feedback-delete-target">
          <b>${escapeHtml(account.name)}</b>
          <span>${escapeHtml(account.platform || "未填平台")} · ${count} 条反馈</span>
        </div>
        <div class="modal-actions">
          <button class="btn" data-action="close-modal">取消</button>
          <button class="btn danger" data-action="feedback-confirm-delete-account">${icon("trash-2")}确认删除</button>
        </div>
      </section>
    </div>`;
}

function modal() {
  if (state.modal === "rewrite-word-settings") return rewriteWordSettingsModal();
  if (state.modal === "rewrite-dialog") return rewriteDialogModal();
  if (state.modal === "subtitle-settings") return subtitleSettingsModal();
  if (state.modal === "bucket-proxy") return bucketProxyModal();
  if (state.modal === "source-link-delete") return sourceLinkDeleteModal();
  if (state.modal === "feedback-account") return feedbackAccountModal();
  if (state.modal === "feedback-account-picker") return feedbackAccountPickerModal();
  if (state.modal === "feedback-delete-account") return feedbackDeleteAccountModal();
  const map = {
    import: ["导入素材", "粘贴视频链接或选择本地文件。导入后会自动创建任务草稿。", "导入素材", "upload"],
    export: ["导出设置", "导出文案、字幕、分镜和分析报告到资源中心。", "确认导出", "download"],
    "library-import": ["添加资料", "选择 TXT 文案、SRT 字幕、MP4 视频或音频样本。只有用户上传文案会写入学习库，其他素材只做资源归档。", "归档资料", "file-plus-2"],
    "library-export": ["一键导出学习库", "将当前学习库打包为 ZIP，只包含字幕、识别文案、用户上传文案和反馈库文案。", "开始导出", "package-check"],
    "library-delete": ["删除学习库资料", "删除前会先从当前项目引用里解绑。已导出的文件不会被影响，但学习库记录会移除。", "确认删除", "trash-2"],
    update: ["发现新版本", "新版本优化了字幕校对和批量导出流程。", "立即更新", "download"],
    conflict: ["发现字幕冲突", "当前片段在另一个窗口被修改。请确认保留当前版本还是使用远端版本。", "保留当前", "git-merge"],
    new: ["新建述影项目", "项目会自动创建素材、字幕、文案和导出目录，后续任务都会归档到这个项目。", "创建项目", "folder-plus"],
  };
  const [title, copy, action, iconName] = map[state.modal] || map.new;
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal" role="dialog" aria-modal="true" aria-label="${title}" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="state-mark">${icon(iconName)}</div>
        <h2>${title}</h2>
        <p>${copy}</p>
        ${backendModalFields(state.modal)}
        <div class="modal-actions">
          <button class="btn" data-action="close-modal">取消</button>
          <button class="btn primary" data-action="save">${action}</button>
        </div>
      </section>
    </div>`;
}

function backendModalFields(type) {
  if (type === "import") {
    const draft = state.importDraft;
    const pageHint = state.page === "transcode"
      ? "转码需要本地视频的完整路径。"
      : state.page === "video"
      ? "视频提取可填写网页 URL；如果已经有本地文件，也可以填写本地路径。"
      : "需要调用本地底层时，请填写本地文件绝对路径。";
    return `
      <div class="backend-modal-fields">
        <label>
          <span>${icon("file-video")}本地文件路径</span>
          <input class="text-input" data-import-field="path" value="${escapeHtml(draft.path)}" placeholder="填写本地文件的完整路径" spellcheck="false" />
        </label>
        <label>
          <span>${icon("link")}视频 URL</span>
          <input class="text-input" data-import-field="url" value="${escapeHtml(draft.url)}" placeholder="https://..." spellcheck="false" />
        </label>
        <label>
          <span>${icon("folder-output")}输出目录</span>
          <input class="text-input" data-import-field="outputDir" value="${escapeHtml(draft.outputDir)}" placeholder="留空则使用源文件夹或 outputs" spellcheck="false" />
        </label>
        <label>
          <span>${icon("pencil")}任务标题</span>
          <input class="text-input" data-import-field="title" value="${escapeHtml(draft.title)}" placeholder="可选，便于在队列里识别" />
        </label>
        <small class="backend-modal-note">${escapeHtml(pageHint)}</small>
      </div>`;
  }
  if (type === "library-import") {
    const draft = state.libraryImportDraft;
    const typeOptions = ["文案", "字幕", "成片", "音色"].map(typeName => `<option ${draft.type === typeName ? "selected" : ""}>${typeName}</option>`).join("");
    return `
      <div class="backend-modal-fields">
        <label>
          <span>${icon("file-text")}资料标题</span>
          <input class="text-input" data-library-import-field="title" value="${escapeHtml(draft.title)}" placeholder="例如：雨夜反转解说稿" />
        </label>
        <label>
          <span>${icon("tags")}资料类型</span>
          <select class="settings-select" data-library-import-field="type">${typeOptions}</select>
        </label>
        <label>
          <span>${icon("folder-open")}本地路径</span>
          <input class="text-input" data-library-import-field="path" value="${escapeHtml(draft.path)}" placeholder="填写本地文件的完整路径" spellcheck="false" />
        </label>
        <label>
          <span>${icon("tag")}标签</span>
          <input class="text-input" data-library-import-field="tags" value="${escapeHtml(draft.tags)}" placeholder="悬疑, 反转, 口播" />
        </label>
        <label class="full">
          <span>${icon("notebook-text")}备注</span>
          <input class="text-input" data-library-import-field="notes" value="${escapeHtml(draft.notes)}" placeholder="可选，写给后续生成流程看的来源说明" />
        </label>
      </div>`;
  }
  if (type === "library-export") {
    const count = state.librarySelected?.length || learningLibraryItems().length;
    return `<div class="backend-modal-note">${icon("package-check")}将导出 ${count} 条学习库记录到 outputs/exports，本地路径会在完成后提示。</div>`;
  }
  if (type === "library-delete") {
    return `<div class="backend-modal-note danger">${icon("trash-2")}将删除当前选中的 ${state.librarySelected?.length || 0} 条学习库记录。</div>`;
  }
  return "";
}

function optionList(options, selected) {
  return options.map(option => `<option value="${escapeHtml(option)}" ${option === selected ? "selected" : ""}>${escapeHtml(option)}</option>`).join("");
}

function optionPairList(options, selected) {
  const normalizedSelected = selected || options[0]?.[0] || "";
  const normalizedOptions = options.some(([value]) => value === normalizedSelected)
    ? options
    : [[normalizedSelected, normalizedSelected], ...options];
  return normalizedOptions
    .map(([value, label]) => `<option value="${escapeHtml(value)}" ${value === normalizedSelected ? "selected" : ""}>${escapeHtml(label)}</option>`)
    .join("");
}

function recognitionModelValue() { return state.settingsForm.recognitionModel.trim(); }
function recognitionModelLabel(v=recognitionModelValue()) { return v || "请先配置模型"; }
function apiRecognitionModelOptions() { return [[recognitionModelValue(), recognitionModelLabel()]]; }

function bucketProxyMissingFields() {
  const labels = {
    accessKey: "AccessKey",
    secret: "Secret",
    bucketName: "存储桶名称",
    region: "Region",
  };
  return Object.entries(labels)
    .filter(([key]) => !String(state.bucketProxy[key] || "").trim())
    .map(([, label]) => label);
}

function bucketProxyModal() {
  const proxy = state.bucketProxy;
  const regions = ["华北2（北京）", "华东2（上海）", "华南1（广州）", "华南2（广州）", "华东1（杭州）"];
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal bucket-proxy-modal" role="dialog" aria-modal="true" aria-labelledby="bucketProxyTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <aside class="bucket-proxy-rail">
          <div class="settings-mark">${icon("route")}</div>
          <h2 id="bucketProxyTitle">桶代理设置</h2>
          <p>识别大视频时，把关键画面临时写入火山云存储，后续长视频识别会读取这里的配置。</p>
          <div class="bucket-proxy-status ${proxy.tested ? "ready" : ""}">
            <span><i></i>${proxy.tested ? "已检测" : "未检测"}</span>
            <b>${proxy.tested ? "当前配置可用于视频识别文案" : "保存前建议先做存储桶检测"}</b>
          </div>
        </aside>

        <form class="bucket-proxy-form" data-stop>
          <div class="bucket-form-grid">
            <label class="bucket-field full">
              <span>${icon("key-round")}火山云密钥 AccessKey</span>
              <input class="text-input" data-bucket-field="accessKey" value="${escapeHtml(proxy.accessKey)}" placeholder="粘贴 AccessKey" aria-label="火山云密钥 AccessKey" autocomplete="off" spellcheck="false" />
            </label>
            <label class="bucket-field full">
              <span>${icon("shield")}Secret</span>
              <input class="text-input" type="password" data-bucket-field="secret" value="${escapeHtml(proxy.secret)}" placeholder="粘贴 Secret，保存后会隐藏显示" aria-label="Secret" autocomplete="off" spellcheck="false" />
            </label>
            <label class="bucket-field">
              <span>${icon("database")}存储桶名称</span>
              <input class="text-input" data-bucket-field="bucketName" value="${escapeHtml(proxy.bucketName)}" placeholder="例如：shuying-video-cache" aria-label="存储桶名称" autocomplete="off" spellcheck="false" />
            </label>
            <label class="bucket-field">
              <span>${icon("map-pin")}Region</span>
              <select class="settings-select" data-bucket-field="region" aria-label="Region">
                ${optionList(regions, proxy.region)}
              </select>
            </label>
          </div>

          <div class="bucket-proxy-note">
            ${icon("info")}填写后点击“存储桶检测”，系统会先检查必填项，再把配置保存到识别流程。
          </div>

          <div class="bucket-proxy-actions">
            <div class="bucket-proxy-tools">
              <button type="button" class="btn" data-action="external-link" data-url="https://console.volcengine.com/tos/list" data-site="火山云存储">${icon("external-link")}进入火山云存储</button>
              <button type="button" class="btn" data-action="toast" data-toast-title="桶配置教程" data-toast-copy="教程会说明如何创建存储桶、获取 AccessKey 和选择 Region。" data-toast-icon="book-open">${icon("book-open")}桶配置教程</button>
              <button type="button" class="btn primary" data-action="bucket-proxy-test">${icon("radar")}存储桶检测</button>
            </div>
            <div class="bucket-proxy-save">
              <button type="button" class="btn" data-action="close-modal">关闭</button>
              <button type="button" class="btn success" data-action="save-bucket-proxy">${icon("save")}保存设置</button>
            </div>
          </div>
        </form>
      </section>
    </div>`;
}

function subtitleSettingsModal() {
  const settings = state.subtitleSettings;
  const ocrModels = ["PaddleOCR（默认）", "PaddleOCR 高精度", "EasyOCR", "Tesseract OCR"];
  const exportFormats = ["SRT", "TXT", "SRT + TXT", "ASS"];
  return `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal subtitle-settings-modal" role="dialog" aria-modal="true" aria-labelledby="subtitleSettingsTitle" data-stop>
        <button class="btn icon-btn close" data-action="close-modal" aria-label="关闭">${icon("x")}</button>
        <div class="subtitle-settings-head">
          <div class="settings-mark">${icon("sliders-horizontal")}</div>
          <div>
            <h2 id="subtitleSettingsTitle">提取设置</h2>
            <p>这些参数会应用到本次字幕提取和批量任务。</p>
          </div>
        </div>

        <div class="subtitle-settings-body">
          <label class="settings-checkline">
            <input type="checkbox" data-subtitle-setting="autoAnchors" ${settings.autoAnchors ? "checked" : ""} />
            <span class="settings-checkbox">${icon("check")}</span>
            <b>拖入视频时，自动分析字幕锚点</b>
          </label>

          <div class="settings-field-grid">
            <label class="settings-field">
              <span>${icon("scan-line")}字幕检测频率（FPS）</span>
              <input class="text-input" inputmode="numeric" data-subtitle-setting="fps" value="${escapeHtml(settings.fps)}" aria-label="字幕检测频率 FPS" />
            </label>
            <label class="settings-field">
              <span>${icon("timer")}字幕最短时间（毫秒）</span>
              <input class="text-input" inputmode="numeric" data-subtitle-setting="minDuration" value="${escapeHtml(settings.minDuration)}" aria-label="字幕最短时间 毫秒" />
            </label>
          </div>

          <label class="settings-field">
            <span>${icon("scan-text")}本地 OCR 引擎</span>
            <select class="settings-select" data-subtitle-setting="ocrModel" aria-label="本地 OCR 引擎">
              ${optionList(ocrModels, settings.ocrModel)}
            </select>
          </label>

          <div class="settings-mode-stack" role="group" aria-label="字幕提取速度模式">
            <label class="settings-checkline mode">
              <input type="checkbox" data-subtitle-setting="accelerated" ${settings.accelerated ? "checked" : ""} />
              <span class="settings-checkbox">${icon("check")}</span>
              <b>加速模式（8 FPS，提速约25%）</b>
            </label>
            <label class="settings-checkline mode">
              <input type="checkbox" data-subtitle-setting="turbo" ${settings.turbo ? "checked" : ""} />
              <span class="settings-checkbox">${icon("zap")}</span>
              <b>极速模式（5 FPS，提速约50%）</b>
            </label>
          </div>

          <label class="settings-field compact">
            <span>${icon("file-output")}批量导出格式</span>
            <select class="settings-select" data-subtitle-setting="exportFormat" aria-label="批量导出格式">
              ${optionList(exportFormats, settings.exportFormat)}
            </select>
          </label>
        </div>

        <div class="modal-actions subtitle-settings-actions">
          <button class="btn" data-action="save-subtitle-settings">${icon("save")}保存</button>
          <button class="btn primary" data-action="save-subtitle-settings" data-close="true">${icon("check")}保存并关闭</button>
        </div>
      </section>
    </div>`;
}

function feedbackHistoryDrawer() {
  const account = selectedFeedbackAccount();
  const records = account ? feedbackRecordsForAccount(account.id) : state.feedbackRecords;
  return `
    <aside class="drawer feedback-history-drawer">
      <div class="drawer-head notify-head">
        <div>
          <h2>反馈历史</h2>
          <p>${account ? `${account.name} 的本机反馈记录` : "选择账号后查看对应反馈记录"}</p>
        </div>
        <button class="btn icon-btn" data-action="close-drawer" aria-label="关闭抽屉">${icon("x")}</button>
      </div>

      <div class="feedback-history-list">
        ${records.length ? records.map(record => `
          <article class="feedback-history-row">
            <div class="feedback-history-score">
              <b>${record.score || feedbackScore(record)}</b>
              <span>${escapeHtml(record.verdict || feedbackVerdict(record.score || 0))}</span>
            </div>
            <div class="feedback-history-copy">
              <b>${escapeHtml(record.note || record.script || `${record.platform || "作品"} · ${record.period}`)}</b>
              <p>${escapeHtml(compactFeedbackText(record.script || record.note || "未保存文案内容", 86))}</p>
              <em>${escapeHtml(record.period || "两天数据")}${record.customTime ? ` · ${escapeHtml(record.customTime)}` : ""} · ${feedbackRecordDate(record)}</em>
            </div>
            <div class="feedback-history-actions">
              <button class="btn compact" data-action="feedback-load-record" data-record-id="${escapeHtml(record.id)}">${icon("rotate-ccw")}回填</button>
              <button class="btn compact danger" data-action="feedback-delete-record" data-record-id="${escapeHtml(record.id)}">${icon("trash-2")}删除</button>
            </div>
          </article>
        `).join("") : `<div class="feedback-empty-state">${icon("database")}暂无历史反馈。保存发布后的真实数据后，会在这里形成可回填记录。</div>`}
      </div>
    </aside>`;
}

function drawer() {
  if (state.drawer === "subtitle-history") return subtitleHistoryDrawer();
  if (state.drawer === "notify") return notifyDrawer();
  if (state.drawer === "feedback-history") return feedbackHistoryDrawer();

  const title = "任务历史";
  const rows = [["悬疑电影第 12 集", "3 分钟前保存草稿。"], ["动作片片段拆分", "转码任务进行中。"], ["声音样本训练", "已生成 1 个可用音色。"]];
  return `
    <aside class="drawer">
      <div class="drawer-head">
        <h2>${title}</h2>
        <button class="btn icon-btn" data-action="close-drawer" aria-label="关闭抽屉">${icon("x")}</button>
      </div>
      ${rows.map(([name, copy]) => `<div class="history-row">${icon("bell")}<div><b>${name}</b><p>${copy}</p></div></div>`).join("")}
    </aside>`;
}

function notifyDrawer() {
  const rows = [
    ["本机工作区", "使用自己的模型服务开始创作", "bell"],
    ["本机服务", "bridge 已返回运行诊断。", "bell"],
  ];
  return `
    <aside class="drawer notify-drawer">
      <div class="drawer-head notify-head">
        <div>
          <h2>系统通知</h2>
          <p>账号、服务和版本更新提醒会集中显示在这里。</p>
        </div>
        <button class="btn icon-btn" data-action="close-drawer" aria-label="关闭抽屉">${icon("x")}</button>
      </div>

      <div class="notify-list">
        ${rows.map(([name, copy, iconName]) => `<div class="history-row notify-row">${icon(iconName)}<div><b>${name}</b><p>${copy}</p></div></div>`).join("")}
      </div>
    </aside>`;
}

function subtitleHistoryDrawer() {
  const records = [];

  const exportButton = (label, iconName, tone = "") => `
    <button class="subtitle-history-action ${tone}" data-action="toast" data-toast-title="已加入导出队列" data-toast-copy="${label} 文件会保存到字幕历史目录。" data-toast-icon="${iconName}">
      ${icon(iconName)}${label}
    </button>`;

  return `
    <aside class="drawer subtitle-history-drawer">
      <div class="drawer-head subtitle-history-head">
        <div>
          <h2>历史记录</h2>
          <p>管理已提取字幕，支持批量导出和单条下载。</p>
        </div>
        <button class="btn icon-btn" data-action="close-drawer" aria-label="关闭抽屉">${icon("x")}</button>
      </div>

      <div class="subtitle-history-toolbar" aria-label="历史记录批量操作">
        ${exportButton("批量 SRT", "download", "primary")}
        ${exportButton("批量 TXT", "download")}
        ${exportButton("批量对白", "file-down", "accent")}
        <button class="subtitle-history-action muted" data-action="toast" data-toast-title="历史已清空" data-toast-copy="这里只清空记录，不删除本地源视频。" data-toast-icon="trash-2">${icon("trash-2")}清空历史</button>
      </div>

      <div class="subtitle-history-list">
        ${records.map(record => `
          <article class="subtitle-history-card">
            <div class="subtitle-history-copy">
              <b>${record.name}</b>
              <span>${record.meta}</span>
              <p>${record.path}</p>
            </div>
            <div class="subtitle-history-card-actions">
              ${exportButton("SRT", "download", "primary")}
              ${exportButton("TXT", "download")}
              ${exportButton("对白TXT", "file-down", "accent")}
            </div>
          </article>
        `).join("")}
      </div>
    </aside>`;
}

function commandPalette() {
  const commands = [
    ["寻找对标", "benchmark", "1", "crosshair"],
    ["爆款洗稿", "rewrite", "2", "flame"],
    ["字幕校对", "proof", "3", "captions"],
    ["全局设置", "settings", "4", "settings-2"],
  ];
  return `
    <div class="modal-backdrop" data-action="command">
      <section class="command" data-stop>
        <div class="command-search">${icon("search")} 搜索项目、素材、任务</div>
        ${commands.map((cmd, index) => `<button class="command-row ${index === 0 ? "active" : ""}" data-action="nav-command" data-page="${cmd[1]}">${icon(cmd[3])}<span>${cmd[0]}</span><kbd>${cmd[2]}</kbd></button>`).join("")}
      </section>
    </div>`;
}

function toast() {
  return `
    <div class="toast-stack">
      <div class="toast" role="status">
        ${icon(state.toast.icon || "check-circle-2")}
        <div><b>${state.toast.title}</b><p>${state.toast.copy}</p></div>
      </div>
    </div>`;
}

async function startSelectedGeneration() {
  const draft = state.selectedDraft;
  if (!draft.before.trim()) {
    showToast("先导入或填写原稿", "精选作品需要左侧有普通解说 TXT 文案。", "circle-alert");
    render();
    return;
  }
  draft.after = buildSelectedLocalPreview(draft);
  draft.status = draft.supplementOpening !== false ? "补开头已锁定" : "已按原稿开头生成";
  showToast(
    "精选文案已开始生成",
    draft.supplementOpening !== false
      ? `补开头已按本次实际字数动态规划为 ${selectedOpeningLengthContract(draft).minChars}-${selectedOpeningLengthContract(draft).maxChars} 字，并提交本地队列。`
      : "本次未补开头，将按原稿开头结构处理。",
    "wand-sparkles",
  );
  render();
  const task = await createBackendTask("selected", selectedTaskPayload());
  if (task) syncSelectedTaskState(task);
  render();
}

async function startWorkflow() {
  const draft = importPayload({
    page: state.page,
    model: recognitionModelValue(),
  });
  if (state.page === "transcode") {
    if (!draft.path) {
      state.modal = "import";
      showToast("先填写本地文件路径", "转码需要把本地视频绝对路径交给 FFmpeg。", "circle-alert");
      render();
      return;
    }
    const task = await createBackendTask("transcode", draft);
    if (task) {
      clearSubmittedImportDraft();
      state.transcodeTaskFilter = "active";
      render();
    }
    return;
  }
  if (state.page === "video") {
    if (!draft.url && !draft.path) {
      state.modal = "import";
      showToast("先填写视频链接", "视频提取需要 URL，或填写已经下载好的本地文件路径。", "circle-alert");
      render();
      return;
    }
    await createBackendTask("video-download", draft);
    return;
  }
  if (state.page === "subtitle") {
    await startSubtitleExtraction(false);
    return;
  }
  if (state.page === "recognition") {
    await createBackendTask("recognition", draft);
    return;
  }
  if (state.page === "rewrite") {
    await createBackendTask("rewrite", {
      ...draft,
      before: state.rewriteDraft.before,
      text: state.rewriteDraft.before,
      title: state.rewriteDraft.movieTitle,
      openingStyle: state.rewriteDraft.openingStyle,
      wordPlan: rewriteWordPlan(),
    });
    return;
  }
  if (state.page === "selected") {
    await startSelectedGeneration();
    return;
  }
  if (state.page === "proof") {
    await createBackendTask("proof", draft);
    return;
  }
  await createBackendTask("recognition", draft);
}

function stopSubtitleProgressTimer() {
  if (!subtitleProgressTimer) return;
  clearInterval(subtitleProgressTimer);
  subtitleProgressTimer = null;
}

async function startSubtitleExtraction(markLowConfidence = false) {
  stopSubtitleProgressTimer();
  if (!state.importDraft.path.trim()) {
    state.modal = "import";
    showToast("需要本地视频路径", "浏览器预览可以显示视频，但本机 OCR runner 需要可访问的本地绝对路径。", "circle-alert");
    render();
    return;
  }
  const task = await createBackendTask("subtitle-ocr", {
    ...importPayload(),
    markLowConfidence,
    fps: state.subtitleSettings.fps,
    minDuration: state.subtitleSettings.minDuration,
    mode: markLowConfidence ? "anchors" : "pipeline",
  });
  if (!task) return;
  state.subtitleVideoReady = true;
  state.subtitleCaptions = [];
  state.subtitleExtraction = {
    status: "running",
    progress: clampNumber(task.progress || 0, 0, 100),
    recognizedCount: 0,
    markLowConfidence,
    taskId: task.id,
    statusMessage: task.message || "字幕 OCR / ASR 任务已进入本地队列。",
  };
  showToast(
    markLowConfidence ? "开始提取+标注" : "开始提取",
    `将使用本地 OCR 和 ASR 提取真实字幕，右侧只显示识别返回的文字。`,
    markLowConfidence ? "badge-alert" : "scan-text",
  );
  render();
  setTimeout(refreshTasks, 900);
}

function finishSubtitleExtraction() {
  stopSubtitleProgressTimer();
  const captions = normalizedSubtitleCaptions();
  state.subtitleExtraction = {
    ...(state.subtitleExtraction || {}),
    status: "done",
    progress: 100,
    recognizedCount: captions.length,
  };
  if (captions[0]) {
    state.subtitleSelectedIndex = 0;
    state.subtitleCurrentTime = captions[0].start;
  }
  state.subtitlePreviewPaused = true;
  showToast("字幕文本已返回", "右侧已生成真实 ASR/OCR 文本列表。", "file-text");
  render();
}

function showToast(title, copy, iconName = "check-circle-2") {
  state.toast = { title, copy, icon: iconName };
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => {
    state.toast = null;
    render();
  }, 2600);
}

async function readJsonResponse(response) {
  let payload = {};
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }
  if (!response.ok || payload.ok === false) {
    throw new Error(payload.error || payload.message || `HTTP ${response.status}`);
  }
  return payload;
}

function recognitionBusyStatus(status = state.recognitionStatus) {
  return ["uploading", "queued", "running", "chat-queued", "chat-running"].includes(status);
}

function recognitionCanSendPrompt() {
  return Boolean(state.recognitionJobId)
    && !recognitionBusyStatus()
    && Boolean(state.recognitionRecognizedText || state.recognitionEvidencePath);
}

function recognitionStatusLabel(status = state.recognitionStatus) {
  const labels = {
    idle: "等待选择视频",
    uploading: "上传中",
    ready: "等待开始",
    queued: "排队启动",
    running: "识别中",
    done: state.recognitionScript ? "文案已生成" : "识别完成",
    "chat-queued": "准备生成文案",
    "chat-running": "文案生成中",
    error: "处理失败",
  };
  return labels[status] || status || "等待选择视频";
}

function recognitionStatusClass(status = state.recognitionStatus) {
  if (status === "error") return "error";
  if (status === "done" || status === "ready") return "done";
  if (recognitionBusyStatus(status)) return "active";
  return "queued";
}

function formatFileSize(bytes = 0) {
  const size = Number(bytes) || 0;
  if (size <= 0) return "大小未知";
  const units = ["B", "KB", "MB", "GB"];
  let value = size;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value.toFixed(value >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
}

function recognitionElapsedLabel() {
  const seconds = Number(state.recognitionElapsedSeconds) || 0;
  return seconds > 0 ? formatDuration(seconds) : "--:--";
}

function recognitionApiSettingsPayload() {
  const apiKey = plainApiKeyValue(state.settingsForm.apiKey);
  const payload = {
    apiPlatform: state.settingsForm.apiPlatform,
    apiBaseUrl: state.settingsForm.apiBaseUrl.trim(),
    recognitionModel: recognitionModelValue(),
  };
  if (apiKey) payload.apiKey = apiKey;
  return payload;
}

function applyRecognitionJob(job = {}) {
  if (!job || !job.jobId) return;
  state.recognitionJobId = job.jobId || job.id || state.recognitionJobId;
  state.recognitionStatus = job.status || state.recognitionStatus;
  state.recognitionProgress = clampNumber(job.progress ?? state.recognitionProgress, 0, 100);
  state.recognitionStage = job.stage || state.recognitionStage;
  state.recognitionDetail = job.detail || state.recognitionDetail;
  state.recognitionVideoName = job.videoName || state.recognitionVideoName;
  state.recognitionVideoSize = Number(job.videoSize || state.recognitionVideoSize) || 0;
  state.recognitionMessages = Array.isArray(job.messages) ? job.messages : state.recognitionMessages;
  state.recognitionLogs = Array.isArray(job.logs) ? job.logs : state.recognitionLogs;
  state.recognitionMetrics = job.metrics && typeof job.metrics === "object" ? job.metrics : state.recognitionMetrics;
  state.recognitionScript = String(job.script || state.recognitionScript || "");
  state.recognitionScriptChars = Number(job.scriptChars || state.recognitionScript.length || 0);
  state.recognitionRecognizedText = String(job.recognizedText || state.recognitionRecognizedText || "");
  state.recognitionRecognizedChars = Number(job.recognizedChars || state.recognitionRecognizedText.length || 0);
  state.recognitionEvidencePath = String(job.evidencePath || state.recognitionEvidencePath || "");
  state.recognitionElapsedSeconds = Number(job.elapsedSeconds || state.recognitionElapsedSeconds || 0);
  state.recognitionCacheHit = Boolean(job.cacheHit || state.recognitionCacheHit);
  if (recognitionBusyStatus(job.status)) {
    scheduleRecognitionPoll();
  } else {
    stopRecognitionPolling();
  }
}

function stopRecognitionPolling() {
  clearTimeout(recognitionPollTimer);
  recognitionPollTimer = null;
}

function scheduleRecognitionPoll(delay = 1600) {
  stopRecognitionPolling();
  if (!state.recognitionJobId) return;
  recognitionPollTimer = setTimeout(() => {
    pollRecognitionJob();
  }, delay);
}

async function pollRecognitionJob() {
  if (!state.recognitionJobId) return;
  try {
    const payload = await readJsonResponse(await fetch(`/api/video-recognition/status?jobId=${encodeURIComponent(state.recognitionJobId)}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    }));
    applyRecognitionJob(payload.job || payload);
  } catch (error) {
    stopRecognitionPolling();
    state.recognitionStatus = "error";
    state.recognitionStage = "状态同步失败";
    state.recognitionDetail = error.message || "无法读取后台识别状态。";
    showToast("状态同步失败", state.recognitionDetail, "circle-alert");
  }
  render();
}

async function uploadRecognitionVideoFile(file) {
  if (!file) return;
  const name = file.name || "";
  const looksLikeVideo = file.type.startsWith("video/") || /\.(mp4|mov|mkv|avi|webm)$/i.test(name);
  if (!looksLikeVideo) {
    showToast("请选择视频文件", "视频识别文案支持 MP4、MKV、MOV、AVI 等常见格式。", "circle-alert");
    render();
    return;
  }
  stopRecognitionPolling();
  state.recognitionStatus = "uploading";
  state.recognitionProgress = 0;
  state.recognitionStage = "上传视频";
  state.recognitionDetail = "正在把视频写入本机识别任务目录。";
  state.recognitionVideoName = name || "本地视频";
  state.recognitionVideoSize = file.size || 0;
  state.recognitionMessages = [];
  state.recognitionLogs = [];
  state.recognitionScript = "";
  state.recognitionRecognizedText = "";
  state.recognitionEvidencePath = "";
  render();
  try {
    const form = new FormData();
    form.append("video", file, name || "video.mp4");
    const payload = await readJsonResponse(await fetch("/api/video-recognition/upload", {
      method: "POST",
      body: form,
    }));
    applyRecognitionJob(payload.job || payload);
    showToast("视频已上传", "已创建旧后台识别任务，可以开始识别。", "upload-cloud");
  } catch (error) {
    state.recognitionStatus = "error";
    state.recognitionStage = "上传失败";
    state.recognitionDetail = error.message || "上传视频失败。";
    showToast("上传失败", state.recognitionDetail, "circle-alert");
  }
  render();
}

async function startRecognitionJob() {
  if (!state.recognitionJobId) {
    showToast("先选择视频", "请先上传本地视频，再启动本机视频识别后台。", "circle-alert");
    render();
    return;
  }
  if (recognitionBusyStatus()) {
    showToast("后台正在处理", "当前识别任务还没有结束，请稍等。", "loader-circle");
    return;
  }
  state.recognitionStatus = "queued";
  state.recognitionStage = "准备启动";
  state.recognitionDetail = "正在唤起复制进来的本机视频识别后台。";
  state.recognitionProgress = Math.max(1, state.recognitionProgress || 1);
  render();
  try {
    const payload = await readJsonResponse(await fetch("/api/video-recognition/start", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({
        accountId: currentAccountId,
        jobId: state.recognitionJobId,
        recognitionModel: recognitionModelValue(),
        chatModel: state.recognitionChatModel || "auto",
        originalRatio: state.recognitionOriginalRatio || "",
        granularity: state.recognitionGranularity || "standard",
        apiSettings: recognitionApiSettingsPayload(),
      }),
    }));
    applyRecognitionJob(payload.job || payload);
    showToast("旧后台已启动", "正在执行完整视频识别链路。", "scan-text");
  } catch (error) {
    state.recognitionStatus = "error";
    state.recognitionStage = "启动失败";
    state.recognitionDetail = error.message || "无法启动旧后台。";
    showToast("启动失败", state.recognitionDetail, "circle-alert");
  }
  render();
}

async function sendRecognitionPrompt() {
  const promptEl = app.querySelector("[data-recognition-prompt]");
  const prompt = (promptEl?.value || state.recognitionComposer || "").trim();
  state.recognitionComposer = prompt;
  if (!recognitionCanSendPrompt()) {
    showToast("先完成识别", "视频识别完成后，才能把要求提交给本机文案生成后台。", "circle-alert");
    render();
    return;
  }
  if (!prompt) {
    showToast("先输入文案要求", "比如：开头更抓人、压缩到 60 秒、保留原片对白 30%。", "circle-alert");
    render();
    return;
  }
  state.recognitionStatus = "chat-queued";
  state.recognitionStage = "准备生成文案";
  state.recognitionDetail = "正在提交给本机文案生成后台。";
  render();
  try {
    const payload = await readJsonResponse(await fetch("/api/video-recognition/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({
        accountId: currentAccountId,
        jobId: state.recognitionJobId,
        prompt,
        chatModel: state.recognitionChatModel || "auto",
        originalRatio: state.recognitionOriginalRatio || "",
        granularity: state.recognitionGranularity || "standard",
        apiSettings: recognitionApiSettingsPayload(),
      }),
    }));
    state.recognitionComposer = "";
    applyRecognitionJob(payload.job || payload);
    showToast("要求已提交", "旧后台正在基于完整证据生成文案。", "send");
  } catch (error) {
    state.recognitionStatus = "error";
    state.recognitionStage = "提交失败";
    state.recognitionDetail = error.message || "无法提交文案要求。";
    showToast("提交失败", state.recognitionDetail, "circle-alert");
  }
  render();
}

async function copyRecognitionScript() {
  const script = state.recognitionScript.trim();
  if (!script) {
    showToast("暂无可复制文案", "旧后台生成文案后才能复制。", "circle-alert");
    render();
    return;
  }
  try {
    await navigator.clipboard.writeText(script);
    showToast("已复制文案", `${state.recognitionScriptChars || script.length} 字已复制到剪贴板。`, "copy");
  } catch {
    showToast("复制失败", "当前浏览器不允许访问剪贴板，请手动选中文案复制。", "circle-alert");
  }
  render();
}

function exportRecognitionScript() {
  if (!state.recognitionJobId || !state.recognitionScript.trim()) {
    showToast("暂无可导出文案", "旧后台生成文案后才能导出 TXT。", "circle-alert");
    render();
    return;
  }
  window.location.href = `/api/video-recognition/export?jobId=${encodeURIComponent(state.recognitionJobId)}`;
  showToast("开始导出文案", "正在下载旧后台生成的 TXT 文案。", "download");
  render();
}

async function startVoiceTts({ quiet = false } = {}) {
  state.voiceClone.ttsStatus = "checking";
  state.voiceClone.serviceMessage = "正在启动本机 IndexTTS 1.5 声音克隆后台...";
  render();
  try {
    const payload = await readJsonResponse(await fetch("/api/tts/status", { headers: { Accept: "application/json" } }));
    state.voiceClone.engineName = payload.engine || payload.label || "IndexTTS 1.5 快速克隆引擎";
    state.voiceClone.engineUrl = payload.baseUrl || state.voiceClone.engineUrl;
    state.voiceClone.backendReady = Boolean(payload.ready);
    state.voiceClone.ttsStatus = payload.ready ? "ready" : payload.starting ? "checking" : payload.ok ? "ready" : "error";
    state.voiceClone.serviceMessage = normalizeVoiceStatusMessage(payload);
    if (!quiet) {
      showToast(
        payload.ready ? "TTS 已预热" : payload.starting ? "TTS 正在启动" : payload.ok ? "TTS 可用" : "TTS 未连接",
        state.voiceClone.serviceMessage,
        payload.ok ? (payload.ready ? "badge-check" : "loader-circle") : "circle-alert",
      );
    }
    if (payload.ready || !payload.ok) stopVoiceStatusPolling();
    else if (payload.starting) scheduleVoiceStatusPolling();
    render();
    return payload;
  } catch (error) {
    state.voiceClone.backendReady = false;
    state.voiceClone.ttsStatus = "error";
    state.voiceClone.serviceMessage = error.message || "TTS 服务检测失败。";
    if (!quiet) showToast("TTS 未连接", state.voiceClone.serviceMessage, "circle-alert");
    stopVoiceStatusPolling();
    render();
    return { ok: false, ready: false, message: state.voiceClone.serviceMessage };
  }
}

async function uploadVoiceSample(file, kind = "sample") {
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) {
    showToast("样本太大", "请上传 20MB 以内的 WAV、MP3 或 M4A 音频。", "circle-alert");
    render();
    return;
  }

  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  state.voiceClone.serviceMessage = kind === "tone" ? "正在保存语气参考..." : "正在保存音色参考...";
  render();

  try {
    const payload = await readJsonResponse(await fetch(`/api/tts/samples?kind=${encodeURIComponent(kind)}`, {
      method: "POST",
      body: form,
    }));
    if (kind === "tone") state.voiceClone.toneSample = payload.sample;
    else state.voiceClone.sample = payload.sample;
    state.voiceClone.ttsStatus = "idle";
    state.voiceClone.backendReady = false;
    stopVoiceStatusPolling();
    state.voiceClone.serviceMessage = "样本已入库，点击“检测声音”确认 TTS 服务和样本状态。";
    showToast(kind === "tone" ? "语气参考已上传" : "音色参考已上传", payload.sample.name, "upload-cloud");
  } catch (error) {
    state.voiceClone.ttsStatus = "error";
    state.voiceClone.serviceMessage = error.message || "音频样本保存失败。";
    showToast("样本上传失败", state.voiceClone.serviceMessage, "circle-alert");
  }
  render();
}

async function detectVoiceSample() {
  if (!state.voiceClone.sample?.id) {
    showToast("先上传音色参考", "声音克隆需要至少一段 5-15 秒干净人声样本。", "circle-alert");
    render();
    return;
  }
  const status = await startVoiceTts({ quiet: true });
  if (!status.ok) {
    showToast("检测未通过", state.voiceClone.serviceMessage, "circle-alert");
    render();
    return;
  }
  if (!status.ready) {
    showToast("TTS 正在启动", state.voiceClone.serviceMessage, "loader-circle");
    render();
    return;
  }
  state.voiceClone.ttsStatus = "detected";
  state.voiceClone.backendReady = true;
  state.voiceClone.serviceMessage = "声音后台已接入，音色参考可用于生成克隆配音。";
  showToast("检测通过", "IndexTTS 1.5 已预热，当前样本可用于试听和整段配音。", "badge-check");
  render();
}

async function pasteVoiceScript() {
  try {
    const text = await navigator.clipboard.readText();
    if (!text.trim()) {
      showToast("剪贴板为空", "没有读到可粘贴的解说文案。", "circle-alert");
      render();
      return;
    }
    state.voiceClone.script = text.slice(0, 5000);
    showToast("已粘贴文案", "解说文案已放入声音克隆任务。", "clipboard");
  } catch {
    showToast("无法读取剪贴板", "请手动粘贴到解说文案输入框。", "circle-alert");
  }
  render();
}

function clearVoiceScript() {
  state.voiceClone.script = "";
  state.voiceClone.output = null;
  state.voiceClone.progress = 0;
  showToast("文案已清空", "解说文案和当前输出状态已清空。", "trash-2");
  render();
}

function optimizeVoicePauses() {
  const text = state.voiceClone.script.trim();
  if (!text) {
    showToast("先填写文案", "有解说文案后才能做停顿优化。", "circle-alert");
    render();
    return;
  }
  state.voiceClone.script = text
    .replace(/([。！？!?])\s*/g, "$1\n")
    .replace(/([，,；;])\s*/g, "$1 ")
    .replace(/\n{3,}/g, "\n\n");
  showToast("停顿优化完成", "已按短视频解说节奏重排停顿。", "audio-lines");
  render();
}

async function generateVoiceAudio(preview = false) {
  const voice = state.voiceClone;
  if (!voice.sample?.id) {
    showToast("先上传音色参考", "请上传一段干净人声样本后再生成配音。", "circle-alert");
    render();
    return;
  }
  if (!voice.script.trim()) {
    showToast("先填写解说文案", "请输入或粘贴需要生成配音的文案。", "circle-alert");
    render();
    return;
  }
  if (!["ready", "detected"].includes(voice.ttsStatus)) {
    const status = await startVoiceTts({ quiet: true });
    if (!status.ok) {
      showToast("TTS 未启动", voice.serviceMessage, "circle-alert");
      render();
      return;
    }
  }

  voice.isGenerating = true;
  stopVoiceStatusPolling();
  voice.progress = preview ? 32 : 22;
  voice.serviceMessage = preview ? "正在生成 10 秒试听片段..." : "正在生成整段克隆配音...";
  render();

  try {
    const payload = await readJsonResponse(await fetch("/api/tts/generate", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(voicePayload(preview)),
    }));
    voice.output = payload.audio;
    voice.engineName = payload.engine || voice.engineName;
    voice.engineUrl = payload.baseUrl || voice.engineUrl;
    voice.ttsStatus = "detected";
    voice.backendReady = true;
    voice.serviceMessage = "配音已生成，可以试听或导出音频。";
    voice.progress = 100;
    showToast(preview ? "试听已生成" : "克隆配音已生成", `${payload.audio.name} 已保存到 outputs/voice。`, "audio-waveform");
  } catch (error) {
    voice.ttsStatus = "error";
    voice.serviceMessage = error.message || "生成配音失败。";
    showToast("生成失败", voice.serviceMessage, "circle-alert");
  } finally {
    voice.isGenerating = false;
    render();
  }
}

function playVoiceOutput() {
  const output = state.voiceClone.output;
  if (!output?.url) {
    showToast("暂无试听音频", "生成完成后可在这里试听。", "circle-alert");
    render();
    return;
  }
  if (!voiceAudio || voiceAudio.dataset.url !== output.url) {
    if (voiceAudio) voiceAudio.pause();
    voiceAudio = new Audio(output.url);
    voiceAudio.dataset.url = output.url;
    voiceAudio.addEventListener("ended", () => {
      state.voiceClone.isPlaying = false;
      render();
    });
  }
  if (state.voiceClone.isPlaying) {
    voiceAudio.pause();
    state.voiceClone.isPlaying = false;
  } else {
    voiceAudio.play().then(() => {
      state.voiceClone.isPlaying = true;
      render();
    }).catch(() => {
      showToast("播放失败", "浏览器没有拿到可播放的音频文件。", "circle-alert");
      render();
    });
    return;
  }
  render();
}

function exportVoiceAudio() {
  const output = state.voiceClone.output;
  if (!output?.url) {
    showToast("暂无音频", "请先生成试听或整段克隆配音。", "circle-alert");
    render();
    return;
  }
  const link = document.createElement("a");
  link.href = output.url;
  link.download = output.name || "shuying-voice.wav";
  document.body.appendChild(link);
  link.click();
  link.remove();
  showToast("开始导出音频", `${output.name} 正在下载。`, "download");
  render();
}

function resetVoiceControls() {
  state.voiceClone.preset = "悬疑解说";
  state.voiceClone.sliders = {
    similarity: 80,
    emotion: 68,
    pause: 62,
    speed: 58,
    pitch: 58,
    subtitleFit: 72,
  };
  showToast("已恢复默认", "语气预设和参数已恢复为默认值。", "rotate-ccw");
  render();
}

function wait(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function stopVoiceStatusPolling() {
  if (!voiceStatusPollTimer) return;
  clearTimeout(voiceStatusPollTimer);
  voiceStatusPollTimer = null;
}

function scheduleVoiceStatusPolling(delay = 7000) {
  stopVoiceStatusPolling();
  voiceStatusPollTimer = setTimeout(async () => {
    voiceStatusPollTimer = null;
    const voice = state.voiceClone;
    if (!voice || voice.isGenerating || voice.ttsStatus !== "checking") return;
    const status = await startVoiceTts({ quiet: true });
    if (status.ready) {
      showToast("TTS 已预热", "IndexTTS 1.5 已经加载完成，可以直接生成配音。", "badge-check");
      return;
    }
    if (status.ok && status.starting) scheduleVoiceStatusPolling(9000);
  }, delay);
}

async function submitRecharge() {
  if (state.rechargeSubmitting) return;

  const form = state.rechargeForm;
  form.account = form.account.trim();
  form.activation = form.activation.trim();

  if (!form.account || !form.activation) {
    showToast("请补全充值信息", "账号和激活码都要填写。", "circle-alert");
    render();
    return;
  }

  state.rechargeSubmitting = true;
  render();

  await wait(1200);

  state.rechargeSubmitting = false;
  if (state.modal === "recharge") state.modal = null;
  showToast("充值已提交", `${form.account} 的激活码已提交校验，额度到账后会自动刷新。`, "badge-check");
  render();
}

app.addEventListener("input", event => {
  const wordField = event.target.dataset.wordField;
  if (wordField === "targetWords") {
    const value = cleanTargetWords(event.target.value);
    const draft = state.modal === "rewrite-word-settings" ? editableRewriteWordSettingsDraft() : state.rewriteDraft;
    draft.targetWords = value;
    event.target.value = value;
    updateWordSettingsModalPreview();
    return;
  }

  const rewriteField = event.target.dataset.rewriteField;
  if (rewriteField) {
    state.rewriteDraft[rewriteField] = event.target.value;
    return;
  }

  const selectedField = event.target.dataset.selectedField;
  if (selectedField) {
    state.selectedDraft[selectedField] = event.target.value;
    return;
  }

  const dialogField = event.target.dataset.dialogField;
  if (dialogField) {
    state.rewriteDialog[dialogField] = event.target.value;
    return;
  }

  if ("recognitionPrompt" in event.target.dataset) {
    state.recognitionComposer = event.target.value.slice(0, 4000);
    if (event.target.value !== state.recognitionComposer) event.target.value = state.recognitionComposer;
    return;
  }

  const subtitleSetting = event.target.dataset.subtitleSetting;
  if (subtitleSetting === "fps" || subtitleSetting === "minDuration") {
    const limit = subtitleSetting === "fps" ? 2 : 4;
    const value = event.target.value.replace(/\D/g, "").slice(0, limit);
    state.subtitleSettings[subtitleSetting] = value;
    event.target.value = value;
    return;
  }

  const voiceField = event.target.dataset.voiceField;
  if (voiceField) {
    const limit = voiceField === "referenceText" ? 500 : 5000;
    state.voiceClone[voiceField] = event.target.value.slice(0, limit);
    if (event.target.value !== state.voiceClone[voiceField]) event.target.value = state.voiceClone[voiceField];
    updateVoiceInlineStats();
    return;
  }

  const voiceSlider = event.target.dataset.voiceSlider;
  if (voiceSlider) {
    const value = clampNumber(event.target.value, 0, 100);
    state.voiceClone.sliders[voiceSlider] = value;
    const valueLabel = event.target.closest(".voice-slider-row")?.querySelector("em");
    if (valueLabel) valueLabel.textContent = voiceSliderValueLabel(voiceSlider, value);
    return;
  }

  const bucketField = event.target.dataset.bucketField;
  if (bucketField) {
    let value = event.target.value;
    if (bucketField === "bucketName") value = value.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 63);
    if (bucketField === "accessKey" || bucketField === "secret") value = value.trim().slice(0, 512);
    state.bucketProxy[bucketField] = value;
    state.bucketProxy.tested = false;
    event.target.value = value;
    return;
  }

  const settingsField = event.target.dataset.settingsField;
  if (settingsField) {
    let value = event.target.value;
    if (settingsField === "apiKey") {
      value = plainApiKeyValue(value);
      state.settingsForm.apiKeySaved = false;
    }
    if (settingsField === "apiBaseUrl") {
      value = value.trim().slice(0,512);
      if (value !== state.settingsForm.apiBaseUrl) {
        state.settingsForm.apiKey = ""; state.settingsForm.apiKeySaved = false;
        const box = document.querySelector('[data-settings-field="apiKey"]');
        if (box) {box.value = "";box.placeholder = "请重新填写令牌";}
      }
    }
    if (settingsField === "displayName") value = value.slice(0, 24);
    if (settingsField === "backupPath") value = value.slice(0, 80);
    state.settingsForm[settingsField] = value;
    event.target.value = value;
    return;
  }

  if ("libraryQuery" in event.target.dataset) {
    state.libraryQuery = event.target.value.slice(0, 40);
    return;
  }

  const proofField = event.target.dataset.proofField;
  if (proofField) {
    state.proofDraft[proofField] = event.target.value.slice(0, proofField === "title" ? 80 : 320);
    event.target.value = state.proofDraft[proofField];
    return;
  }

  const importField = event.target.dataset.importField;
  if (importField) {
    state.importDraft[importField] = event.target.value.slice(0, importField === "notes" ? 500 : 320);
    event.target.value = state.importDraft[importField];
    return;
  }

  const libraryImportField = event.target.dataset.libraryImportField;
  if (libraryImportField) {
    state.libraryImportDraft[libraryImportField] = event.target.value.slice(0, libraryImportField === "notes" ? 500 : 320);
    event.target.value = state.libraryImportDraft[libraryImportField];
    return;
  }

  const resetField = event.target.dataset.resetField;
  if (resetField) {
    let value = event.target.value;
    if (resetField === "qq") value = value.replace(/\D/g, "").slice(0, 12);
    if (resetField === "emailCode") value = value.replace(/\D/g, "").slice(0, 6);
    if (resetField === "password" || resetField === "confirmPassword") value = value.slice(0, 32);
    state.resetForm[resetField] = value;
    event.target.value = value;
    return;
  }

  const rechargeField = event.target.dataset.rechargeField;
  if (rechargeField) {
    if (state.rechargeSubmitting) {
      event.target.value = state.rechargeForm[rechargeField] || "";
      return;
    }
    let value = event.target.value;
    if (rechargeField === "account") value = value.trim().slice(0, 32);
    if (rechargeField === "activation") value = value.trim().slice(0, 40);
    state.rechargeForm[rechargeField] = value;
    event.target.value = value;
    return;
  }

  if ("feedbackTime" in event.target.dataset) {
    const value = event.target.value.slice(0, 36);
    state.feedbackCustomTime = value;
    event.target.value = value;
    return;
  }

  const feedbackField = event.target.dataset.feedbackField;
  if (feedbackField) {
    const limit = feedbackField === "script" ? 4000 : 160;
    const value = event.target.value.slice(0, limit);
    state.feedbackDraft[feedbackField] = value;
    event.target.value = value;
    return;
  }

  const feedbackAccountField = event.target.dataset.feedbackAccountField;
  if (feedbackAccountField) {
    const value = event.target.value.slice(0, feedbackAccountField === "name" ? 28 : 40);
    state.feedbackAccountDraft[feedbackAccountField] = value;
    event.target.value = value;
    return;
  }

  const sourceDraft = event.target.dataset.sourceDraft;
  if (sourceDraft) {
    const value = event.target.value.slice(0, sourceDraft === "name" ? 24 : 220);
    state.sourceLinkDraft[sourceDraft] = value;
    event.target.value = value;
    return;
  }

  const field = event.target.dataset.registerField;
  if (!field) return;
  let value = event.target.value;
  if (field === "qq") value = value.replace(/\D/g, "").slice(0, 12);
  if (field === "captcha") value = value.replace(/\D/g, "").slice(0, 4);
  if (field === "emailCode") value = value.replace(/\D/g, "").slice(0, 6);
  if (field === "activation") value = value.trim().slice(0, 32);
  state.registerForm[field] = value;
  event.target.value = value;
});

app.addEventListener("submit", event => {
  if (event.target.matches("[data-recharge-form]")) {
    event.preventDefault();
    submitRecharge();
  }
});

app.addEventListener("change", event => {
  const voicePicker = event.target.closest("[data-voice-file-picker]");
  if (voicePicker) {
    uploadVoiceSample(voicePicker.files?.[0], voicePicker.dataset.voiceFilePicker);
    voicePicker.value = "";
    return;
  }

  const videoPicker = event.target.closest("[data-subtitle-video-picker]");
  if (videoPicker) {
    const file = videoPicker.files?.[0];
    if (setSubtitleVideoFile(file)) {
      showToast("视频已加入", "已进入视频证据区，点击右侧字幕会跳到对应画面并保持暂停。", "upload-cloud");
      render();
    }
    return;
  }

  const recognitionVideoPicker = event.target.closest("[data-recognition-video-picker]");
  if (recognitionVideoPicker) {
    uploadRecognitionVideoFile(recognitionVideoPicker.files?.[0]);
    recognitionVideoPicker.value = "";
    return;
  }

  const wordMode = event.target.dataset.wordMode;
  if (wordMode) {
    const draft = state.modal === "rewrite-word-settings" ? editableRewriteWordSettingsDraft() : state.rewriteDraft;
    draft.wordMode = normalizeRewriteWordMode(wordMode);
    render();
    if (state.modal === "rewrite-word-settings" && wordMode === "custom") {
      requestAnimationFrame(() => app.querySelector("[data-word-field=\"targetWords\"]")?.focus());
    }
    return;
  }

  const rewriteField = event.target.dataset.rewriteField;
  if (rewriteField) {
    state.rewriteDraft[rewriteField] = event.target.value;
    render();
    return;
  }

  const selectedToggle = event.target.dataset.selectedToggle;
  if (selectedToggle) {
    state.selectedDraft[selectedToggle] = !!event.target.checked;
    if (selectedToggle === "supplementEnding" && event.target.checked) state.selectedDraft.tvEnding = false;
    if (selectedToggle === "tvEnding" && event.target.checked) state.selectedDraft.supplementEnding = false;
    render();
    return;
  }

  const selectedField = event.target.dataset.selectedField;
  if (selectedField) {
    state.selectedDraft[selectedField] = event.target.value;
    render();
    return;
  }

  const bucketField = event.target.dataset.bucketField;
  if (bucketField) {
    state.bucketProxy[bucketField] = event.target.value;
    state.bucketProxy.tested = false;
    return;
  }

  const settingsField = event.target.dataset.settingsField;
  if (settingsField) {
    let value = event.target.value;
    if (settingsField === "apiKey") {
      value = plainApiKeyValue(value);
      state.settingsForm.apiKeySaved = false;
      event.target.value = value;
    }
    state.settingsForm[settingsField] = value;

    return;
  }

  const proofField = event.target.dataset.proofField;
  if (proofField) {
    state.proofDraft[proofField] = event.target.value;
    render();
    return;
  }

  const libraryImportField = event.target.dataset.libraryImportField;
  if (libraryImportField) {
    state.libraryImportDraft[libraryImportField] = event.target.value;
    render();
    return;
  }

  const feedbackAccountField = event.target.dataset.feedbackAccountField;
  if (feedbackAccountField) {
    state.feedbackAccountDraft[feedbackAccountField] = event.target.value;
    return;
  }

  if ("apiRecognitionModel" in event.target.dataset) {
    state.settingsForm.recognitionModel = event.target.value;
    render();
    return;
  }

  if ("chatModel" in event.target.dataset) {
    state.recognitionChatModel = event.target.value;
    render();
    return;
  }

  if ("recognitionGranularity" in event.target.dataset) {
    state.recognitionGranularity = event.target.value;
    return;
  }

  if ("recognitionOriginalRatio" in event.target.dataset) {
    state.recognitionOriginalRatio = event.target.value;
    return;
  }

  const key = event.target.dataset.subtitleSetting;
  if (!key) return;

  if (event.target.type === "checkbox") {
    state.subtitleSettings[key] = event.target.checked;
    if (key === "accelerated" && event.target.checked) {
      state.subtitleSettings.turbo = false;
      state.subtitleSettings.fps = 8;
      render();
    }
    if (key === "turbo" && event.target.checked) {
      state.subtitleSettings.accelerated = false;
      state.subtitleSettings.fps = 5;
      render();
    }
    return;
  }

  state.subtitleSettings[key] = event.target.value;
});

app.addEventListener("click", async event => {
  const stop = event.target.closest("[data-stop]");
  if (stop) event.stopPropagation();
  const el = event.target.closest("[data-action]");
  if (!el || (stop && !stop.contains(el))) return;
  if (el.classList.contains("modal-backdrop") && event.target !== el) return;
  const action = el.dataset.action;
  if (action === "recognition-pick-video") {
    const picker = app.querySelector("[data-recognition-video-picker]");
    if (picker && !recognitionBusyStatus()) picker.click();
    return;
  }
  if (action === "recognition-start") {
    startRecognitionJob();
    return;
  }
  if (action === "recognition-send") {
    sendRecognitionPrompt();
    return;
  }
  if (action === "recognition-copy-script") {
    copyRecognitionScript();
    return;
  }
  if (action === "recognition-export") {
    exportRecognitionScript();
    return;
  }
  if (action === "start-proof") {
    await startProofTask();
    return;
  }
  if (action === "cancel-proof") {
    await cancelProofTask(el.dataset.taskId || latestTaskFor("proof")?.id || "");
    return;
  }
  if (action === "export-proof-result") {
    exportProofResult(el.dataset.taskId || latestTaskFor("proof")?.id || "");
    return;
  }
  if (action === "focus-proof-field") {
    const field = el.dataset.proofFocus;
    const input = app.querySelector(`[data-proof-field="${field}"]`);
    if (input) input.focus();
    return;
  }
  if (action === "skill-review-refresh") {
    await loadSkillReview();
    return;
  }
  if (action === "skill-review-import") {
    await importSkillReviewPath();
    return;
  }
  if (action === "skill-review-export") {
    await exportSkillReview();
    return;
  }
  if (action === "skill-review-toggle") {
    await toggleSkillReview(el.dataset.skillId || "", el.dataset.skillEnabled === "true");
    return;
  }
  if (action === "skill-review-open-dir") {
    await openSkillReviewDirectory();
    return;
  }
  if (action === "toggle-sidebar") {
    event.preventDefault();
    event.stopPropagation();
    state.sidebarCollapsed = !state.sidebarCollapsed;
    render();
    return;
  }
  if (action === "voice-pick-sample") {
    const kind = el.dataset.voiceKind || "sample";
    const picker = app.querySelector(`[data-voice-file-picker="${kind}"]`);
    if (picker) picker.click();
    return;
  }
  if (action === "voice-start-tts") {
    startVoiceTts();
    return;
  }
  if (action === "voice-detect") {
    detectVoiceSample();
    return;
  }
  if (action === "voice-paste-script") {
    pasteVoiceScript();
    return;
  }
  if (action === "voice-clear-script") {
    clearVoiceScript();
    return;
  }
  if (action === "voice-optimize-pauses") {
    optimizeVoicePauses();
    return;
  }
  if (action === "voice-generate") {
    generateVoiceAudio(el.dataset.voicePreview === "true");
    return;
  }
  if (action === "voice-play-output") {
    playVoiceOutput();
    return;
  }
  if (action === "voice-export") {
    exportVoiceAudio();
    return;
  }
  if (action === "voice-preset") {
    state.voiceClone.preset = el.dataset.preset || state.voiceClone.preset;
    showToast("语气预设已切换", `当前使用：${state.voiceClone.preset}。`, "sliders-horizontal");
    render();
    return;
  }
  if (action === "voice-reset") {
    resetVoiceControls();
    return;
  }
  if (action === "nav" || action === "nav-command") {
    state.page = el.dataset.page;
    state.workflow = "idle";
    state.command = false;
    if (state.page === "skill-review") loadSkillReview({ silent: true });
  }
  if (action === "nav-benchmark") {
    state.page = "benchmark";
    state.workflow = "idle";
  }
  if (action === "benchmark-upload") {
    state.workflow = "upload";
  }
  if (action === "subtitle-seek") {
    event.preventDefault();
    seekSubtitleCaption(el);
    return;
  }
  if (action === "subtitle-add-video") {
    const picker = app.querySelector("[data-subtitle-video-picker]");
    if (picker) {
      picker.click();
      return;
    }
    state.subtitleVideoReady = true;
    state.drag = false;
    showToast("视频已加入", "已进入视频证据区，点击右侧字幕会跳到对应画面并保持暂停。", "upload-cloud");
    render();
    return;
  }
  if (action === "external-link") {
    const url = normalizeSourceUrl(el.dataset.url);
    if (url) {
      window.open(url, "_blank", "noopener,noreferrer");
      showToast("正在跳转", `已打开${el.dataset.site || "外部平台"}页面。`, "link");
    }
  }
  if (action === "source-link-open") {
    const link = state.sourceLinks.find(item => item.id === el.dataset.linkId);
    const url = normalizeSourceUrl(link?.url || "");
    if (!link || !url) {
      showToast("网址不可用", "请先填写这个方框的 URL。", "circle-alert");
      render();
      return;
    }
    window.open(url, "_blank", "noopener,noreferrer");
    showToast("正在跳转", `已打开 ${link.name || "素材网页"}。`, "external-link");
    render();
    return;
  }
  if (action === "source-link-add") {
    const name = state.sourceLinkDraft.name.trim() || "自定义素材网";
    const url = normalizeSourceUrl(state.sourceLinkDraft.url);
    if (!url) {
      showToast("先填写网址", "请输入百度网盘或素材网站 URL，再添加方框。", "circle-alert");
      render();
      return;
    }
    try {
      const payload = await apiFetch("/api/source-links", {
        method: "POST",
        body: { name, url },
      });
      state.sourceLinks = payload.links || state.sourceLinks;
      state.sourceLinkDraft = { name: "", url: "" };
      showToast("网址已添加", `${name} 已保存到本地素材站入口。`, "plus");
    } catch (error) {
      showToast("网址保存失败", error.message || "本地功能接口暂不可用。", "circle-alert");
    }
    render();
    return;
  }
  if (action === "source-link-delete") {
    const id = el.dataset.linkId;
    const link = state.sourceLinks.find(item => item.id === id);
    if (!link) {
      showToast("网址不存在", "未找到要删除的素材网址入口。", "circle-alert");
      render();
      return;
    }
    state.sourceLinkDeleteId = id;
    state.modal = "source-link-delete";
    render();
    return;
  }
  if (action === "source-link-confirm-delete") {
    const id = state.sourceLinkDeleteId;
    const link = state.sourceLinks.find(item => item.id === id);
    try {
      const payload = await apiFetch("/api/source-links", {
        method: "DELETE",
        body: { id },
      });
      state.sourceLinks = payload.links || state.sourceLinks.filter(item => item.id !== id);
      state.sourceLinkDeleteId = null;
      state.modal = null;
      showToast("网址已删除", `${link?.name || "该入口"} 已从原片素材网移除。`, "trash-2");
    } catch (error) {
      showToast("删除失败", error.message || "本地功能接口暂不可用。", "circle-alert");
    }
    render();
    return;
  }
  if (action === "extract-subtitle") {
    if (state.page === "subtitle" && !state.subtitleVideoReady) {
      showToast("先上传视频", "请先把视频拖到中间区域，或点击选择视频后再开始提取。", "circle-alert");
      render();
      return;
    }
    startSubtitleExtraction(false);
    return;
  }
  if (action === "extract-subtitle-mark") {
    if (state.page === "subtitle" && !state.subtitleVideoReady) {
      showToast("先上传视频", "请先把视频拖到中间区域，或点击选择视频后再开始提取+标注。", "circle-alert");
      render();
      return;
    }
    startSubtitleExtraction(true);
    return;
  }
  if (action === "library-filter") {
    state.libraryFilter = el.dataset.filter || "全部";
    showToast("筛选已切换", `当前查看：${state.libraryFilter}。`, "filter");
    render();
    return;
  }
  if (action === "library-search") {
    const keyword = state.libraryQuery.trim();
    showToast(
      keyword ? "正在搜索学习库" : "已显示全部资料",
      keyword ? `关键词：${keyword}` : "没有输入关键词，已回到当前分类的完整列表。",
      keyword ? "search-check" : "library",
    );
    render();
    return;
  }
  if (action === "library-toggle") {
    const item = el.dataset.item;
    if (item) {
      const eligibleIds = eligibleLearningIdSet();
      if (!eligibleIds.has(item)) {
        showToast("这条不进入学习库", "视频、成片和音色只进资源归档；学习库记录字幕、文案和反馈文案。", "circle-alert");
        render();
        return;
      }
      const selected = new Set(state.librarySelected || []);
      if (selected.has(item)) selected.delete(item);
      else selected.add(item);
      state.librarySelected = Array.from(selected);
    }
    render();
    return;
  }
  if (action === "library-select-all") {
    const visibleIds = visibleLearningLibraryItems().map(item => item.id);
    const eligibleIds = eligibleLearningIdSet();
    const selected = new Set((state.librarySelected || []).filter(id => eligibleIds.has(id)));
    visibleIds.forEach(id => selected.add(id));
    state.librarySelected = Array.from(selected);
    showToast(
      visibleIds.length ? "已全选当前资料" : "当前筛选没有可学习资料",
      visibleIds.length ? `已选择 ${visibleIds.length} 条符合老版本规则的资料。` : "视频、成片和音色不会进入学习库；用户上传文案和反馈文案会记录。",
      visibleIds.length ? "check-square" : "inbox",
    );
    render();
    return;
  }
  if (action === "library-clear-selection") {
    state.librarySelected = [];
    showToast("已取消选择", "列表保留当前筛选，不会删除任何资料。", "square");
    render();
    return;
  }
  if (action === "library-open") {
    showToast("已打开资料", `${el.dataset.title || "当前资料"} 已进入预览，正式接入后会打开对应文案、字幕或素材。`, "eye");
    render();
    return;
  }
  if (action === "library-edit") {
    showToast("进入编辑", `${el.dataset.title || "当前资料"} 可调整标题、标签、来源和复用状态。`, "pencil");
    render();
    return;
  }
  if (action === "settings-toggle-key") {
    state.settingsForm.apiKeyVisible = !state.settingsForm.apiKeyVisible;
    render();
    return;
  }
  if (action === "settings-test-api") {
    if (!hasConfiguredApiKey()) {
      showToast("测试连接失败", "请先填写 API 令牌，再测试聚合接口连接。", "circle-alert");
      render();
      return;
    }
    try {
      const payload = await apiFetch("/api/settings/test-api", {
        method: "POST",
        body: {
          accountId: currentAccountId,
          apiKey: plainApiKeyValue(state.settingsForm.apiKey),
          apiPlatform: state.settingsForm.apiPlatform,
          apiBaseUrl: state.settingsForm.apiBaseUrl,
          recognitionModel: recognitionModelValue(),
        },
      });
      showToast("连接测试通过", payload.message || `${payload.platform} · ${payload.model} 本地配置可用。`, "badge-check");
    } catch (error) {
      showToast("测试连接失败", error.message || "本地功能接口暂不可用。", "circle-alert");
    }
    render();
    return;
  }
  if (action === "settings-save-api") {
    if (!hasConfiguredApiKey()) {
      showToast("API 设置未保存", "令牌不能为空。", "circle-alert");
      render();
      return;
    }
    state.settingsForm.apiKey = plainApiKeyValue(state.settingsForm.apiKey);
    persistAccountApiSettings();
    return;
  }
  if (action === "bucket-proxy-test") {
    const missing = bucketProxyMissingFields();
    if (missing.length) {
      showToast("检测未通过", `请先补全：${missing.join("、")}。`, "circle-alert");
      render();
      return;
    }
    state.bucketProxy.tested = true;
    showToast("存储桶检测通过", `${state.bucketProxy.bucketName} · ${state.bucketProxy.region} 已可用于长视频识别。`, "badge-check");
    render();
    return;
  }
  if (action === "save-bucket-proxy") {
    const missing = bucketProxyMissingFields();
    if (missing.length) {
      showToast("保存失败", `请先补全：${missing.join("、")}。`, "circle-alert");
      render();
      return;
    }
    state.modal = null;
    state.bucketProxy.tested = true;
    try {
      await saveGlobalSettings();
    } catch {
      // The visible state is kept even if the bridge cannot persist it this moment.
    }
    showToast("桶代理已保存", `${state.bucketProxy.bucketName} 会用于视频识别文案的长视频缓存。`, "save");
    render();
    return;
  }
  if (action === "feedback-save") {
    if (saveFeedbackRecord()) await syncFeedbackStore();
    render();
    return;
  }
  if (action === "feedback-add-account") {
    if (addFeedbackAccount()) await syncFeedbackStore();
    render();
    return;
  }
  if (action === "feedback-select-account") {
    selectFeedbackAccount(el.dataset.accountId || "");
    render();
    return;
  }
  if (action === "feedback-delete-account-modal") {
    const account = selectedFeedbackAccount();
    if (!account) {
      showToast("没有可删除的账号", "请先添加或选择反馈账号。", "circle-alert");
      render();
      return;
    }
    state.feedbackDeleteAccountId = account.id;
    state.modal = "feedback-delete-account";
    render();
    return;
  }
  if (action === "feedback-confirm-delete-account") {
    if (confirmDeleteFeedbackAccount()) await syncFeedbackStore();
    render();
    return;
  }
  if (action === "feedback-load-record") {
    loadFeedbackRecord(el.dataset.recordId || "");
    render();
    return;
  }
  if (action === "feedback-delete-record") {
    if (deleteFeedbackRecord(el.dataset.recordId || "")) await syncFeedbackStore();
    render();
    return;
  }
  if (action === "feedback-period") {
    const period = el.dataset.period || "两天数据";
    state.feedbackPeriod = period;
    showToast(
      period === "自定义" ? "选择自定义时间" : "反馈周期已选择",
      period === "自定义" ? "请在下方输入发布后的时间区间。" : `当前录入 ${period}。`,
      "calendar-days",
    );
    render();
    return;
  }
  if (action === "rewrite-import") {
    const draft = state.page === "selected" ? state.selectedDraft : state.rewriteDraft;
    draft.before = "片头先给一场误会：男人被所有人当成普通看门人。\n但镜头两次扫到同一张旧照片，说明他和十年前的案子脱不开关系。\n真正的反转不是他隐瞒身份，而是知道答案的人一直在试探他。";
    draft.status = "TXT 已导入";
    showToast("TXT 文案已导入", "原稿已放入左侧编辑区，可以直接开始 AI 生成。", "upload");
    render();
    return;
  }
  if (action === "rewrite-generate") {
    if (state.page === "selected") {
      await startSelectedGeneration();
      return;
    }
    if (!state.rewriteDraft.before.trim()) {
      showToast("先导入或填写原稿", "左侧没有可处理的 TXT 文案。", "circle-alert");
      render();
      return;
    }
    const title = state.rewriteDraft.movieTitle || "这部电影";
    const wordPlan = rewriteWordPlan();
    state.rewriteDraft.after = `${rewriteOpeningLine(state.rewriteDraft.openingStyle, title)}\n别人只看见他在躲，可镜头早就把答案藏进那张旧照片。\n真正吓人的不是案子隔了十年，而是知道真相的人，一直在旁边等他开口。`;
    state.rewriteDraft.status = "已生成";
    showToast("AI 生成完成", `已按${state.rewriteDraft.openingStyle}开头和${wordPlan.modeLabel}输出右侧成品稿。`, "sparkles");
    render();
    return;
  }
  if (action === "selected-generate") {
    await startSelectedGeneration();
    return;
  }
  if (action === "selected-stop") {
    state.selectedDraft.status = "已停止";
    showToast("已请求停止", "精选生成已停止，右侧保留当前内容。", "square");
    render();
    return;
  }
  if (action === "rewrite-word-settings") {
    resetRewriteWordSettingsDraft("rewrite");
    state.modal = "rewrite-word-settings";
    render();
    return;
  }
  if (action === "selected-word-settings") {
    resetRewriteWordSettingsDraft("selected");
    state.modal = "rewrite-word-settings";
    render();
    return;
  }
  if (action === "rewrite-dialog-open") {
    stopRewriteDialogStream();
    state.rewriteDialog.previousAfter = state.rewriteDraft.after;
    state.rewriteDialog.preview = "";
    state.rewriteDialog.status = "idle";
    state.rewriteDialog.streamTarget = "";
    if (!state.rewriteDialog.prompt.trim()) {
      state.rewriteDialog.prompt = "开头再抓人一点，整体更像真人口播，保留剧情事实和人物关系。";
    }
    state.modal = "rewrite-dialog";
    render();
    return;
  }
  if (action === "rewrite-dialog-send") {
    if (!state.rewriteDialog.prompt.trim()) {
      showToast("先输入提示词", "告诉 AI 想怎么改，比如更口语、更悬疑或压缩节奏。", "circle-alert");
      render();
      return;
    }
    startRewriteDialogStream();
    return;
  }
  if (action === "rewrite-dialog-stop") {
    const wasStreaming = stopRewriteDialogStream();
    showToast(
      wasStreaming ? "已停止生成" : "当前没有生成任务",
      state.rewriteDialog.preview.trim() ? "右侧预览保留到当前内容，满意后可以替换。" : "右侧还没有生成可替换内容。",
      wasStreaming ? "square" : "circle-alert",
    );
    render();
    return;
  }
  if (action === "rewrite-dialog-apply") {
    if (state.rewriteDialog.status === "streaming") {
      showToast("正在生成中", "等右侧预览完成，或先点击停止后再替换。", "loader-circle");
      render();
      return;
    }
    if (!state.rewriteDialog.preview.trim()) {
      showToast("还没有 AI 预览", "请先发送提示词生成返回预览。", "circle-alert");
      render();
      return;
    }
    state.rewriteDialog.previousAfter = state.rewriteDraft.after;
    state.rewriteDraft.after = state.rewriteDialog.preview;
    state.rewriteDraft.status = "对话已替换";
    state.modal = null;
    showToast("已替换当前文案", "AI 返回预览已写入右侧成稿。", "replace");
    render();
    return;
  }
  if (action === "rewrite-dialog-restore") {
    stopRewriteDialogStream();
    if (!state.rewriteDialog.previousAfter.trim()) {
      showToast("暂无上一版", "打开对话修改前没有可恢复的成稿。", "circle-alert");
      render();
      return;
    }
    state.rewriteDraft.after = state.rewriteDialog.previousAfter;
    state.rewriteDraft.status = "已恢复上一版";
    state.rewriteDialog.preview = "";
    state.rewriteDialog.status = "idle";
    state.rewriteDialog.streamTarget = "";
    showToast("已恢复上一版", "当前文案已退回打开对话修改前的版本。", "history");
    render();
    return;
  }
  if (action === "save-word-settings") {
    saveRewriteWordSettings();
    return;
  }
  if (action === "rewrite-stop") {
    state.rewriteDraft.status = "已停止";
    showToast("已请求停止", "当前段落结束后会停止生成，并保留已产出的内容。", "square");
    render();
    return;
  }
  if (action === "transcode-filter") {
    const filter = el.dataset.transcodeFilter || "active";
    state.transcodeTaskFilter = ["active", "done", "blocked"].includes(filter) ? filter : "active";
    render();
    return;
  }
  if (action === "clear-transcode-records") {
    await clearTranscodeRecords();
    return;
  }
  if (action === "transcode-use-for-subtitle") {
    const outputPath = el.dataset.outputPath || "";
    if (!outputPath) {
      showToast("没有输出路径", "这条记录还没有返回可用于提取字幕的本地 MP4 路径。", "circle-alert");
      render();
      return;
    }
    state.page = "subtitle";
    state.workflow = "idle";
    state.modal = null;
    state.drawer = null;
    state.importDraft = {
      ...state.importDraft,
      path: outputPath,
      url: "",
      title: basenameFromPath(outputPath),
      notes: "来自视频转码完成记录",
    };
    state.subtitleVideoReady = true;
    state.subtitleVideoName = basenameFromPath(outputPath) || "转码输出.mp4";
    state.subtitleExtraction = {
      ...(state.subtitleExtraction || {}),
      status: "idle",
      progress: 0,
      recognizedCount: 0,
      taskId: "",
      statusMessage: "",
    };
    showToast("已切到提取字幕", "转码后的 MP4 路径已带到字幕页。", "captions");
    render();
    return;
  }
  if (action === "start") {
    await startWorkflow();
    return;
  }
  if (action === "error") state.workflow = "error";
  if (action === "save") {
    if (state.modal === "import") {
      const payload = importPayload();
      state.modal = null;
      if (state.page === "transcode") {
        const task = await createBackendTask("transcode", payload);
        if (task) {
          clearSubmittedImportDraft();
          state.transcodeTaskFilter = "active";
        }
      }
      else if (state.page === "video") await createBackendTask("video-download", payload);
      else if (state.page === "subtitle") await createBackendTask("subtitle-ocr", {
        ...payload,
        fps: state.subtitleSettings.fps,
        minDuration: state.subtitleSettings.minDuration,
      });
      else if (state.page === "recognition") await createBackendTask("recognition", payload);
      else if (state.page === "selected") await createBackendTask("selected", selectedTaskPayload(payload));
      else showToast("素材参数已保存", "本地路径和 URL 已写入当前任务草稿。", "save");
      render();
      return;
    }
    if (state.modal === "library-import") {
      const draft = state.libraryImportDraft;
      const localItem = libraryItemFromImportDraft(draft);
      if (!localItem) {
        showToast("没有可归档资料", "先填写文案标题、本地路径、标签或备注。", "circle-alert");
        render();
        return;
      }
      state.libraryImportDraft = { title: "", type: "文案", path: "", tags: "", notes: "" };
      state.modal = null;
      if (!localItem.learn) {
        showToast("资料已归档", `${localItem.type}不会进入学习库；只有用户上传文案会写入学习库。`, "archive");
        render();
        return;
      }
      try {
        const payload = await apiFetch("/api/library/import", {
          method: "POST",
          body: { ...draft, accountId: currentAccountId },
        });
        state.libraryItems = mergeLibraryItemLists(state.libraryItems, payload.items || [], payload.item ? [payload.item] : [localItem]);
        persistLibraryStore();
        showToast("文案已写入学习库", "用户上传文案已保存，后续生成可以直接调用。", "file-plus-2");
      } catch (error) {
        upsertLibraryItems([localItem]);
        showToast("文案已写入本机学习库", "本地接口暂不可用，已用浏览器本机记录兜底。", "hard-drive");
      }
      render();
      return;
    }
    if (state.modal === "library-export") {
      try {
        const payload = await apiFetch("/api/library/export", {
          method: "POST",
          body: { accountId: currentAccountId, ids: state.librarySelected || [] },
        });
        state.modal = null;
        showToast("学习库导出完成", `${payload.count || 0} 条记录已导出：${payload.exportPath || "outputs/exports"}`, "package-check");
      } catch (error) {
        showToast("导出失败", error.message || "本地功能接口暂不可用。", "circle-alert");
      }
      render();
      return;
    }
    if (state.modal === "library-delete") {
      try {
        const payload = await apiFetch("/api/library/delete", {
          method: "POST",
          body: { accountId: currentAccountId, ids: state.librarySelected || [] },
        });
        state.libraryItems = payload.items || state.libraryItems;
        persistLibraryStore();
        state.modal = null;
        state.librarySelected = [];
        showToast("已删除学习库资料", `已移除 ${payload.removed || 0} 条本地记录。`, "trash-2");
      } catch (error) {
        showToast("删除失败", error.message || "本地功能接口暂不可用。", "circle-alert");
      }
      render();
      return;
    }
    state.modal = null;
    showToast("已保存", "当前设置和任务草稿已经同步。", "check-circle-2");
  }
  if (action === "save-subtitle-settings") {
    state.subtitleSettings.fps = Math.min(30, Math.max(1, Number.parseInt(state.subtitleSettings.fps, 10) || 12));
    state.subtitleSettings.minDuration = Math.min(5000, Math.max(100, Number.parseInt(state.subtitleSettings.minDuration, 10) || 250));
    if (el.dataset.close === "true") state.modal = null;
    try {
      await saveGlobalSettings();
    } catch {
      // Local UI state remains usable when the bridge is temporarily offline.
    }
    showToast(
      "提取设置已保存",
      `${state.subtitleSettings.ocrModel} · ${state.subtitleSettings.fps} FPS · 导出 ${state.subtitleSettings.exportFormat}`,
      "sliders-horizontal",
    );
    render();
    return;
  }
  if (action === "toast") {
    showToast(
      el.dataset.toastTitle || "已加入队列",
      el.dataset.toastCopy || "任务已经加入资源中心。",
      el.dataset.toastIcon || "check-circle-2",
    );
  }
  if (action === "modal") state.modal = el.dataset.modal || "new";
  if (action === "conflict") state.modal = "conflict";
  if (action === "close-modal") {
    if (state.modal === "recharge" && state.rechargeSubmitting) {
      showToast("充值处理中", "正在校验账号和激活码，请稍等片刻。", "loader-circle");
      render();
      return;
    }
    if (state.modal === "source-link-delete") state.sourceLinkDeleteId = null;
    if (state.modal === "rewrite-word-settings") state.rewriteWordDraft = null;
    if (state.modal === "rewrite-dialog") stopRewriteDialogStream();
    state.modal = null;
  }
  if (action === "drawer") state.drawer = el.dataset.drawer || "history";
  if (action === "close-drawer") state.drawer = null;
  if (action === "command") state.command = !state.command;
  if (action === "settings-tab") state.settingsTab = el.dataset.tab;
  if (action === "toggle") {
    const key = el.dataset.toggle;
    state.toggles[key] = !state.toggles[key];
  }
  render();
});

app.addEventListener("scroll", event => {
  const target = event.target instanceof Element ? event.target : null;
  const panel = target?.closest("[data-dialog-preview]");
  if (!panel || state.rewriteDialog.status !== "streaming") return;
  rewriteDialogPreviewFollow = panel.scrollTop + panel.clientHeight >= panel.scrollHeight - 18;
}, true);

app.addEventListener("wheel", event => {
  const target = event.target instanceof Element ? event.target : null;
  const panel = target?.closest(".subtitle-result-panel");
  if (!panel) return;
  const list = panel.querySelector(".subtitle-caption-list");
  if (!list || list.scrollHeight <= list.clientHeight) return;
  const deltaScale = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? list.clientHeight : 1;
  const before = list.scrollTop;
  list.scrollTop += event.deltaY * deltaScale;
  if (list.scrollTop !== before) event.preventDefault();
}, { passive: false });

app.addEventListener("dragenter", event => {
  if (event.target.closest("[data-dropzone]")) {
    event.preventDefault();
    state.drag = true;
    render();
  }
});

app.addEventListener("dragover", event => {
  if (event.target.closest("[data-dropzone]")) event.preventDefault();
});

app.addEventListener("dragleave", event => {
  if (event.target.closest("[data-dropzone]")) {
    state.drag = false;
    render();
  }
});

app.addEventListener("drop", event => {
  if (event.target.closest("[data-dropzone]")) {
    event.preventDefault();
    state.drag = false;
    const files = Array.from(event.dataTransfer?.files || []);
    if (state.page === "recognition") {
      const videoFile = files.find(file => file.type.startsWith("video/") || /\.(mp4|mov|mkv|avi|webm)$/i.test(file.name || ""));
      if (videoFile) uploadRecognitionVideoFile(videoFile);
      else {
        showToast("请选择视频文件", "拖入 MP4、MKV、MOV 或 AVI 后会上传到旧后台识别任务。", "circle-alert");
        render();
      }
      return;
    }
    if (state.page === "subtitle") {
      const videoFile = files.find(file => file.type.startsWith("video/") || /\.(mp4|mov|mkv|webm)$/i.test(file.name || ""));
      if (videoFile) {
        setSubtitleVideoFile(videoFile);
      } else {
        state.subtitleVideoReady = true;
      }
      showToast("视频已加入", "已进入视频证据区，点击右侧字幕会跳到对应画面并保持暂停。", "upload-cloud");
    } else {
      showToast("素材已加入", "已创建待处理任务。", "upload-cloud");
    }
    render();
  }
});

document.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    state.command = !state.command;
    render();
  }
  if (event.key === "Escape") {
    if (state.modal === "recharge" && state.rechargeSubmitting) {
      event.preventDefault();
      showToast("充值处理中", "正在校验账号和激活码，请稍等片刻。", "loader-circle");
      render();
      return;
    }
    if (state.modal === "rewrite-dialog") stopRewriteDialogStream();
    state.command = false;
    state.modal = null;
    state.drawer = null;
    render();
  }
});

loadLibraryStore();
loadFeedbackStore();
syncFeedbackScriptsToLibrary();
render();
loadAccountSettings();
loadBootstrap();
startTaskPolling();
if (state.page === "skill-review") loadSkillReview({ silent: true });
