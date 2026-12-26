export function PrivacyNotice({ className = "" }: { className?: string }) {
  return (
    <details className={`privacy-disclosure ${className} text-xs leading-5 text-[var(--ink-soft)]`}>
      <summary>数据去向与隐私说明</summary>
      <div className="mt-2 grid gap-x-5 gap-y-2 rounded-lg border border-[var(--line)] bg-[var(--surface-raised)] px-3 py-2.5 text-left sm:grid-cols-2">
        <p>文字问题和最近最多 6 轮已完成对话会发送到问答后端，用于检索和生成回答。</p>
        <p>图片默认先在浏览器内识别。选择云端识图时，图片会转交配置的模型服务。</p>
        <p>页面刷新或新建会话会清空页面内容，后端日志与模型服务缓存按运行配置处理。</p>
        <p>语音输入和在线朗读可能使用浏览器提供的联网服务。请先移除姓名、证件号等无关信息。</p>
      </div>
    </details>
  );
}
