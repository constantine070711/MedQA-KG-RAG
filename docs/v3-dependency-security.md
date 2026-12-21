# v3 前端依赖安全更新记录

验证日期为 2026-12-21，对应总执行清单任务 V3-SEC-01。

## 版本选择

原有 Next.js 16.4.2 在生产构建时提示已知安全漏洞。核对厂商公开公告、发行说明和 npm 官方元数据后，将 `next` 与 `eslint-config-next` 同步固定为 16.5.3。

| 依赖 | 更新前 | 更新后 | 选择依据 |
|---|---|---|---|
| next | 16.4.2 | 16.5.3 | 16.5.2 已包含 12 月安全修复，16.5.3 为本次核对时的后续稳定版本 |
| eslint-config-next | 16.4.2 | 16.5.3 | 与框架版本同步 |
| react、react-dom | 19.3.1 | 19.3.1 | 满足 Next.js 的兼容范围，本轮无需调整 |
| cross-spawn | 7.0.6 | 7.1.2 | 修复 Windows 命令执行相关公告，处于 ESLint 原声明范围内 |
| typescript-eslint | 8.71.2 | 8.76.0 | 上游兼容更新，带入新版 TypeScript ESLint 工具链与 minimatch |
| TypeScript ESLint 内的 minimatch | 10.2.6 | 11.0.20 | 由新版上游声明引入，无强制覆盖 |
| semver | 6.3.1、7.8.5 | 6.3.2、7.8.6 | 更新受影响的传递依赖副本 |

Node.js 24.18.0 满足 Next.js 16.5.3 的 `>=20.9.0` 要求。直接依赖主版本未变，未新增 `overrides`。锁文件同时包含 Next.js 的图像处理及平台依赖更新。

## 公告与发行依据

- [Next.js 16.5.2 官方安全修复说明](https://github.com/vercel/next.js/releases/tag/v16.5.2)列出 2026-12-15 发布的八项公告。
- [Next.js 16.5.3 官方发行说明](https://github.com/vercel/next.js/releases/tag/v16.5.3)对应本轮安装版本。
- [图像优化拒绝服务公告](https://github.com/vercel/next.js/security/advisories/GHSA-7v27-pfr2-q832)与[流式 Route Handler 自动 HEAD 处理公告](https://github.com/vercel/next.js/security/advisories/GHSA-88fg-wmqf-r2vf)的厂商公开页面均列出受影响范围 `>=16.0.0, <=16.5.1`，16.x 首个修复版本为 16.5.2。
- [Next.js npm 官方元数据](https://registry.npmjs.org/next/16.5.3)与[ESLint 配套元数据](https://registry.npmjs.org/eslint-config-next/16.5.3)用于确认运行环境与 peer dependency 要求。
- [cross-spawn 公告](https://github.com/advisories/GHSA-w3gc-668g-rf8f)、[minimatch 公告](https://github.com/advisories/GHSA-c859-jr93-m5j4)和[semver 公告](https://github.com/advisories/GHSA-rfgr-cjwv-66j6)由官方 npm 审计返回。

本轮核查版本与修复信息，未执行漏洞利用。锁文件中全部 73 个新增或版本变化的条目已与 npm 官方元数据核对，integrity 一致。原有同版本条目切换下载源时，integrity 保持一致。

## 更新过程

现有 npm 镜像 `registry.npmmirror.com` 不支持安全审计接口，返回 404。本轮通过命令参数指定 `registry.npmjs.org`，未修改全局 npm registry。

在 `web` 目录执行以下更新。

```powershell
npm install --save-exact next@16.5.3 eslint-config-next@16.5.3 --registry=https://registry.npmjs.org --no-audit --no-fund
npm audit fix --registry=https://registry.npmjs.org --no-fund
```

审计与安装先后执行。`npm audit fix` 使用兼容范围更新，未使用 `--force`。审阅最终 diff 后，从锁文件重新安装并验证。

```powershell
npm ci --registry=https://registry.npmjs.org --no-audit --no-fund
npm run lint
npm run build
npm audit --json --registry=https://registry.npmjs.org
```

## 验证结果

| 检查 | 结果 |
|---|---|
| 官方 npm 审计，升级前 | 10 个受影响包，包含 1 个 critical 和 9 个 moderate。数量按受影响包统计，含传递影响 |
| 官方 npm 审计，仅更新 Next.js 后 | Next.js 条目消失，工具链仍有 9 个受影响包 |
| 兼容修复后，再执行 npm ci 与官方审计 | 退出码为 0，所有严重级别均为 0 |
| ESLint | 通过 |
| 生产构建与 TypeScript | 通过，无原有 Next.js 安全警告 |
| Next.js、ESLint 配套及锁文件版本 | 一致，均为 16.5.3 |
| 部署契约与轻量模板回归 | 19 项通过 |
| 独立浏览器验证 | 最终依赖下的 standalone 服务 21 组通过 |

浏览器验证脚本为 [test_web_smoke.cjs](../scripts/test_web_smoke.cjs)。它使用独立浏览器上下文，模拟健康检查、问答 SSE 与实体查询，阻断外部网络请求，仅允许本地应用页面请求。

在 1440、390 与 320 像素宽度各完成七组检查，涵盖首页、示例问答、证据及图谱引用、工具记录、OCR 弹窗本地模式与校对文字转入、历史传递、503 错误反馈与重置恢复，并确认无运行时异常或水平溢出。

本次验证使用 Edge 的无头 Chromium。复用脚本时，应预先提供已安装的 Playwright，可通过 `NODE_PATH` 暴露相应模块。应用启动后，在仓库根目录执行以下命令。

```powershell
$env:MEDQA_SMOKE_BROWSER_CHANNEL = 'msedge'
node scripts/test_web_smoke.cjs --base-url http://127.0.0.1:3317
```

standalone 验证与 Dockerfile 保持相同打包方式，将 `.next/static` 和 `public` 复制到 `.next/standalone` 对应位置，再由 `node .next/standalone/server.js` 启动。未执行实际 Docker 镜像构建。

远端 Web lint/build 与 API 契约检查结果见 [v3 CI 列表](https://github.com/constantine070711/MedQA-KG-RAG/actions/workflows/v2-ci.yml?query=branch%3Av3)。

## 验证边界

本次 npm 官方审计返回的 Next.js 信息只覆盖其中一轮已知公告，因此同时用厂商最新公告与修复版本交叉确认。审计为零表示本次数据库没有报告已知受影响条目，无法排除未来公告或未知问题。

页面测试使用合成数据，未调用真实模型、麦克风或实际 OCR，也未上传医疗图片。OCR 测试检查弹窗、模式切换与文字校对流程，无法衡量识别准确率或医学回答质量。

本地 npm ci 仍提示 Tesseract.js 与 unrs-resolver 存在尚未批准的安装脚本。本轮未新增安装脚本授权，lint、构建和上述交互检查均通过。实际 OCR 识别和其他平台安装行为保留在相应功能验证范围内。
